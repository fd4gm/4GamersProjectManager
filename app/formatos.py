"""Formatos de projeto editáveis pela tela de Configurações.

A lista fica em `<pasta de projetos>/_formatos.json`, ao lado dos projetos, para que
todos os PCs que sincronizam a mesma pasta vejam os mesmos formatos. Enquanto o arquivo
não existe, vale a lista padrão abaixo (nada é gravado só por abrir o app).
"""
import json
from pathlib import Path
import re
import threading
import unicodedata

from pydantic import BaseModel, field_validator

from app.estado import gravar_json

ARQUIVO = "_formatos.json"
PADRAO = [
    {"chave": "Ads", "nome": "Anúncios", "sigla": "AD"},
    {"chave": "CTAs", "nome": "CTAs", "sigla": "CTA"},
    {"chave": "PodCast", "nome": "PodCast", "sigla": "PC"},
    {"chave": "QuemSouEu", "nome": "Quem sou Eu?", "sigla": "?"},
    {"chave": "RespostaRapida", "nome": "Resposta Rápida!", "sigla": "RR"},
    {"chave": "LDP", "nome": "Leilão das Peças", "sigla": "LP"},
    {"chave": "X1Sorte", "nome": "X1 da Sorte", "sigla": "X1"},
    {"chave": "Viral", "nome": "Viral", "sigla": "V"},
    {"chave": "DiaDia", "nome": "Dia&Dia", "sigla": "DD"},
    {"chave": "TierList", "nome": "Tier List", "sigla": "TL"},
]
# A chave vira o sufixo da pasta (AA-MM-DD_<chave>): sem acento, ç, espaço, "_" ou "-".
CHAVE = re.compile(r"^[A-Za-z][A-Za-z0-9]{0,29}$")
LONGOS = {'PodCast', 'QuemSouEu', 'RespostaRapida', 'LDP', 'X1Sorte', 'DiaDia', 'TierList'}
_lock = threading.Lock()


class Formato(BaseModel):
    chave: str
    nome: str
    sigla: str = ""
    longo: bool = False

    @field_validator("chave")
    @classmethod
    def chave_valida(cls, value: str) -> str:
        value = value.strip()
        if not CHAVE.fullmatch(value):
            raise ValueError("O nome na pasta deve ter só letras e números, sem acento, ç, espaço, _ ou -, começando por letra.")
        return value

    @field_validator("nome")
    @classmethod
    def nome_valido(cls, value: str) -> str:
        value = value.strip()
        if not value or len(value) > 40:
            raise ValueError("Informe o nome do formato (até 40 caracteres).")
        return value

    @field_validator("sigla")
    @classmethod
    def sigla_valida(cls, value: str) -> str:
        return value.strip()[:3]


def chave_sugerida(nome: str) -> str:
    """'Resposta Rápida!' -> 'RespostaRapida'."""
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    partes = re.findall(r"[A-Za-z0-9]+", sem_acento)
    chave = "".join(p[:1].upper() + p[1:] for p in partes)
    return chave.lstrip("0123456789")[:30]


def sigla_sugerida(nome: str) -> str:
    partes = re.findall(r"[A-Za-z0-9]+", unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode())
    if len(partes) >= 2:
        return "".join(p[0] for p in partes)[:3].upper()
    return (partes[0][:2] if partes else "4G").upper()


def _arquivo(pasta_projetos: str) -> Path | None:
    if not pasta_projetos:
        return None
    root = Path(pasta_projetos)
    return root / ARQUIVO if root.is_dir() else None


def ler(pasta_projetos: str) -> list[dict]:
    path = _arquivo(pasta_projetos)
    if path is None or not path.exists():
        return [dict(f) for f in PADRAO]
    data = json.loads(path.read_text(encoding="utf-8"))
    itens = [Formato.model_validate(f).model_dump() for f in data.get("formatos", [])]
    for item in itens:
        item["sigla"] = item["sigla"] or sigla_sugerida(item["nome"])
    return itens


def mapa(pasta_projetos: str) -> dict[str, str]:
    """{chave: nome}; se o arquivo estiver ilegível, cai na lista padrão."""
    try:
        return {f["chave"]: f["nome"] for f in ler(pasta_projetos)}
    except (OSError, ValueError):
        return {f["chave"]: f["nome"] for f in PADRAO}


def siglas(pasta_projetos: str) -> dict[str, str]:
    try:
        return {f["chave"]: f["sigla"] for f in ler(pasta_projetos)}
    except (OSError, ValueError):
        return {f["chave"]: f["sigla"] for f in PADRAO}


def _gravar(pasta_projetos: str, itens: list[dict]) -> None:
    path = _arquivo(pasta_projetos)
    if path is None:
        raise ValueError("Configure uma pasta de projetos válida antes de editar os formatos.")
    gravar_json(path, {"versao": 1, "formatos": itens})


def adicionar(pasta_projetos: str, novo: Formato) -> list[dict]:
    with _lock:
        itens = ler(pasta_projetos)
        if any(f["chave"].casefold() == novo.chave.casefold() for f in itens):
            raise FileExistsError(f"Já existe um formato com o nome na pasta “{novo.chave}”.")
        item = novo.model_dump()
        item["sigla"] = item["sigla"] or sigla_sugerida(item["nome"])
        itens.append(item)
        _gravar(pasta_projetos, itens)
        return itens


def excluir(pasta_projetos: str, chave: str) -> list[dict]:
    with _lock:
        itens = ler(pasta_projetos)
        restantes = [f for f in itens if f["chave"] != chave]
        if len(restantes) == len(itens):
            raise KeyError("Formato não encontrado.")
        if not restantes:
            raise ValueError("Mantenha pelo menos um formato.")
        _gravar(pasta_projetos, restantes)
        return restantes
