import asyncio
from dataclasses import dataclass
import json

import pytest

from app import claude_bridge as bridge


@dataclass
class FakeResult:
    session_id: str = "sessao-teste"
    is_error: bool = False
    result: str = '{"ok": true}'


def test_stream_salva_resultado_e_permissoes(tmp_path, monkeypatch):
    seen = {}

    async def query(*, prompt, options):
        seen["options"] = options
        yield FakeResult()

    monkeypatch.setattr(bridge.shutil, "which", lambda _: "claude.exe")
    monkeypatch.setattr(bridge, "query", query)
    monkeypatch.setattr(bridge, "ResultMessage", FakeResult)
    result = asyncio.run(bridge.rodar_job_claude(tmp_path, "teste", ["ToolSearch"]))
    assert result.status == "feito"
    assert result.session_id == "sessao-teste"
    entry = json.loads(result.log.read_text(encoding="utf-8"))
    assert entry["mensagem"]["result"] == '{"ok": true}'
    assert seen["options"].permission_mode == "dontAsk"
    assert seen["options"].allowed_tools == ["ToolSearch"]
    assert seen["options"].cli_path == "claude.exe"


def test_erro_de_transporte_nao_vira_sucesso(tmp_path, monkeypatch):
    async def query(**kwargs):
        raise OSError("conexao interrompida")
        yield  # pragma: no cover

    monkeypatch.setattr(bridge.shutil, "which", lambda _: "claude.exe")
    monkeypatch.setattr(bridge, "query", query)
    result = asyncio.run(bridge.rodar_job_claude(tmp_path, "teste", []))
    assert result.status == "erro"
    assert "conexao interrompida" in result.resposta
    assert json.loads(result.log.read_text(encoding="utf-8"))["tipo"] == "erro"


def test_ausencia_de_resultado_final_e_erro(tmp_path, monkeypatch):
    async def query(**kwargs):
        yield "mensagem parcial"

    monkeypatch.setattr(bridge.shutil, "which", lambda _: "claude.exe")
    monkeypatch.setattr(bridge, "query", query)
    result = asyncio.run(bridge.rodar_job_claude(tmp_path, "teste", []))
    assert result.status == "erro"
    assert result.session_id is None


def test_fase_zero_rejeita_permissao_ampla(tmp_path):
    with pytest.raises(ValueError):
        asyncio.run(bridge.rodar_job_claude(tmp_path, "teste", [], modo="bypassPermissions"))
