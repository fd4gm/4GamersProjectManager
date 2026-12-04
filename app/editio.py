"""Adaptador por etapa para a Editio instalada; nunca duplica o motor de edição."""
import json
from pathlib import Path
import sys
from typing import Literal
from pydantic import BaseModel,ConfigDict
from app import midias,processos,producao
from app.estado import gravar_json

TEMPOS={'transcrever':3600,'cortes':3600,'motion':7200,'melhores_cortes':10800,'render':1800,'thumbs':1800}
class ResultadoEditio(BaseModel):
    model_config=ConfigDict(extra='allow')
    projeto:str
    status:Literal['ok','parcial','aguardando_renomear','aguardando_confirmacao','erro']
    arquivos:list[str]=[]
    observacoes:str=''
    etapas:list[dict]=[]
    proxima:str|None=None
    aguardando:dict|None=None
    agenda_proposta:dict|list|None=None
    avisos:list[str]=[]

def script(cfg,nome):
    p=Path(cfg.ferramentas)/'editio'/nome
    if not p.is_file():raise ValueError('Editio não instalada: '+str(p))
    return p

async def detectar(projeto,cfg):
    r=await processos.executar([sys.executable,script(cfg,'editio.py'),'detectar',projeto],timeout=60)
    if r['codigo']:raise ValueError('Falha ao detectar estado Editio: '+r['stderr'][-1000:])
    value=json.loads(r['stdout'])
    if not isinstance(value,dict) or not isinstance(value.get('etapas'),list):raise ValueError('Estado Editio inválido.')
    return value

async def executar(projeto,cfg,etapa,log,extra=None):
    if etapa not in TEMPOS:raise ValueError('Etapa não permitida no motor Editio.')
    script(cfg,'editio.py')
    from app.transcricao import exigir_renomeado
    exigir_renomeado(projeto)
    dados={'projeto':str(projeto),'etapa':etapa,'modo':'app','python':sys.executable,'ferramentas':cfg.ferramentas,'agendar':'nao'}
    anterior=midias.ler(projeto/'.pm/editio_sessao.json',{})
    dados['retomar']=anterior.get('session_id')
    ref=midias.ler(projeto/'.pm/motion_referencia.json',{})
    dados['referencias_motion']=ref
    dados.update(extra or {})
    midias.estado(projeto,etapa,'rodando')
    gravar_json(projeto/'.pm/editio_etapa.json',{'etapa':etapa})
    try:
        value=await producao.chamar(projeto,'editio',dados,ResultadoEditio,log,local=True,timeout=TEMPOS[etapa])
        if value.projeto not in (projeto.name,str(projeto)):raise ValueError('A Editio retornou outro projeto.')
        if value.status=='erro':raise ValueError(value.observacoes or 'Editio falhou.')
        if value.status!='ok':
            midias.estado(projeto,etapa,'aguardando_confirmacao',observacoes=value.observacoes)
            log({'evento':'aguardando_confirmacao','mensagem':value.observacoes or 'A Editio precisa de revisão: '+value.status})
            return value.model_dump()
        for rel in value.arquivos:
            p=(projeto/rel).resolve()
            if Path(rel).is_absolute() or not p.is_relative_to(projeto.resolve()) or not p.is_file() or p.suffix.lower() not in ('.xml','.mp4','.json','.png','.jpg','.psd','.md','.srt','.wav'):
                raise ValueError('Artefato Editio ausente ou inválido: '+rel)
        extensoes={Path(p).suffix.lower() for p in value.arquivos}
        obrigatorio={'.xml','.mp4'} if etapa=='cortes' else {'.mp4'} if etapa in ('motion','render','melhores_cortes') else {'.png'} if etapa=='thumbs' else {'.json'}
        if not obrigatorio.issubset(extensoes):raise ValueError('Etapa não entregou os artefatos obrigatórios: '+etapa)
        result=value.model_dump()
        if etapa=='transcrever':
            resumos=[midias.ler(projeto/r,{}) for r in value.arquivos if r.endswith('.json')]
            resumo=next((r for r in resumos if isinstance(r,dict) and r.get('takes')),None)
            if not resumo:raise ValueError('Falta resumo normalizado da transcrição com takes.')
            result={**resumo,'arquivos':value.arquivos,'observacoes':value.observacoes}
        if etapa=='render':result['final']=True
        gravar_json(projeto/f'.pm/{etapa}.json',result);midias.estado(projeto,etapa,'feito')
        log({'evento':'etapa','status':'concluída','mensagem':projeto.name+' · '+etapa})
        return result
    except BaseException as exc:
        midias.estado(projeto,etapa,getattr(exc,'status','erro'),erro=str(exc));raise
