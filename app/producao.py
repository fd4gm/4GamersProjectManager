"""Etapas Claude com contratos JSON e artefatos verificados em disco."""
import json
from pathlib import Path
import re
from pydantic import BaseModel, Field
from app import midias, formatos
from app.estado import gravar_json
from app.claude_bridge import rodar_job_claude
from app.transcricao import exigir_renomeado


class Identificacao(BaseModel):
    formato: str
    confianca: float = Field(ge=0, le=1)
    evidencia: str
    variacoes: list[str] = []
    observacoes: str = ''


class Artefatos(BaseModel):
    arquivos: list[str] = Field(min_length=1)
    observacoes: str = ''


class AguardandoResposta(ValueError):
    status = 'aguardando_resposta'


def extrair_json(text):
    text = text.strip()
    blocos=re.findall(r'```json\s*([\s\S]*?)```',text)
    if len(blocos)==1:
        return json.loads(blocos[0])
    if '<resultado>' in text:
        text = text.split('<resultado>', 1)[1].split('</resultado>', 1)[0]
    if text.startswith('```'):
        text = re.sub(r'^```(?:json)?\s*|\s*```$', '', text)
    return json.loads(text)


def prompt(nome, dados):
    return (Path(__file__).parent / 'prompts' / (nome + '.md')).read_text(encoding='utf-8') + '\nEm retomada, resposta_usuario corrige e tem prioridade sobre instruções anteriores. Reutilize o trabalho salvo. Se precisar de esclarecimento, retorne JSON {"status":"aguardando_resposta","pergunta":"pergunta concreta"}; não declare conclusão sem os artefatos exigidos.\nDADOS:\n' + json.dumps(dados, ensure_ascii=False, default=str)


async def chamar(projeto, etapa, dados, modelo, log, local=False, timeout=None):
    log({'evento':'progresso','percentual':10,'mensagem':'Sessão Claude em execução. A porcentagem avança por etapas; duração variável.'})
    leitura=['Read','Skill'] if etapa=='textos' else ['Read']
    if etapa=='episodio': leitura=['Read','ToolSearch','mcp__youtube-4gamers__listar_videos','mcp__claude_ai_mLabs__list_scheduled_posts']
    if etapa=='agenda': leitura=['ToolSearch','mcp__claude_ai_mLabs__list_profiles','mcp__claude_ai_mLabs__list_scheduled_posts']
    result = await rodar_job_claude(projeto, prompt(etapa, dados),
        ['Skill','Read','Glob','Grep','Bash','Write','Edit'] if local else leitura,
        local=local, retomar=dados.get('retomar'), timeout=timeout or (1800 if local else 180), on_message=log)
    gravar_json(projeto / f'.pm/{etapa}_sessao.json', {'session_id': result.session_id, 'log': str(result.log), 'resposta': result.resposta})
    if result.status != 'feito':
        raise ValueError(result.resposta)
    try:
        parsed=extrair_json(result.resposta)
        if isinstance(parsed,dict) and parsed.get('status')=='aguardando_resposta':
            raise AguardandoResposta(str(parsed.get('pergunta') or result.resposta))
        return modelo.model_validate(parsed)
    except AguardandoResposta:
        raise
    except (ValueError, TypeError) as exc:
        if result.session_id and result.resposta.strip() and not result.resposta.lstrip().startswith(('{','[','```')):
            raise AguardandoResposta(result.resposta) from exc
        raise ValueError(f'Resposta inválida: {result.resposta}\n{exc}') from exc


async def identificar(projeto, cfg, log, extra=None):
    exigir_renomeado(projeto)
    takes = midias.ler(projeto / '.pm/transcricao.json', {}).get('takes', [])
    if not takes:
        raise ValueError('Transcrição ainda não disponível.')
    dados = {'pasta': projeto.name, 'formatos': formatos.ler(cfg.projetos),
             'takes': [[s for s in t['segmentos'] if s['inicio'] < 180] for t in takes]}
    dados.update(extra or {})
    value = await chamar(projeto, 'formato', dados, Identificacao, log)
    if value.formato not in formatos.mapa(cfg.projetos):
        raise ValueError('Claude sugeriu um formato fora da lista configurada.')
    gravar_json(projeto / '.pm/formato.json', value.model_dump())
    midias.estado(projeto, 'formato', 'aguardando_confirmacao')
    return value.model_dump()


def confirmar_formato(projeto, cfg, chave):
    if chave not in formatos.mapa(cfg.projetos):
        raise ValueError('Formato inválido.')
    value = midias.ler(projeto / '.pm/formato.json', {})
    value.update(formato=chave, confirmado=True)
    gravar_json(projeto / '.pm/formato.json', value)
    midias.estado(projeto, 'formato', 'feito')
    return value


def contexto_producao(projeto, cfg):
    exigir_renomeado(projeto)
    value = midias.ler(projeto / '.pm/formato.json', {})
    if not value.get('confirmado'):
        raise ValueError('Confirme o formato antes da edição.')
    regra = formatos.regra(cfg.projetos, value['formato'])
    if not regra or not regra['etapas']:
        raise ValueError('Este formato apenas organiza mídias.')
    return {'projeto': str(projeto), 'ferramentas': cfg.ferramentas, 'biblioteca': cfg.biblioteca,
            'python': __import__('sys').executable, 'regra': regra,
            'etapas_concluidas_manualmente': [e for e,v in midias.ler(projeto/'.pm/estado.json',{}).get('etapas',{}).items() if v.get('manual') and v.get('status')=='feito']}


async def editar(projeto, cfg, etapa, log, extra=None):
    dados = {**contexto_producao(projeto, cfg), **(extra or {})}
    if etapa not in dados['regra']['etapas']:
        raise ValueError('Etapa desativada neste formato.')
    if etapa in ('motion','melhores_cortes'):
        from app.biblioteca import referencia, permitidos
        from app.render import fonte
        dados['fonte']=str(fonte(projeto,'cortes' if etapa=='motion' else 'render'))
        dados['referencia']=referencia(projeto,cfg,dados['regra']['chave'])
        dados['biblioteca']=permitidos(cfg.biblioteca,dados['regra'])
        gravar_json(projeto/'.pm/biblioteca.json',{'itens':dados['biblioteca']})
        dados['biblioteca'] = str(projeto/'.pm/biblioteca.json')
        if etapa=='melhores_cortes' and not dados['regra']['longo']:
            raise ValueError('Melhores cortes exige um formato longo.')
    midias.estado(projeto, etapa, 'rodando')
    try:
        value = await chamar(projeto, etapa, dados, Artefatos, log, local=True)
        log({'evento':'progresso','percentual':95,'mensagem':'Validando os arquivos entregues.'})
        if etapa in ('motion','melhores_cortes') and not any(Path(p).suffix.lower()=='.mp4' for p in value.arquivos):
            raise ValueError('A etapa precisa entregar um MP4 real.')
        if etapa == 'cortes' and not {'.xml', '.mp4'}.issubset({Path(p).suffix.lower() for p in value.arquivos}):
            raise ValueError('O corte precisa entregar XML e MP4; consulte o log e continue a sessão no terminal.')
        for relativo in value.arquivos:
            path = (projeto / relativo).resolve()
            if not path.is_relative_to(projeto.resolve()) or not path.is_file() or path.suffix.lower() not in ('.xml','.mp4','.json','.png','.psd','.md'):
                raise ValueError('Artefato ausente ou fora do projeto: ' + relativo)
        gravar_json(projeto / f'.pm/{etapa}.json', value.model_dump())
        midias.estado(projeto, etapa, 'feito')
        return value.model_dump()
    except BaseException as exc:
        midias.estado(projeto, etapa, getattr(exc,'status','erro'), erro=str(exc) or 'Cancelado')
        raise


async def transcrever_assistido(projeto,cfg,log,extra):
    exigir_renomeado(projeto)
    dados={'projeto':str(projeto),'ferramentas':cfg.ferramentas,'python':__import__('sys').executable,**extra}
    midias.estado(projeto,'transcrever','rodando')
    try:
        value=await chamar(projeto,'transcrever',dados,Artefatos,log,local=True)
        for rel in value.arquivos:
            path=(projeto/rel).resolve()
            if not path.is_relative_to((projeto/'CorteAuto').resolve()) or not path.is_file():raise ValueError('Resultado fora de CorteAuto ou ausente: '+rel)
        # O contrato exige um resumo normalizado para identificação de formato.
        resumos=[midias.ler(projeto/rel,{}) for rel in value.arquivos if rel.lower().endswith('.json')]
        resumo=next((r for r in resumos if isinstance(r,dict) and isinstance(r.get('takes'),list) and r['takes']),None)
        if resumo is None:raise ValueError('Falta o JSON de transcrição com takes e segmentos.')
        gravar_json(projeto/'.pm/transcricao.json',resumo)
        midias.estado(projeto,'transcrever','feito')
    except BaseException as exc:
        midias.estado(projeto,'transcrever',getattr(exc,'status','erro'),erro=str(exc))
        raise
