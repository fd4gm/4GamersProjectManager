"""Textos referenciados ao render final e aprovação de episódios local."""
import sys
import threading
from pathlib import Path
from uuid import uuid4
from pydantic import BaseModel,Field
from app import midias,producao,processos
from app.render import fonte
from app.estado import gravar_json

_lock=threading.Lock()

class Textos(BaseModel):
    titulos:list[str]=Field(min_length=3,max_length=3)
    frases_thumb:list[str]=Field(min_length=3,max_length=3)
    descricao:str=Field(min_length=1)
    capitulos:str
    tags:list[str]=Field(min_length=1,max_length=30)
    principal:int=Field(default=0,ge=0,le=2)

class Episodio(BaseModel):
    numero:int|None=Field(default=None,ge=1)
    evidencia:str

async def gerar(projeto,cfg,log):
    contexto=producao.contexto_producao(projeto,cfg)
    if not contexto['regra']['longo']: raise ValueError('Textos YouTube são para formatos longos.')
    source=fonte(projeto,'render')
    run=projeto/'.pm/textos'/uuid4().hex
    run.mkdir(parents=True)
    wav=run/'Final.wav'
    for cmd in (['ffmpeg','-v','error','-n','-i',source,'-vn','-ac','1','-ar','16000',wav],
                [sys.executable,Path(cfg.ferramentas)/'transcrever.py',run,wav]):
        r=await processos.executar(cmd,env={'WHISPER_DEVICE':'cuda'})
        log(r)
        if r['codigo']: raise ValueError(r['stderr'])
    transcript=midias.ler(run/'Final_transcricao.json',[])
    if not transcript: raise ValueError('Transcrição final vazia.')
    formato=contexto['regra']['chave']
    registro=midias.ler(Path(cfg.projetos)/'_episodios.json',{})
    ultimo=registro.get(formato)
    ep={'numero':int(ultimo)+1,'evidencia':'Registro local'} if isinstance(ultimo,int) else {'numero':None,'evidencia':'Número ainda não confirmado'}
    if ep['numero'] is None:
        try:
            ep=(await producao.chamar(projeto,'episodio',{'formato':contexto['regra']['nome']},Episodio,log)).model_dump()
        except Exception as exc: ep['evidencia']='Consulta indisponível: '+str(exc)
    dados={**contexto,'transcricao_final':transcript,'episodio':ep['numero'] or '[número]'}
    from app.codex_bridge import chamar
    value=(await chamar(projeto,'youtube',dados,Textos,log)).model_dump()
    value.update(episodio=ep,fonte=str(source),aprovado=False)
    gravar_json(projeto/'.pm/textos.json',value)
    midias.estado(projeto,'textos','aguardando_confirmacao')
    return value

def salvar(projeto,cfg,data,aprovar=False):
    texto=Textos.model_validate(data).model_dump()
    anterior=midias.ler(projeto/'.pm/textos.json',{})
    if not anterior.get('fonte'): raise ValueError('Gere os textos a partir do render final primeiro.')
    if str(fonte(projeto,'render'))!=anterior['fonte']: raise ValueError('O render mudou. Gere novos textos.')
    ep=Episodio.model_validate(data.get('episodio',anterior.get('episodio',{}))).model_dump()
    value={**anterior,**texto,'episodio':ep,'aprovado':aprovar}
    with _lock:
        if aprovar:
            if not ep['numero']: raise ValueError('Confirme o número do episódio antes de aprovar.')
            chave=midias.ler(projeto/'.pm/formato.json')['formato']
            path=Path(cfg.projetos)/'_episodios.json'
            reg=midias.ler(path,{})
            if reg.get(chave,0)>=ep['numero'] and not (anterior.get('aprovado') and anterior.get('episodio',{}).get('numero')==ep['numero']):
                raise ValueError('Episódio já reservado; escolha o próximo número.')
            reg[chave]=max(reg.get(chave,0),ep['numero'])
            gravar_json(path,reg)
        gravar_json(projeto/'.pm/textos.json',value)
    pasta=projeto/'Thumbs';pasta.mkdir(exist_ok=True)
    (pasta/'Titulos-Alternativos.txt').write_text('\n'.join(texto['titulos']),encoding='utf-8')
    midias.estado(projeto,'textos','feito' if aprovar else 'aguardando_confirmacao')
    return value
