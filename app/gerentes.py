"""Rotas dos gerentes e coleta diária recuperável."""
import asyncio
import json
from datetime import datetime,timezone,timedelta
from pathlib import Path
from fastapi import Request
from fastapi.responses import FileResponse
from app.vigilante import Catalogo
from app.artifice import gerar
from app.estado import gravar_json


def registrar(app,config,jobs,templates,contexto):
    def root():return Path(config.ler().projetos)/'_central'
    def catalogo():return Catalogo(root()/'Vigilante')
    from app.despachante import Despachante
    dispatcher=Despachante(lambda:root()/'Despachante')
    @app.get('/api/despachante/config')
    def dispatcher_config():return dispatcher.config().model_dump()
    @app.put('/api/despachante/config')
    def dispatcher_salvar(value:dict):return dispatcher.salvar(value)
    @app.post('/api/despachante/conectar')
    async def conectar_mlabs():
        from app.mlabs import chamar,objetos
        result=await chamar(dispatcher.root,'list_profiles',{'search':'4Gamers','includeConnectedChannels':True})
        perfis=[p for p in objetos(result) if p.get('name')=='4Gamers' and p.get('id') and p.get('active')]
        if len(perfis)!=1:raise ValueError('Não foi possível identificar unicamente o perfil 4Gamers ativo.')
        cfg=dispatcher.config().model_dump();cfg['profile_id']=perfis[0]['id'];dispatcher.salvar(cfg)
        return {'perfil':'4Gamers','canais':perfis[0].get('connectedChannels',[]),'config':cfg}
    @app.post('/api/despachante/{ident}/revisar')
    def dispatcher_revisar(ident:str):
        dispatcher.arquivo(ident)
        return jobs.criar('revisao_entrega',{'id':ident},'Despachante · Revisar '+ident)
    async def revisar_entrega(payload,log):
        result=await dispatcher.revisar(payload['id'],log)
        while result['status']=='reprovado' and result.get('origem',{}).get('session_id') and len(result.get('revisoes',[]))<3:
            await dispatcher.corrigir(payload['id'],log,config.ler())
            result=await dispatcher.revisar(payload['id'],log)
        if result['status']=='reservado':return await dispatcher.enviar(payload['id'],log)
        return result
    jobs.handlers['revisao_entrega']=revisar_entrega
    @app.get('/api/central/status')
    def status_central():
        from app import projetos,midias
        recentes=jobs.listar();rows=[]
        try:lista=projetos.listar(config.ler().projetos)
        except (ValueError,OSError):lista=[]
        for p in lista:
            js=[j for j in jobs.por_projeto(p['nome']) if j['status'] in ('rodando','pendente')]
            job=js[-1] if js else None
            rows.append({'id':p['nome'],'gerente':'tecelao','estado':job['status'] if job else p['status'],'etapas':p['etapas'],'job':job,'data':'20'+p['data'],'erro':p['erro'],'link':'/projeto/'+p['nome']})
        for p in (root()/'Artifice').glob('*/briefing.json'):
            item=midias.ler(p,{})
            rows.append({'id':p.parent.name,'gerente':'artifice','estado':item.get('status','pronto'),'etapas':{'arte':{'status':'feito'}},'job':None,'data':datetime.fromtimestamp(p.stat().st_mtime,timezone.utc).date().isoformat(),'erro':'','link':'/artifice'})
        for p in (root()/'Despachante').glob('*.json'):
            if p.name=='config.json':continue
            item=midias.ler(p,{})
            item['etapas']={'revisão':{'status':item.get('status','pendente')},'devoluções':{'status':str(len(item.get('versoes',[])))},'agendamento':{'status':'feito' if item.get('recibo') else 'pendente'}}
            rows.append({'id':p.stem,'gerente':'despachante','estado':item.get('status','aguardando_conexao'),'etapas':item.get('etapas',{}),'job':None,'data':datetime.fromtimestamp(p.stat().st_mtime,timezone.utc).date().isoformat(),'erro':item.get('erro',''),'link':'/despachante'})
        for j in recentes:
            if j['tipo'] in ('vigilante','artifice_pauta','artifice','avulso','revisao_entrega','comentarios_coleta','comentarios_sugestao'):
                gerente='despachante' if j['tipo']=='revisao_entrega' else 'artifice' if j['tipo'].startswith('artifice') or j['tipo']=='avulso' else 'vigilante'
                rows.append({'id':j['nome'],'gerente':gerente,'estado':j['status'],'etapas':{},'job':j,'data':j['criado'][:10],'erro':j['erro'],'link':'/jobs?job='+j['id']})
        hoje=datetime.now().date();semana=hoje-timedelta(days=hoje.weekday())
        entregas=dispatcher.itens();agendados=[i['agendamento']['data'][:10] for i in entregas if i.get('status')=='agendado' and i.get('agendamento')]
        return {'itens':rows,'contadores':{'rodando':sum(j['status']=='rodando' for j in recentes),'erros':sum(j['status']=='erro' for j in recentes),'aguardando':sum(j['status'].startswith('aguardando') for j in recentes),'reprovados':sum(i.get('status') in ('reprovado','precisa_humano') for i in entregas),'hoje':sum(d==str(hoje) for d in agendados),'semana':sum(str(semana)<=d<str(semana+timedelta(days=7)) for d in agendados)}}
    async def coleta(payload,log):
        result=await asyncio.to_thread(catalogo().coletar,log)
        if catalogo().config().get('tiktok'):
            from app.tendencias import coletar as tendencias
            await tendencias(catalogo(),log)
        from app.classificacao import classificar
        await classificar(catalogo(),log)
        log(f"Coleta finalizada: {result['processados']} registros processados.")
        cfg=catalogo().config();limite=cfg.get('pecas_por_coleta',0)
        usados=root()/'pautas_produzidas.json'
        historico=json.loads(usados.read_text()) if usados.exists() else {}
        for item in sorted(catalogo().itens(),key=lambda i:i['nota'],reverse=True):
            if not limite:break
            if item.get('duplicata_de') or item['nota']<cfg.get('nota_minima',6) or item['id'] in historico:continue
            job=jobs.criar('artifice_pauta',{'id':item['id']},'Artífice · Produção automática')
            historico[item['id']]=job['id'];gravar_json(usados,historico);limite-=1
    async def criar(payload,log):
        result=await asyncio.to_thread(gerar,root()/'Artifice',payload)
        log('Peças exportadas: '+result['id'])
    jobs.handlers['vigilante']=coleta;jobs.handlers['artifice']=criar
    async def pauta(payload,log):
        from app.artifice import criar_pauta
        item=next((i for i in catalogo().itens() if i['id']==payload['id']),None)
        if not item:raise ValueError('Pauta ausente ou expirada.')
        result=await criar_pauta(root()/'Artifice',item,log)
        log('Peças criadas: '+result['id'])
        entregar(result['id'])
    jobs.handlers['artifice_pauta']=pauta
    @app.post('/api/central/pauta/{ident}')
    def criar_da_pauta(ident:str):
        if not any(i['id']==ident for i in catalogo().itens()):raise ValueError('Pauta não encontrada.')
        return jobs.criar('artifice_pauta',{'id':ident},'Artífice · Pauta do Vigilante')

    @app.get('/api/central/automacao')
    def automacao():
        p=root()/'automacao.json'
        return json.loads(p.read_text()) if p.exists() else {'ativo':False}
    @app.put('/api/central/automacao')
    def ativar(value:dict):
        if not isinstance(value.get('ativo'),bool):raise ValueError('Ativo deve ser booleano.')
        gravar_json(root()/'automacao.json',{'ativo':value['ativo']});return value
    @app.get('/api/central/config')
    def cfg():return catalogo().config()
    @app.put('/api/central/config')
    def salvar(value:dict):return catalogo().configurar(value)
    @app.get('/api/central/catalogo')
    def listar():return catalogo().itens()
    @app.post('/api/central/catalogo')
    def adicionar(value:dict):return catalogo().adicionar(value)
    @app.post('/api/central/coletar')
    def coletar():return jobs.criar('vigilante',{},'Vigilante · Coletar fontes')
    @app.post('/api/central/criar')
    def arte(value:dict):return jobs.criar('artifice',value,'Artífice · Criar peças')
    @app.get('/api/central/pecas')
    def pecas():return [json.loads(p.read_text(encoding='utf-8')) for p in (root()/'Artifice').glob('*/briefing.json')]
    @app.get('/api/central/pecas/{ident}/{arquivo}')
    def arquivo(ident:str,arquivo:str):
        base=(root()/'Artifice').resolve();p=(base/ident/arquivo).resolve()
        if not p.is_relative_to(base) or p.suffix.lower() not in ('.png','.psd','.json') or not p.is_file():raise ValueError('Arquivo inválido.')
        return FileResponse(p)
    @app.post('/api/central/entregar/{ident}')
    def entregar(ident:str):
        base=(root()/'Artifice').resolve();p=(base/ident/'briefing.json').resolve()
        if not p.is_relative_to(base) or not p.is_file():raise ValueError('Peça não encontrada.')
        value=json.loads(p.read_text(encoding='utf-8'));dest=root()/'Despachante'/f'{p.parent.name}.json'
        if dest.exists():return json.loads(dest.read_text(encoding='utf-8'))
        value.update(status='aguardando_revisao',pasta=str(p.parent),destino='4Gamers')
        gravar_json(dest,value)
        job=jobs.criar('revisao_entrega',{'id':p.parent.name},'Despachante · Revisão automática')
        value['job_revisao']=job['id'];gravar_json(dest,value)
        return value
    @app.get('/api/central/entregas')
    def entregas():return dispatcher.itens()

    async def rotina():
        while True:
            try:
                await app.state.verificar_comentarios()
                if not dispatcher.config().pausado:
                    for item in dispatcher.itens():
                        if item.get('status')=='aguardando_revisao' and not item.get('job_revisao'):
                            job=jobs.criar('revisao_entrega',{'id':item['id']},'Despachante · Revisão automática')
                            item['job_revisao']=job['id'];gravar_json(dispatcher.arquivo(item['id']),item)
                cat=catalogo();await asyncio.to_thread(cat.limpar)
                if cat.config()['ativo']:
                    hoje=datetime.now(timezone.utc).date().isoformat();marker=cat.root/'agendamento.json'
                    old=json.loads(marker.read_text()) if marker.exists() else {}
                    if old.get('dia')!=hoje:
                        job=jobs.criar('vigilante',{},'Vigilante · Coleta diária')
                        gravar_json(marker,{'dia':hoje,'job':job['id']})
            except (OSError,ValueError,KeyError):pass
            await asyncio.sleep(60)
    return rotina
