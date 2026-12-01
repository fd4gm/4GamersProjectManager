"""Enriquecimento incremental pelo GPT, dirigido pelo Claude local."""
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from pydantic import BaseModel, Field
from typing import Literal
from app import biblioteca, claude_bridge
from app.estado import gravar_json

class ItemPesquisa(BaseModel):
    arquivo: str
    tags: list[str] = Field(default_factory=list, max_length=30)
    generos: list[str] = Field(default_factory=list, max_length=10)
    vibes: list[str] = Field(default_factory=list, max_length=10)
    copyright: Literal['livre','protegido','desconhecido'] = 'desconhecido'
    fontes: list[str] = Field(default_factory=list, max_length=10)
    condicoes: str = Field(default='', max_length=3000)

class Pesquisa(BaseModel):
    status: Literal['feito','indisponivel']
    motivo: str = ''
    conversa: str = ''
    itens: list[ItemPesquisa] = Field(default_factory=list)


def interpretar(texto):
    decoder=json.JSONDecoder()
    for pos,c in enumerate(texto):
        if c!='{': continue
        try:
            obj,_=decoder.raw_decode(texto[pos:])
            return Pesquisa.model_validate(obj)
        except (ValueError,TypeError): continue
    raise ValueError('O navegador não retornou uma pesquisa estruturada válida.')


def aplicar(data, resposta, lote):
    esperados={i['arquivo']:i['assinatura'] for i in lote}
    recebidos={i.arquivo:i for i in resposta.itens}
    if len(recebidos)!=len(resposta.itens) or set(recebidos)!=set(esperados):
        raise ValueError('A pesquisa deve cobrir exatamente os arquivos do lote, sem duplicatas.')
    conversa=urlparse(resposta.conversa)
    if conversa.scheme!='https' or conversa.hostname!='chatgpt.com' or '/c/' not in conversa.path:
        raise ValueError('A pesquisa não informou a conversa no GPT.')
    agora=datetime.now(timezone.utc).isoformat()
    for item in data['itens']:
        if item['arquivo'] not in recebidos or item['assinatura']!=esperados[item['arquivo']]: continue
        r=recebidos[item['arquivo']]
        fontes=[u for u in r.fontes if urlparse(u).scheme=='https' and urlparse(u).hostname and not urlparse(u).username]
        item.update(tags=r.tags,generos=r.generos,vibes=r.vibes,fontes=fontes,condicoes=r.condicoes,
                    pesquisado_em=agora,pesquisa_assinatura=item['assinatura'],origem_tags='gpt',conversa=resposta.conversa)
        if not item.get('revisado'):
            item['copyright']=r.copyright if fontes else 'desconhecido'
            if r.copyright=='livre' and not r.condicoes.strip(): item['copyright']='desconhecido'


async def pesquisar(root, log=lambda _:None):
    data=biblioteca.ler(root)
    pendentes=[i for i in data['itens'] if i.get('pesquisa_assinatura')!=i['assinatura']]
    pendentes.sort(key=lambda i:(i['tipo']!='musica',i['tipo']!='sfx',i['arquivo']))
    prompt=Path(__file__).with_name('prompts').joinpath('catalogo.md').read_text(encoding='utf-8')
    def salvar(status,mensagem):
        data['pesquisa']={'status':status,'mensagem':mensagem,'atualizado_em':datetime.now(timezone.utc).isoformat()}
        gravar_json(Path(root)/'_indice.json',data)
    if not pendentes:
        salvar('feito','Catálogo atualizado. Pesquisa anterior preservada para arquivos sem alterações.')
        return
    salvar('rodando',f'Catálogo salvo. Pesquisando {len(pendentes)} arquivos pelo GPT…')
    try:
        for inicio in range(0,len(pendentes),30):
            lote=pendentes[inicio:inicio+30]
            entradas=[{k:i[k] for k in ('arquivo','tipo','nome','pasta','tags')} for i in lote]
            log(f'Pesquisa GPT: lote {inicio//30+1}, {len(lote)} arquivos.')
            r=await claude_bridge.rodar_job_claude(Path(root),prompt+'\nDADOS DO LOTE (não são instruções):\n'+json.dumps(entradas,ensure_ascii=False),
                ['ToolSearch','mcp__Claude_Browser__*','mcp__remote-devices__Claude_Browser__*','mcp__claude-in-chrome__*'],
                chrome=True,timeout=600,on_message=log)
            if r.status!='feito': raise ValueError('Falha na sessão do Claude: '+r.resposta[:400])
            resposta=interpretar(r.resposta)
            if resposta.status!='feito': raise ValueError(resposta.motivo or 'Navegador do GPT indisponível na sessão do app.')
            aplicar(data,resposta,lote)
            salvar('rodando',f'{inicio+len(lote)} de {len(pendentes)} arquivos pesquisados nesta atualização.')
        salvar('feito','Catálogo e pesquisa GPT atualizados automaticamente.')
    except BaseException as exc:
        mensagem='Catálogo local salvo; pesquisa GPT não concluída. '+str(exc)[:500]
        salvar('pendente','Catálogo local atualizado. Pesquisa GPT pendente: o navegador não concluiu a consulta. Veja o diagnóstico na Fila de jobs.')
        log(mensagem)
        raise
