"""Porta única para Claude Code local, com log de cada mensagem do SDK."""
import asyncio
from dataclasses import asdict, dataclass, is_dataclass
import json
from pathlib import Path
import shutil
from uuid import uuid4

from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query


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
    options = ClaudeAgentOptions(
        cwd=projeto, cli_path=cli, setting_sources=["user", "project"],
        tools=["ToolSearch", "Skill"], skills="all",
        permission_mode="dontAsk", allowed_tools=ferramentas,
        disallowed_tools=["Bash", "Write", "Edit", "Agent"],
        resume=retomar, max_turns=8,
        env={"PYTHONIOENCODING": "utf-8"},
    )
    with log.open("x", encoding="utf-8") as stream:
        try:
            async with asyncio.timeout(timeout):
                async for message in query(prompt=prompt, options=options):
                    payload = asdict(message) if is_dataclass(message) else str(message)
                    entry = {"tipo": type(message).__name__, "mensagem": payload}
                    stream.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
                    stream.flush()
                    print(json.dumps(entry, ensure_ascii=False, default=str), flush=True)
                    if isinstance(message, ResultMessage):
                        resultado.session_id = message.session_id
                        resultado.status = "erro" if message.is_error else "feito"
                        resultado.resposta = message.result or ""
        except Exception as exc:
            resultado.status = "erro"
            resultado.resposta = f"{type(exc).__name__}: {exc}"
            stream.write(json.dumps({"tipo": "erro", "mensagem": resultado.resposta}, ensure_ascii=False) + "\n")
    return resultado

