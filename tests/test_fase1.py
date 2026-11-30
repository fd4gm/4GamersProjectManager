from datetime import date
import json
from pathlib import Path
import time

from fastapi.testclient import TestClient
import pytest

from app.config import Configuracao, ConfigStore
from app.jobs import Jobs
from app.main import create_app
from app.projetos import criar, listar, resolver

HEADERS = {"X-PM-Request": "1"}


def make_root(tmp_path: Path, name="Projetos"):
    root = tmp_path / name
    model = root / "1_ProjetoBase"
    (model / "Thumbs").mkdir(parents=True)
    (model / "Thumbs/modelo.txt").write_text("original", encoding="utf-8")
    (model / "Midia").mkdir()
    return root


def make_config(root):
    return Configuracao(projetos=str(root), ferramentas=str(root / "_ferramentas"),
                        biblioteca=str(root / "Biblioteca"), relatorios=str(root / "_relatorios"))


@pytest.fixture
def client(tmp_path):
    root = make_root(tmp_path)
    config_path = tmp_path / "config.json"
    ConfigStore(config_path).salvar(make_config(root))
    with TestClient(create_app(config_path, tmp_path / "local", intervalo=.01)) as client:
        yield client


def test_criar_copia_modelo_e_nao_sobrescreve(tmp_path):
    root = make_root(tmp_path)
    item = criar(str(root), date(2026, 11, 26), "Ads")
    assert item["nome"] == "26-11-26_Ads"
    assert (root / item["nome"] / "Thumbs/modelo.txt").read_text() == "original"
    assert item["status"] == "aguardando_confirmacao"
    with pytest.raises(FileExistsError):
        criar(str(root), date(2026, 11, 26), "Ads")
    assert (root / "1_ProjetoBase/Thumbs/modelo.txt").read_text() == "original"


def test_listagem_ignora_auxiliares_e_isola_estado_corrompido(tmp_path):
    root = make_root(tmp_path)
    (root / "_ferramentas").mkdir()
    (root / "26-11-12_LDP-Ep1/.pm").mkdir(parents=True)
    (root / "26-11-12_LDP-Ep1/.pm/estado.json").write_text("{quebrado", encoding="utf-8")
    (root / "26-11-26_Teste").mkdir()
    items = listar(str(root))
    assert len(items) == 2
    assert items[0]["nome"] == "26-11-26_Teste"
    assert items[1]["status"] == "erro"
    with pytest.raises(ValueError):
        resolver(root, "../outra-pasta")


def test_config_portavel_e_persistente(client, tmp_path):
    other = make_root(tmp_path, "OutroPC")
    (other / "26-11-26_Teste").mkdir()
    config = make_config(other).model_dump()
    assert client.put("/api/config", json=config, headers=HEADERS).status_code == 200
    assert client.get("/api/config").json()["config"] == config
    assert client.get("/api/projetos").json()[0]["nome"] == "26-11-26_Teste"
    assert ConfigStore(tmp_path / "config.json").ler().projetos == str(other)
    config["projetos"] = "relativo"
    assert client.put("/api/config", json=config, headers=HEADERS).status_code == 422


def test_paginas_e_seguranca(client):
    for route in ("/", "/jobs", "/configuracoes", "/partials/projetos"):
        response = client.get(route)
        assert response.status_code == 200, response.text
    assert client.get("/static/vendor/alpine-3.14.9.min.js").status_code == 200
    assert client.get("/assets/sfx/success.wav").status_code == 200
    assert client.post("/api/jobs/teste").status_code == 403
    assert client.post("/api/jobs/teste", headers={**HEADERS, "Origin": "https://externo.example"}).status_code == 403
    assert client.get("/", headers={"Host": "externo.example"}).status_code == 400


def test_job_persiste_e_sse_reconecta(client):
    job = client.post("/api/jobs/teste", headers=HEADERS).json()
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        current = client.get("/api/jobs").json()[0]
        if current["status"] == "feito":
            break
        time.sleep(.03)
    assert current["progresso"] == 100
    response = client.get(f"/api/jobs/{job['id']}/eventos")
    assert "text/event-stream" in response.headers["content-type"]
    assert "10/10" in response.text and "event: fim" in response.text
    ids = [int(line[4:]) for line in response.text.splitlines() if line.startswith("id: ")]
    replay = client.get(f"/api/jobs/{job['id']}/eventos", headers={"Last-Event-ID": str(ids[-1])})
    assert "event: log" not in replay.text
    assert "event: fim" in replay.text


def test_cancelar_job_na_fila_e_reenviar(client):
    first = client.post("/api/jobs/teste", headers=HEADERS).json()
    second = client.post("/api/jobs/teste", headers=HEADERS).json()
    canceled = client.post(f"/api/jobs/{second['id']}/cancelar", headers=HEADERS).json()
    assert canceled["status"] == "cancelado"
    assert client.post(f"/api/jobs/{first['id']}/reenviar", headers=HEADERS).status_code == 409
    retry = client.post(f"/api/jobs/{second['id']}/reenviar", headers=HEADERS)
    assert retry.status_code == 201 and retry.json()["id"] != second["id"]


def test_reinicio_recupera_job_interrompido(tmp_path):
    queue = Jobs(tmp_path / "jobs.db")
    queue.preparar()
    job = queue.criar()
    queue.atualizar(job["id"], "rodando", 40, "4/10")
    restarted = Jobs(queue.path)
    restarted.preparar()
    assert restarted.obter(job["id"])["status"] == "erro"
    assert "interrompida" in restarted.logs(job["id"])[-1]["mensagem"]


def test_cancelamento_impede_progresso_posterior(tmp_path):
    queue = Jobs(tmp_path / "jobs.db")
    queue.preparar()
    job = queue.criar()
    queue.atualizar(job["id"], "rodando", 30, "3/10")
    queue.cancelar(job["id"])
    assert not queue.atualizar(job["id"], "feito", 100, "10/10")
    assert queue.obter(job["id"])["progresso"] == 30
    assert queue.obter(job["id"])["status"] == "cancelado"


def test_api_criacao_e_duplicidade(client):
    payload = {"data": "2026-11-26", "formato": "Ads"}
    created = client.post("/api/projetos", json=payload, headers=HEADERS)
    assert created.status_code == 201
    assert client.post("/api/projetos", json=payload, headers=HEADERS).status_code == 409
    assert client.get("/api/projetos/26-11-26_Ads").json()["status"] == "aguardando_confirmacao"
    assert client.post("/api/projetos", json={**payload, "formato": "../fora"}, headers=HEADERS).status_code == 400
