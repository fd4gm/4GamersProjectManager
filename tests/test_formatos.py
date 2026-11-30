from datetime import date

import pytest

from app import formatos
from app.projetos import criar, listar
from tests.test_fase1 import HEADERS, client, make_root  # noqa: F401  (fixture reaproveitada)


def test_sugestoes_sem_acento():
    assert formatos.chave_sugerida("Resposta Rápida!") == "RespostaRapida"
    assert formatos.chave_sugerida("Leilão das Peças") == "LeilaoDasPecas"
    assert formatos.sigla_sugerida("Quem sou Eu?") == "QSE"


def test_padrao_sem_arquivo_e_edicao(tmp_path):
    root = make_root(tmp_path)
    assert [f["chave"] for f in formatos.ler(str(root))][:2] == ["Ads", "CTAs"]
    assert not (root / formatos.ARQUIVO).exists()  # ler não grava nada
    formatos.adicionar(str(root), formatos.Formato(chave="Unboxing", nome="Unboxing"))
    assert "Unboxing" in formatos.mapa(str(root))
    assert criar(str(root), date(2026, 12, 1), "Unboxing")["titulo"] == "Unboxing"
    with pytest.raises(FileExistsError):
        formatos.adicionar(str(root), formatos.Formato(chave="unboxing", nome="Outro"))
    formatos.excluir(str(root), "Unboxing")
    item = next(p for p in listar(str(root)) if p["nome"] == "26-12-01_Unboxing")
    assert item["formato_conhecido"] is False  # projeto antigo continua listado
    with pytest.raises(ValueError):
        criar(str(root), date(2026, 12, 2), "Unboxing")


@pytest.mark.parametrize("chave", ["Leilão", "Tier List", "Tier_List", "Tier-List", "1Formato", ""])
def test_chave_invalida(chave):
    with pytest.raises(ValueError):
        formatos.Formato(chave=chave, nome="X")


def test_rotas_formatos(client):  # noqa: F811
    base = client.get("/api/formatos").json()
    assert base["editavel"] and len(base["formatos"]) == 10
    r = client.post("/api/formatos", json={"chave": "Review", "nome": "Review", "sigla": ""}, headers=HEADERS)
    assert r.status_code == 201 and r.json()["formatos"][-1]["sigla"] == "RE"
    assert client.post("/api/formatos", json={"chave": "Review", "nome": "R"}, headers=HEADERS).status_code == 409
    assert client.post("/api/formatos", json={"chave": "Révia", "nome": "R"}, headers=HEADERS).status_code == 422
    assert client.delete("/api/formatos/Review").status_code == 403  # sem cabeçalho local
    r = client.delete("/api/formatos/Review", headers=HEADERS)
    assert r.status_code == 200 and all(f["chave"] != "Review" for f in r.json()["formatos"])
    assert client.delete("/api/formatos/NaoExiste", headers=HEADERS).json()["detail"] == "Formato não encontrado."
    assert "Review" not in client.get("/").text
