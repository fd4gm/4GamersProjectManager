"""Agenda local e protocolo mLabs estritamente simulado nesta versão."""
import calendar
from datetime import datetime,timedelta
import hashlib
from pathlib import Path
import re
import threading
from uuid import uuid4
from zoneinfo import ZoneInfo
import yaml
from pydantic import BaseModel
from app import midias,formatos,projetos,producao
from app.estado import gravar_json

CALENDARIO=Path(__file__).resolve().parents[1]/'regras/calendario.yaml'
DIAS=['seg','ter','qua','qui','sex','sab','dom']
_lock=threading.RLock()

def validar_calendario(text):
    value=yaml.safe_load(text)
    if not isinstance(value,dict) or value.get('fuso')!='America/Sao_Paulo' or value.get('perfis')!=['4Gamers']:
        raise ValueError('Use fuso America/Sao_Paulo e somente o perfil 4Gamers.')
    if value.get('redes_curtos')!=['instagram_reels','youtube_shorts','tiktok']:raise ValueError('Mantenha as três redes dos curtos.')
    for grupo in ('longos','curtos'):
        if not isinstance(value.get(grupo),dict):raise ValueError('Categorias ausentes.')
        for slots in value[grupo].values():
            for slot in slots:
                dias=slot.get('dias',[slot.get('dia')])
                if not dias or any(d not in DIAS for d in dias) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',str(slot.get('hora',''))):raise ValueError('Dia ou hora inválido.')
                if not isinstance(slot.get('ativo',True),bool):raise ValueError('Ativo deve ser verdadeiro ou falso.')
    return value

def calendario():return validar_calendario(CALENDARIO.read_text(encoding='utf-8'))

def slots(regras,grupo,categoria,inicio,dias=370):
    tz=ZoneInfo(regras['fuso']);inicio=inicio.astimezone(tz)
    for n in range(dias):
        dia=(inicio+timedelta(days=n)).date()
        for hora in sorted({s['hora'] for s in regras[grupo].get(categoria,[]) if s.get('ativo',True) and DIAS[dia.weekday()] in s.get('dias',[s.get('dia')])}):
            d=datetime.fromisoformat(str(dia)+'T'+hora).replace(tzinfo=tz)
            if d>=inicio:yield d

def proximo(regras,grupo,categoria,ocupados,inicio=None):
    ocupados={datetime.fromisoformat(s).astimezone(ZoneInfo(regras['fuso'])).isoformat() for s in ocupados}
    for d in slots(regras,grupo,categoria,inicio or datetime.now(ZoneInfo(regras['fuso']))):
        if d.isoformat() not in ocupados:return d.isoformat()
    raise ValueError('Nenhum horário ativo livre nos próximos 370 dias.')

def elegiveis(projeto,cfg):
    f=midias.ler(projeto/'.pm/formato.json',{})
    regra=formatos.regra(cfg.projetos,f.get('formato'))
    if not regra or not regra['postar'] or regra['chave'] in ('Ads','CTAs') or re.search(r'teste|test',projeto.name,re.I) or any(p.name.endswith('_Teste') for p in projeto.parents):return []
    itens=[]
    for etapa in ('render','melhores_cortes'):
        data=midias.ler(projeto/f'.pm/{etapa}.json',{})
        if etapa=='render' and not data.get('final'):continue
        for nome in data.get('arquivos',[]):
            path=(projeto/nome).resolve()
            if not path.is_relative_to(projeto.resolve()) or path.suffix.lower()!='.mp4' or not path.is_file():continue
            if re.search(r'teste|test|semtrilha|intermedi|inserts|temp',nome,re.I):continue
            curto=etapa=='melhores_cortes' and '_C_' in path.name
            itens.append({'arquivo':nome,'curto':curto,'formato':regra['chave'],
                'categoria':('podcast_cortes' if regra['chave']=='PodCast' else 'desafio') if curto else regra['calendario']})
    return itens

class Consulta(BaseModel):
    perfis:list[dict]
    agendados:list[dict]
    observacoes:str=''

class Legenda(BaseModel):
    legenda:str

async def legenda_curto(cfg,ident,log):
    import sys
    from app import processos
    service=Agenda(cfg);item=next((i for i in service.ler()['itens'] if i['id']==ident),None)
    if not item or not item['curto']:raise ValueError('Escolha um curto na fila.')
    p=projetos.resolver(Path(cfg.projetos),item['projeto'])
    if not any(v['arquivo']==item['arquivo'] for v in elegiveis(p,cfg)):raise ValueError('Vídeo não elegível.')
    run=p/'.pm/legendas'/uuid4().hex;run.mkdir(parents=True);wav=run/'Curto.wav'
    for cmd in (['ffmpeg','-v','error','-n','-i',p/item['arquivo'],'-vn','-ac','1','-ar','16000',wav],[sys.executable,Path(cfg.ferramentas)/'transcrever.py',run,wav]):
        r=await processos.executar(cmd,env={'WHISPER_DEVICE':'cuda'});log(r)
        if r['codigo']:raise ValueError(r['stderr'])
    from app.codex_bridge import chamar
    value=await chamar(p,'legenda_curto',{'transcricao_final':midias.ler(run/'Curto_transcricao.json',[]),'formato':item['formato']},Legenda,log)
    return service.alterar(ident,{'legenda':value.legenda})

async def consultar(root,log):
    # A ponte permite exclusivamente leitura; o envio usa outra implementação sem rede.
    result=await producao.chamar(root,'agenda',{},Consulta,log)
    return salvar_consulta(root,result)

def salvar_consulta(root,result):
    perfis=[p for p in result.perfis if p.get('nome')=='4Gamers' and p.get('id')]
    if not perfis:raise ValueError('Perfil exatamente 4Gamers não encontrado.')
    ids={str(p['id']) for p in perfis}
    posts=[]
    for p in result.agendados:
        if str(p.get('perfil_id')) not in ids:continue
        dt=datetime.fromisoformat(p['data'])
        if dt.tzinfo is None:raise ValueError('Agendamento remoto sem fuso.')
        posts.append({**p,'data':dt.isoformat()})
    value={'perfis':perfis,'agendados':posts,'consultado':datetime.now().astimezone().isoformat(),'observacoes':result.observacoes}
    gravar_json(root/'_agenda_remota.json',value);return value

class Agenda:
    def __init__(self,cfg):self.cfg=cfg;self.root=Path(cfg.projetos)
    def ler(self):return midias.ler(self.root/'_fila_postagem.json',{'itens':[]})
    def salvar(self,data):
        gravar_json(self.root/'_fila_postagem.json',data)
        for nome in {i['projeto'] for i in data['itens']}:
            p=projetos.resolver(self.root,nome)
            gravar_json(p/'.pm/fila_postagem.json',{'itens':[i for i in data['itens'] if i['projeto']==nome]})
    def ocupados(self,data,exc=None):
        remote=midias.ler(self.root/'_agenda_remota.json',{})
        return [p['data'] for p in remote.get('agendados',[])]+[i['data'] for i in data['itens'] if i['status']!='pulado' and i['id']!=exc]
    def preparar(self,nome):
        with _lock:
            p=projetos.resolver(self.root,nome);data=self.ler();regras=calendario()
            textos=midias.ler(p/'.pm/textos.json',{});thumbs=midias.ler(p/'.pm/thumbs.json',{})
            for v in elegiveis(p,self.cfg):
                if any(i['projeto']==nome and i['arquivo']==v['arquivo'] for i in data['itens']):continue
                if not v['curto'] and (not textos.get('aprovado') or not thumbs.get('aprovado')):raise ValueError('Aprove os textos e as thumbs do longo primeiro.')
                horario=proximo(regras,'curtos' if v['curto'] else 'longos',v['categoria'],self.ocupados(data))
                item={**v,'id':uuid4().hex,'projeto':nome,'data':horario,'status':'revisar','simulado':True,
                    'redes':regras['redes_curtos'] if v['curto'] else ['youtube'],
                    'titulo':textos.get('titulos',[''])[textos.get('principal',0)] if not v['curto'] else '',
                    'legenda':textos.get('descricao','') if not v['curto'] else '', 'tags':textos.get('tags',[]),
                    'thumbs':thumbs.get('arquivos',[])[:3], 'thumb_principal':thumbs.get('principal',0)}
                data['itens'].append(item)
            self.salvar(data);return data
    def alterar(self,ident,value):
        with _lock:
            data=self.ler();item=next((i for i in data['itens'] if i['id']==ident),None)
            if not item:raise ValueError('Item não encontrado.')
            if item['status']=='simulado':raise ValueError('Simulação concluída; resultado preservado.')
            horario=datetime.fromisoformat(value.get('data',item['data']))
            if horario.tzinfo is None:horario=horario.replace(tzinfo=ZoneInfo('America/Sao_Paulo'))
            horario=horario.astimezone(ZoneInfo('America/Sao_Paulo'))
            if horario<=datetime.now(ZoneInfo('America/Sao_Paulo')):raise ValueError('Escolha um horário futuro.')
            if horario.isoformat() in {datetime.fromisoformat(s).astimezone(horario.tzinfo).isoformat() for s in self.ocupados(data,ident)}:raise ValueError('Horário já ocupado.')
            item.update(data=horario.isoformat(),titulo=str(value.get('titulo',item['titulo'])),legenda=str(value.get('legenda',item['legenda'])),status='pulado' if value.get('pular') else 'revisar')
            self.salvar(data);return item
    def aprovar(self,ident):
        with _lock:
            data=self.ler();item=next((i for i in data['itens'] if i['id']==ident),None)
            if not item:raise ValueError('Item não encontrado.')
            if item['status']=='simulado':return item
            if item['status']=='pulado':raise ValueError('Reative o item antes de aprovar.')
            p=projetos.resolver(self.root,item['projeto'])
            if not any(v['arquivo']==item['arquivo'] for v in elegiveis(p,self.cfg)):raise ValueError('Arquivo deixou de ser elegível.')
            if not item['legenda'].strip():raise ValueError('Revise e preencha a legenda antes de aprovar.')
            if item['curto'] and re.search('[\U0001F000-\U0001FFFF\u2600-\u27BF]',item['legenda']):raise ValueError('Legendas dos curtos não usam emojis.')
            self.alterar(ident,item) # revalida data e conflitos antes da simulação
            mock=MlabsSimulado()
            upload=mock.prepare_media_upload();mock.put(upload,p/item['arquivo'])
            media=mock.get_media_upload(upload)
            item['recibo']=mock.create_post(item,media)
            item['status']='simulado';item['protocolo']=mock.eventos
            self.salvar(data);return item

class MlabsSimulado:
    """Sem HTTP, credenciais ou conectores: não pode publicar por configuração."""
    def __init__(self):self.eventos=[];self.media=None
    def prepare_media_upload(self):self.eventos.append('prepare_media_upload (simulado)');return uuid4().hex
    def put(self,ident,path):
        with path.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
        self.media={'id':ident,'status':'completed','sha256':digest};self.eventos.append('PUT (simulado)')
    def get_media_upload(self,ident):
        if not self.media or self.media['id']!=ident:raise ValueError('Upload não concluído.')
        self.eventos.append('get_media_upload: completed (simulado)');return self.media
    def create_post(self,item,media):
        if media['status']!='completed':raise ValueError('Mídia não concluída.')
        self.eventos.append('create_post (simulado)')
        return {'id':'mock-'+item['id'],'perfil':'4Gamers','data':item['data'],'publicado':False,
                'videoTitles':[{'text':item['titulo']}], 'pendencias':['Descrição, thumbnail personalizada e teste A/B no mLabs ainda precisam de validação do schema real.']}
