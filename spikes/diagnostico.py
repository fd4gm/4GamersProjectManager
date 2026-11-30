"""Inventário de leitura da Fase 0; não abre mídias nem altera projetos."""
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def diagnostico():
    midias = Path.home() / "Nextcloud/4Gamers/Midias"
    packages = {}
    for module, package in {
        "claude_agent_sdk": "claude-agent-sdk", "psd_tools": "psd-tools",
        "mediapipe": "mediapipe", "win32com": "pywin32", "PIL": "Pillow",
        "pytest": "pytest",
    }.items():
        try:
            packages[module] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            packages[module] = None
    commands = {}
    for name, args in {"claude": ["--version"], "ffmpeg": ["-version"],
                       "nvidia-smi": ["--query-gpu=name,driver_version", "--format=csv,noheader"]}.items():
        executable = shutil.which(name)
        if executable:
            try:
                proc = subprocess.run([executable, *args], capture_output=True, text=True,
                                      encoding="utf-8", errors="replace", timeout=30)
                commands[name] = {"codigo": proc.returncode, "saida": proc.stdout.splitlines()[:2], "erro": proc.stderr}
            except (OSError, subprocess.TimeoutExpired) as exc:
                commands[name] = {"erro": str(exc)}
        else:
            commands[name] = {"erro": "Não encontrado no PATH"}
    paths = {
        "projetos": midias / "Projetos", "teste": midias / "Projetos/26-11-26_Teste",
        "modelo_psd": midias / "Projetos/1_ProjetoBase/Thumbs/Projeto.psd",
        "recortes": midias / "Biblioteca/Imagens/ParaThumb/GPT/PNG",
        "ferramentas": midias / "Projetos/_ferramentas",
    }
    return {"python": sys.version, "executavel": sys.executable,
            "pacotes": packages, "comandos": commands,
            "caminhos": {k: {"caminho": str(p), "existe": p.exists()} for k, p in paths.items()}}


if __name__ == "__main__":
    os.environ["PYTHONIOENCODING"] = "utf-8"
    print(json.dumps(diagnostico(), ensure_ascii=False, indent=2))
