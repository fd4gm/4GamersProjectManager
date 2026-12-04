import os
from pathlib import Path
import json

from pydantic import BaseModel, ConfigDict, field_validator

from app.estado import gravar_json


def dados_locais() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local/share")) / "4GamersPM"


def arquivo_config() -> Path:
    return Path(os.environ.get("APPDATA", Path.home() / ".config")) / "4GamersPM/config.json"


class Configuracao(BaseModel):
    model_config = ConfigDict(extra="forbid")
    projetos: str
    ferramentas: str
    biblioteca: str
    relatorios: str
    entrada_mlabs: str = ""
    motor_producao: str = 'editio'

    @field_validator('motor_producao')
    @classmethod
    def motor_valido(cls,value):
        if value not in ('editio','legado'):raise ValueError('Motor deve ser editio ou legado.')
        return value

    @field_validator("projetos", "ferramentas", "biblioteca", "relatorios", "entrada_mlabs")
    @classmethod
    def caminho_absoluto(cls, value: str) -> str:
        value = value.strip()
        if value and (not Path(value).is_absolute() or "\x00" in value):
            raise ValueError("Informe um caminho absoluto, como C:\\Midias\\Projetos.")
        return value


def detectar() -> Configuracao:
    raiz = Path.home() / "Nextcloud/4Gamers/Midias"
    return Configuracao(projetos=str(raiz / "Projetos"), ferramentas=str(raiz / "Projetos/_ferramentas"),
                        biblioteca=str(raiz / "Biblioteca"), relatorios=str(raiz / "Projetos/_relatorios"))


class ConfigStore:
    def __init__(self, path: Path | None = None):
        self.path = path or arquivo_config()

    def ler(self) -> Configuracao:
        if not self.path.exists():
            return detectar()
        return Configuracao.model_validate(json.loads(self.path.read_text(encoding="utf-8")))

    def salvar(self, config: Configuracao) -> None:
        gravar_json(self.path, config.model_dump())
