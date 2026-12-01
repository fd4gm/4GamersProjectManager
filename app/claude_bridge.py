"""Porta única para Claude Code local, com log de cada mensagem do SDK."""
import asyncio
from dataclasses import asdict, dataclass, is_dataclass
import json
from pathlib import Path
import shutil
from uuid import uuid4

from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query, HookMatcher
from app.permissoes_claude import criar_hook
from app.orientacoes import execucao_atual


@dataclass
class ResultadoJob:
    id: str
    session_id: str | None
    status: str
    resposta: str
    log: Path


async def rodar_job_claude(
    projeto: Path, prompt: str, ferramentas: list[str],
    modo: str = "dontAsk", retomar: str | None = None,
    timeout: float = 180,
    local: bool = False, on_message=None, chrome: bool = False, web: bool = False,
) -> ResultadoJob:
    """Fase 0: ferramentas explicitamente permitidas, sem autorização genérica.

    dontAsk nega ferramentas não permitidas em vez de travar aguardando um
    diálogo invisível. Não serve como aprovação para operações públicas.
    """
    if modo != "dontAsk":
        raise ValueError("A prova de conceito aceita somente dontAsk.")
    projeto = projeto.resolve(strict=True)
    cli = shutil.which("claude")
    if cli is None:
        raise RuntimeError("Claude Code não encontrado no PATH.")
    job_id = uuid4().hex
    pasta = projeto / ".pm/logs"
    pasta.mkdir(parents=True, exist_ok=True)
    log = pasta / f"{job_id}.jsonl"
    resultado = ResultadoJob(job_id, None, "erro", "SDK não retornou resultado final.", log)
    stderr_linhas: list[str] = []  # últimas linhas do stderr do Claude Code, para diagnosticar quedas (ex.: exit 129)
    def _stderr(linha: str) -> None:
        stderr_linhas.append(linha.rstrip()[:500])
        del stderr_linhas[:-40]
    contexto=execucao_atual.get() if local else None
    receber=(lambda: contexto[0].receber_orientacoes(contexto[1])) if contexto else None
    async def depois(entrada,tool_use_id,context):
        texto=receber() if receber else ''
        return {'hookSpecificOutput':{'hookEventName':'PostToolUse','additionalContext':texto}} if texto else {}
    options = ClaudeAgentOptions(
        cwd=projeto, cli_path=cli, setting_sources=["user", "project"],
        # web=True: pesquisa na internet pelo próprio Claude (WebSearch/WebFetch), sem navegador.
        tools=["Read", "Glob", "Grep", "Skill", "Bash", "Write", "Edit"] if local else ["ToolSearch", "Skill", "Read"] + (["WebSearch", "WebFetch"] if web else []), skills="all",
        permission_mode="dontAsk", allowed_tools=ferramentas,
        disallowed_tools=["Agent", "WebFetch", "WebSearch"] if local else ["Bash", "Write", "Edit", "Agent"],
        strict_mcp_config=local,
        hooks={'PreToolUse': [HookMatcher(hooks=[criar_hook(projeto,receber)], on_failure='block')],
               'PostToolUse':[HookMatcher(hooks=[depois],on_failure='block')]} if local else None,
        extra_args={"chrome": None} if chrome else {},
        resume=retomar, max_turns=80 if web else 50 if local or chrome else 8,
        max_buffer_size=32*1024*1024,
        stderr=_stderr,
        env={"PYTHONIOENCODING": "utf-8"},
    )
    with log.open("x", encoding="utf-8") as stream:
        try:
            if contexto:contexto[0].sessoes.add(contexto[1])
            async with asyncio.timeout(timeout):
                async for message in query(prompt=prompt, options=options):
                    payload = asdict(message) if is_dataclass(message) else str(message)
                    if isinstance(payload,dict):
                        resultado.session_id=payload.get('session_id') or (payload.get('data') or {}).get('session_id') or resultado.session_id
                    entry = {"tipo": type(message).__name__, "mensagem": payload}
                    stream.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
                    stream.flush()
                    if on_message:
                        # O JSONL mantém o registro integral; SSE não transporta imagens base64 ou assinaturas de raciocínio.
                        resumo={'tipo':entry['tipo']}
                        if isinstance(payload,dict):
                            resumo['session_id']=resultado.session_id
                            resumo['conteudo']=[{k:v for k,v in bloco.items() if k in ('text','name','input','is_error')} for bloco in payload.get('content',[]) if isinstance(bloco,dict)] if isinstance(payload.get('content'),list) else str(payload.get('result',payload.get('subtype','')))
                        on_message(json.dumps(resumo,ensure_ascii=False,default=str)[:6000])
                    if not on_message:
                        print(json.dumps(entry, ensure_ascii=False, default=str), flush=True)
                    if isinstance(message, ResultMessage):
                        resultado.session_id = message.session_id
                        resultado.status = "erro" if message.is_error else "feito"
                        resultado.resposta = message.result or ""
        except Exception as exc:
            resultado.status = "erro"
            resultado.resposta = f"{type(exc).__name__}: {exc}"
            if stderr_linhas:
                resultado.resposta += " | stderr do Claude Code (últimas linhas): " + " / ".join(stderr_linhas[-15:])
            stream.write(json.dumps({"tipo": "erro", "mensagem": resultado.resposta}, ensure_ascii=False) + "\n")
        finally:
            if contexto:contexto[0].encerrar_orientacoes(contexto[1])
    return resultado

