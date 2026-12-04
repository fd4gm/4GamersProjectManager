from datetime import date, datetime
import json
from pathlib import Path
import re
import shutil
import threading
from uuid import uuid4

from app import formatos as formatos_mod
from app.estado import gravar_json

# Lista padrão; a lista em uso vem de app/formatos.py (editável nas Configurações).
FORMATOS = {f["chave"]: f["nome"] for f in formatos_mod.PADRAO}
NOME = re.compile(r"^\d{2}-\d{2}-\d{2}_[A-Za-z0-9_-]+$")
ETAPAS = {"inventario": "Inventário", "renomear": "Renomear mídias", "transcrever": "Transcrição",
          "formato": "Identificar formato", "cortes": "Edição de cortes", "biblioteca": "Trilhas e inserts",
          "motion": "Motion", "render": "Render final", "thumbs": "Thumbnails", "textos": "Textos",
          "melhores_cortes": "Melhores cortes", "agendar": "Agendamento"}
STATUS = {"pendente": "Pendente", "rodando": "Em andamento", "aguardando_confirmacao": "Revisão pendente",
          "feito": "Concluído", "erro": "Precisa de atenção"}
_creation_lock = threading.Lock()


def raiz_projetos(caminho: str) -> Path:
    if not caminho:
        raise ValueError("Configure a pasta de projetos primeiro.")
    root = Path(caminho).resolve()
    if not root.is_dir():
        raise ValueError("Pasta de projetos indisponível. Confira as Configurações.")
    return root


def resolver(root: Path, nome: str) -> Path:
    if not NOME.fullmatch(nome):
        raise ValueError("Nome de projeto inválido.")
    path = (root / nome).resolve()
    if path.parent != root or not path.is_dir():
        raise ValueError("Projeto não encontrado na pasta configurada.")
    return path


def resumir(path: Path, nomes: dict | None = None, siglas: dict | None = None) -> dict:
    if nomes is None:
        pasta = str(path.parent)
        nomes, siglas = formatos_mod.mapa(pasta), formatos_mod.siglas(pasta)
    siglas = siglas or {}
    formato = path.name.split("_", 1)[1].split("-", 1)[0]
    item = {"nome": path.name, "formato": formato, "titulo": nomes.get(formato, formato),
            "sigla": siglas.get(formato) or formato[:2].upper(), "formato_conhecido": formato in nomes,
            "data": path.name[:8], "status": "sem_estado", "status_label": "Não iniciado",
            "etapa": "Organizar mídias", "concluidas": 0, "total_etapas": 0, "erro": "", "etapas": {}}
    estado = path / ".pm/estado.json"
    if not estado.exists():
        return item
    try:
        value = json.loads(estado.read_text(encoding="utf-8"))
        steps = value.get("etapas", {})
        if not isinstance(steps, dict) or any(not isinstance(v, dict) for v in steps.values()):
            raise ValueError("estrutura de etapas inválida")
        item["etapas"] = steps
        item["total_etapas"] = len(steps)
        item["concluidas"] = sum(v.get("status") == "feito" for v in steps.values())
        pending = [(k, v) for k, v in steps.items() if v.get("status") != "feito"]
        priority = {"erro": 0, "rodando": 1, "aguardando_confirmacao": 2, "pendente": 3}
        pending.sort(key=lambda kv: priority.get(kv[1].get("status"), 4))
        if pending:
            name, step = pending[0]
            item.update(etapa=ETAPAS.get(name, name), status=step.get("status", "pendente"))
            item['erro']=step.get('erro','')
        elif steps:
            item.update(etapa="Etapas concluídas", status="feito")
        item["status_label"] = STATUS.get(item["status"], "Não iniciado")
    except (OSError, ValueError, AttributeError) as exc:
        item.update(status="erro", status_label="Estado ilegível", erro=str(exc), etapa="Revisar estado do projeto")
    return item


def listar(caminho: str) -> list[dict]:
    root = raiz_projetos(caminho)
    nomes, siglas = formatos_mod.mapa(str(root)), formatos_mod.siglas(str(root))
    return [resumir(p, nomes, siglas) for p in sorted(root.iterdir(), key=lambda p: p.name, reverse=True)
            if NOME.fullmatch(p.name) and p.is_dir() and p.resolve().parent == root]


def sugerir(caminho: str, data: date, formato: str) -> str:
    root = raiz_projetos(caminho)
    nome = f'{data:%y-%m-%d}_{formato}'
    longo = formato in formatos_mod.LONGOS or any(f['chave'] == formato and f.get('longo') for f in formatos_mod.ler(caminho))
    if (root / nome).exists() and longo:
        numero = 1
        while (root / f'{nome}-Video{numero}').exists():
            numero += 1
        return f'{nome}-Video{numero}'
    return nome


def criar(caminho: str, data: date, formato: str) -> dict:
    root = raiz_projetos(caminho)
    if formato not in formatos_mod.mapa(str(root)):
        raise ValueError("Selecione um formato válido.")
    modelo = root / "1_ProjetoBase"
    if not modelo.is_dir() or modelo.resolve().parent != root:
        raise ValueError("Modelo 1_ProjetoBase não encontrado na pasta de projetos.")
    # Evita copiar arquivos externos através de links/junctions do modelo.
    for item in modelo.rglob("*"):
        if item.is_symlink() or item.is_junction() or not item.resolve().is_relative_to(modelo.resolve()):
            raise ValueError("O modelo contém um link externo. Revise o 1_ProjetoBase antes de copiar.")
    nome = f"{data:%y-%m-%d}_{formato}"
    destino = root / nome
    with _creation_lock:
        nome = sugerir(caminho, data, formato)
        destino = root / nome
        if destino.exists():
            raise FileExistsError("Já existe um projeto com essa data e formato. Nenhum arquivo foi alterado.")
        temporario = root / f".pm-criando-{uuid4().hex}"
        # Uma falha de cópia deixa a pasta temporária para diagnóstico; não toca projetos existentes.
        shutil.copytree(modelo, temporario, ignore=shutil.ignore_patterns(".pm", "*.tmp", ".DS_Store"))
        for folder in ("Midia", "CorteAuto", "Inserts", "ClaudeMotion", "MelhoresCortes", "Exports", "Thumbs"):
            (temporario / folder).mkdir(exist_ok=True)
        gravar_json(temporario / ".pm/estado.json", {"versao": 1, "projeto": nome, "formato": formato,
                    "criado_em": datetime.now().astimezone().isoformat(),
                    "etapas": {"renomear": {"status": "aguardando_confirmacao"}}, "jobs": []})
        temporario.rename(destino)
    return resumir(destino)
