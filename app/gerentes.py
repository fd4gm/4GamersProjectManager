"""Rotas dos gerentes e coleta diária recuperável."""
import asyncio
import json
from datetime import datetime,timezone
from pathlib import Path
from fastapi import Request
from fastapi.responses import FileResponse
from app.vigilante import Catalogo
from app.artifice import gerar
from app.estado import gravar_json


def registrar(app,config,jobs,templates,contexto):
    def root():return Path(config.ler().projetos)/'_central'
    def catalogo():return Catalogo(root()/'Vigilante')
    async def coleta(payload,log):
        result=await asyncio.to_thread(catalogo().coletar,log)
        log(f"Coleta finalizada: {result['processados']} registros processados.")
        cfg=catalogo().config();limite=cfg.get('pecas_por_coleta',0)
        usados=root()/'pautas_produzidas.json'
        historico=json.loads(usados.read_text()) if usados.exists() else {}
        for item in sorted(catalogo().itens(),key=lambda i:i['nota'],reverse=True):
            if not limite:break
            if item['nota']<cfg.get('nota_minima',6) or item['id'] in historico:continue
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
        value.update(status='aguardando_conexao',pasta=str(p.parent),destino='4Gamers')
        gravar_json(dest,value);return value
    @app.get('/api/central/entregas')
    def entregas():return [json.loads(p.read_text(encoding='utf-8')) for p in (root()/'Despachante').glob('*.json')]

    async def rotina():
        while True:
            try:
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
