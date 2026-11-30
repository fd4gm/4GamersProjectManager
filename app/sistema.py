import asyncio
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile

from app.config import Configuracao


def checar_pasta(value: str) -> dict:
    if not value:
        return {"ok": False, "mensagem": "Não configurada", "existe": False, "gravavel": False}
    path = Path(value)
    try:
        if not path.is_dir():
            return {"ok": False, "mensagem": "Pasta não encontrada", "existe": False, "gravavel": False}
        with NamedTemporaryFile(prefix=".4gamerspm-check-", dir=path) as stream:
            stream.write(b"ok")
            stream.flush()
        return {"ok": True, "mensagem": "Disponível para leitura e escrita", "existe": True, "gravavel": True}
    except OSError as exc:
        return {"ok": False, "mensagem": str(exc), "existe": path.is_dir(), "gravavel": False}


def comando(nome: str, args: list[str]) -> dict:
    executable = shutil.which(nome)
    if not executable:
        return {"ok": False, "mensagem": "Não encontrado no PATH"}
    try:
        result = subprocess.run([executable, *args], capture_output=True, encoding="utf-8", errors="replace",
                                timeout=12, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                                env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        text = (result.stdout or result.stderr).strip()
        return {"ok": result.returncode == 0, "mensagem": text.splitlines()[0] if text else f"Saída {result.returncode}"}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "mensagem": str(exc)}


def photoshop() -> dict:
    if os.name != "nt":
        return {"ok": False, "mensagem": "Disponível apenas no Windows"}
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "Photoshop.Application\\CLSID"):
            return {"ok": True, "mensagem": "Automação COM registrada (sem abrir o Photoshop)"}
    except OSError:
        return {"ok": False, "mensagem": "Automação COM não encontrada"}


async def diagnosticar(config: Configuracao) -> dict:
    nomes = ["ffmpeg", "ffprobe", "claude", "gpu"]
    calls = [("ffmpeg", ["-version"]), ("ffprobe", ["-version"]), ("claude", ["--version"]),
             ("nvidia-smi", ["--query-gpu=name,driver_version", "--format=csv,noheader"])]
    checks = await asyncio.gather(*(asyncio.to_thread(comando, name, args) for name, args in calls))
    pastas = await asyncio.gather(*(asyncio.to_thread(checar_pasta, value) for value in config.model_dump().values()))
    return {"ferramentas": {"python": {"ok": True, "mensagem": f"Python {sys.version.split()[0]} · {sys.executable}"},
                           **dict(zip(nomes, checks)), "photoshop": photoshop()},
            "pastas": dict(zip(config.model_dump(), pastas))}
