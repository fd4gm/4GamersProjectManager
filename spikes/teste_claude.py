"""Testes de integração somente leitura; logs em <teste>/.pm/logs/."""
import argparse
import asyncio
import json
from pathlib import Path
import re

from app.claude_bridge import rodar_job_claude


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso", choices=["json", "skills", "mlabs", "youtube", "chrome", "schema"])
    parser.add_argument("--projeto", type=Path, default=Path.home() / "Nextcloud/4Gamers/Midias/Projetos/26-11-26_Teste")
    parser.add_argument("--ferramenta", action="append", default=[], help="Nome exato da ferramenta de leitura descoberto no log init.")
    args = parser.parse_args()
    if args.projeto.resolve().name != "26-11-26_Teste":
        parser.error("Use exclusivamente o projeto 26-11-26_Teste.")
    prompt = (Path(__file__).parents[1] / "app/prompts/fase0.md").read_text(encoding="utf-8")
    prompt = prompt.replace("{caso}", args.caso)
    result = await rodar_job_claude(args.projeto, prompt, ["ToolSearch", *args.ferramenta])
    match = re.search(r"<resultado>\s*(.*?)\s*</resultado>", result.resposta, re.S)
    parsed = None
    try:
        parsed = json.loads(match.group(1) if match else result.resposta)
    except (json.JSONDecodeError, TypeError):
        result.status = "erro"
    if args.caso == "json" and parsed != {"ok": True, "origem": "claude-code-local"}:
        result.status = "erro"
    if isinstance(parsed, dict) and (parsed.get("ok") is False or parsed.get("erro")):
        result.status = "erro"
    print(json.dumps({"caso": args.caso, "status": result.status, "resultado": parsed,
                      "session_id": result.session_id, "log": str(result.log)}, ensure_ascii=False))
    return 0 if result.status == "feito" else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
