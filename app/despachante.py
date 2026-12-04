"""Revisão visual e reservas persistentes, separadas da operação externa."""
import asyncio
import hashlib
import json
from datetime import datetime,timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from pydantic import BaseModel,Field,model_validator
from app.estado import gravar_json
from app import processos


class Revisao(BaseModel):
    aprovado:bool
    nota:float=Field(ge=0,le=10,allow_inf_nan=False)
    motivos:list[str]
    alteracoes:list[str]
    avaliavel:bool=True


class Regra(BaseModel):
    tipo:str=Field(min_length=1)
    redes:list[str]=Field(min_length=1)
    dia:int=Field(default=0,ge=0,le=6)
    dias:list[int]=Field(default_factory=list)
    hora:str=Field(pattern=r'^([01]\d|2[0-3]):[0-5]\d$')

    @model_validator(mode='after')
    def validar_dias(self):
        if not self.dias:self.dias=[self.dia]
        if any(d<0 or d>6 for d in self.dias):raise ValueError('Dias devem estar entre segunda e domingo.')
        self.dias=sorted(set(self.dias));self.dia=self.dias[0]
        return self


class Config(BaseModel):
    pausado:bool=False
    ensaio:bool=True
    limite_diario:int=Field(default=5,ge=1,le=100)
    regras:list[Regra]=[]
    profile_id:str=''


def ler(path,default):
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else default


class Despachante:
    def __init__(self,root):
        self._root=root
        self.lock=asyncio.Lock()

    @property
    def root(self):
        path=Path(self._root() if callable(self._root) else self._root)
        path.mkdir(parents=True,exist_ok=True)
        return path

    def config(self):return Config.model_validate(ler(self.root/'config.json',{}))

    def salvar(self,value):
        cfg=Config.model_validate(value);gravar_json(self.root/'config.json',cfg.model_dump());return cfg.model_dump()

    def arquivo(self,ident):
        p=(self.root/(ident+'.json')).resolve()
        if p.parent!=self.root.resolve() or ident=='config':raise ValueError('Entrega inválida.')
        return p

    def itens(self):return [ler(p,{}) for p in self.root.glob('*.json') if p.name!='config.json']

    def reservar(self,item,agora=None):
        cfg=self.config()
        if cfg.pausado:raise ValueError('Despachante pausado.')
        if str(item.get('tipo','')).lower() in ('ads','anuncio','anúncio','cta','viral'):raise ValueError('Formato excluído do agendamento automático.')
        if item.get('tipo')=='comunidade':raise ValueError('Comunidade YouTube exige postagem manual no Studio.')
        agora=agora or datetime.now(ZoneInfo('America/Sao_Paulo'))
        ocupados=[i for i in self.itens() if i.get('agendamento') and i.get('status') in ('reservado','enviando','envio_incerto','agendado','ensaio') and i.get('id')!=item['id']]
        ocupados+=ler(self.root/'.cache/remotos.json',[])
        for n in range(90):
            dia=agora.date()+timedelta(days=n)
            for regra in sorted(cfg.regras,key=lambda r:r.hora):
                if regra.tipo!=item['tipo'] or dia.weekday() not in regra.dias:continue
                dt=datetime.fromisoformat(f'{dia}T{regra.hora}:00').replace(tzinfo=agora.tzinfo)
                if dt<=agora:continue
                if any(any(rede in x['agendamento']['redes'] for rede in regra.redes) and x['agendamento']['data']==dt.isoformat() for x in ocupados):continue
                if any(sum(rede in x['agendamento']['redes'] and x['agendamento']['data'][:10]==str(dia) for x in ocupados)>=cfg.limite_diario for rede in regra.redes):continue
                return {'data':dt.isoformat(),'redes':regra.redes,'requestId':hashlib.sha256(('4gamers:'+item['id']).encode()).hexdigest()}
        raise ValueError('Nenhum horário livre compatível nos próximos 90 dias. Configure as regras semanais.')

    async def revisar(self,ident,log):
        from app.codex_bridge import chamar
        async with self.lock:
            p=self.arquivo(ident);item=ler(p,{})
            if not item:raise ValueError('Entrega não encontrada.')
            if item.get('status') in ('enviando','envio_incerto','agendado'):raise ValueError('Entrega já enviada ou pendente de conciliação.')
            if self.config().pausado:raise ValueError('Despachante pausado.')
            pasta=Path(item['pasta']).resolve(strict=True);imagens=[]
            for nome in item.get('arquivos',[])+item.get('imagens_revisao',[]):
                arquivo=(pasta/nome).resolve(strict=True)
                if not arquivo.is_relative_to(pasta):raise ValueError('Arquivo fora da entrega.')
                if arquivo.suffix.lower() in ('.png','.jpg','.jpeg'):imagens.append(arquivo)
                elif arquivo.suffix.lower()=='.mp4':
                    out=pasta/'.pm/revisao';out.mkdir(parents=True,exist_ok=True)
                    probe=await processos.executar(['ffprobe','-v','error','-show_entries','format=duration','-of','json',arquivo],timeout=60)
                    duracao=float(json.loads(probe['stdout'])['format']['duration'])
                    if not 0<duracao<86400:raise ValueError('Duração inválida para revisão.')
                    for suffix,filtro in [('inicio','fps=3,scale=320:-1,tile=3x3'),('amostra',f'fps={16/duracao},scale=320:-1,tile=4x4')]:
                        target=out/(arquivo.stem+'-'+suffix+'.jpg')
                        result=await processos.executar(['ffmpeg','-y','-i',arquivo,'-vf',filtro,'-frames:v','1',target],cwd=pasta,timeout=1800)
                        if result['codigo'] or not target.exists():raise ValueError('Falha ao preparar revisão visual do vídeo.')
                        imagens.append(target)
            if not imagens:raise ValueError('Sem imagens ou vídeo verificáveis para revisão.')
            item['status']='revisando';gravar_json(p,item)
            try:
                try:
                    value=await chamar(pasta,'revisao',item,Revisao,log,imagens=imagens)
                    if not value.avaliavel:raise ValueError('Codex não conseguiu avaliar a evidência visual.')
                    revisor='codex'
                except (ValueError,TimeoutError):
                    from app.claude_bridge import rodar_job_claude
                    from app.producao import extrair_json
                    prompt='Revise as imagens anexadas pelos caminhos abaixo usando Read e os dados editoriais. Não altere arquivos. Retorne somente JSON aprovado(bool), nota(0 a 10), motivos(lista), alteracoes(lista), avaliavel(bool). Se não puder avaliar, reprove.\n'+json.dumps({'imagens':list(map(str,imagens)),'entrega':item},ensure_ascii=False)
                    result=await rodar_job_claude(pasta,prompt,['Read'],on_message=log,timeout=600)
                    if result.status!='feito':raise ValueError('Os dois revisores falharam.')
                    value=Revisao.model_validate(extrair_json(result.resposta));revisor='claude'
                if not value.avaliavel:value.aprovado=False
                item.setdefault('revisoes',[]).append({**value.model_dump(),'revisor':revisor,'data':datetime.now().isoformat()})
                item['status']='aprovado' if value.aprovado else 'reprovado'
                if not value.aprovado and len(item['revisoes'])>=3:item['status']='precisa_humano'
                if value.aprovado:
                    if self.config().profile_id:await self.atualizar_remotos()
                    item['agendamento']=self.reservar(item)
                    item['status']='ensaio' if self.config().ensaio else 'reservado'
                gravar_json(p,item);log('Revisão: '+item['status']);return item
            except BaseException as exc:
                item['status']='erro';item['erro']=str(exc);gravar_json(p,item);raise

    async def atualizar_remotos(self):
        from app import mlabs
        cfg=self.config();hoje=datetime.now(ZoneInfo('America/Sao_Paulo'))
        args={'profileId':cfg.profile_id,'startDate':hoje.replace(hour=0,minute=0,second=0).isoformat(),'endDate':(hoje+timedelta(days=90)).isoformat(),'status':'scheduled,published,pending_approval','limit':100}
        result=[];seen=set()
        for _ in range(100):
            response=await mlabs.chamar(self.root,'list_scheduled_posts',args)
            for p in mlabs.campo(response,'schedules'):
                data=p.get('scheduledAt') or p.get('scheduledDate')
                canais=p.get('channels') or ([p['channelSourceKey']] if p.get('channelSourceKey') else [])
                if not data or not canais:raise ValueError('Agendamento remoto sem data/canais reconhecíveis; não reservar um horário possivelmente ocupado.')
                redes=[r if isinstance(r,str) else r.get('channelSourceKey') or r.get('key') for r in canais]
                if not all(redes):raise ValueError('Canal remoto não reconhecido.')
                result.append({'id':p.get('id'),'agendamento':{'data':datetime.fromisoformat(data.replace('Z','+00:00')).astimezone(hoje.tzinfo).isoformat(),'redes':redes}})
            cursor=next((o.get('nextCursor') for o in mlabs.objetos(response) if o.get('nextCursor')),None)
            if not cursor:break
            if cursor in seen:raise ValueError('Paginação do calendário não avançou.')
            seen.add(cursor);args['cursor']=cursor
        else:raise ValueError('Calendário remoto excede o limite de leitura.')
        gravar_json(self.root/'.cache/remotos.json',result)

    async def enviar(self,ident,log):
        from app.mlabs import agendar
        async with self.lock:
            p=self.arquivo(ident);item=ler(p,{})
            cfg=self.config()
            if cfg.pausado or cfg.ensaio:raise ValueError('Envio desativado: pausa ou modo ensaio.')
            if item.get('status')!='reservado':raise ValueError('Somente uma entrega aprovada e reservada pode ser enviada.')
            if not cfg.profile_id:raise ValueError('Selecione o perfil conectado do mLabs.')
            item['status']='enviando';gravar_json(p,item)
            try:
                recibo=await agendar(self.root,item,cfg.profile_id,lambda:not self.config().pausado and not self.config().ensaio)
                if not recibo:raise ValueError('mLabs não entregou recibo.')
                item.update(status='agendado',recibo=recibo);gravar_json(p,item)
                log('Agendamento registrado com recibo e requestId estável.');return item
            except BaseException:
                item['status']='envio_incerto';item['erro']='Confira o mLabs antes de repetir: envio sem confirmação local.';gravar_json(p,item);raise

    async def corrigir(self,ident,log,cfg=None):
        from app.codex_bridge import chamar
        from app.artifice import gerar
        async with self.lock:
            p=self.arquivo(ident);item=ler(p,{})
            if item.get('status')!='reprovado':raise ValueError('Entrega não está reprovada.')
            origem=item.get('origem',{})
            if len(item.get('revisoes',[]))>=3:raise ValueError('Limite de duas devoluções atingido.')
            if not origem.get('session_id'):raise ValueError('Sessão original indisponível; correção exige intervenção humana.')
            if origem.get('gerente')=='tecelao':
                if cfg is None:raise ValueError('Configuração de vídeo indisponível.')
                from app.editio import executar
                from app.render import fonte
                projeto=Path(origem['pasta'])
                extra={'retomar':origem['session_id'],'resposta_usuario':'Corrija a entrega existente em nova versão, sem sobrescrever: '+json.dumps(item['revisoes'][-1],ensure_ascii=False)}
                await executar(projeto,cfg,'motion',log,extra)
                await executar(projeto,cfg,'render',log)
                item.setdefault('versoes',[]).append({'pasta':item['pasta'],'arquivos':item['arquivos']})
                item['arquivos']=[fonte(projeto,'render').relative_to(projeto).as_posix()]
                item['status']='aguardando_revisao';gravar_json(p,item);return item
            if origem.get('gerente')!='artifice':raise ValueError('Gerente de origem desconhecido.')
            class Slide(BaseModel):
                titulo:str=Field(max_length=100)
                texto:str=Field(max_length=400)
            class Brief(BaseModel):
                slides:list[Slide]=Field(min_length=1,max_length=10)
                legenda:str
                hashtags:list[str]
                fontes:list[str]
            dados={'briefing_anterior':item,'correcao':item['revisoes'][-1],'instrucoes':'Corrija a peça nesta mesma conversa, preservando os fatos e as fontes. Entregue o briefing completo corrigido.'}
            value=await chamar(Path(origem.get('conversa') or origem['pasta']),'carrossel',dados,Brief,log,retomar=origem['session_id'])
            result=gerar(Path(origem['pasta']),{**value.model_dump(),'tipo':item['tipo']})
            item.setdefault('versoes',[]).append({'pasta':item['pasta'],'arquivos':item['arquivos']})
            item.update(arquivos=result['arquivos'],slides=result['slides'],legenda=result['legenda'],pasta=str(Path(origem['pasta'])/result['id']),status='aguardando_revisao')
            gravar_json(p,item);log('Correção versionada na mesma sessão original.');return item


def entregar_video(projeto,cfg):
    from app.render import fonte
    from app import formatos
    formato=ler(projeto/'.pm/formato.json',{}).get('formato','')
    regra=formatos.regra(cfg.projetos,formato)
    if not regra or not regra.get('postar') or any(x in formato.lower() for x in ('ads','cta','viral')):return None
    video=fonte(projeto,'render');texto=ler(projeto/'.pm/textos.json',{})
    ident='video-'+hashlib.sha256(str(video).encode()).hexdigest()[:20]
    dest=Path(cfg.projetos)/'_central/Despachante'/f'{ident}.json'
    if dest.exists():return ident
    titles=texto.get('titulos',[]);idx=texto.get('principal',0)
    item={'id':ident,'nome':projeto.name,'tipo':'longo' if regra.get('longo') else 'curto','pasta':str(projeto),'arquivos':[video.relative_to(projeto).as_posix()],
          'imagens_revisao':[p for p in ler(projeto/'.pm/thumbs.json',{}).get('arquivos',[]) if Path(p).suffix.lower() in ('.png','.jpg')],
          'titulo':titles[idx] if titles else projeto.name,'legenda':texto.get('descricao',texto.get('legenda','')),'textos':texto,
          'transcricao':ler(projeto/'.pm/transcricao.json',{}),'status':'aguardando_revisao',
          'origem':{'gerente':'tecelao','pasta':str(projeto),'session_id':ler(projeto/'.pm/editio_sessao.json',{}).get('session_id')}}
    gravar_json(dest,item);return ident
