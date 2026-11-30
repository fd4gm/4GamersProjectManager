"""Fila local persistente. Nesta fase, executa somente o teste de contagem."""
import asyncio
from contextlib import closing
from datetime import datetime
from pathlib import Path
import sqlite3
from uuid import uuid4


def agora() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class Jobs:
    def __init__(self, path: Path, intervalo: float = 1):
        self.path = path
        self.intervalo = intervalo
        self.worker: asyncio.Task | None = None

    def db(self):
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def preparar(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.db()) as conn, conn:
            conn.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY, nome TEXT NOT NULL, status TEXT NOT NULL,
                    progresso INTEGER NOT NULL DEFAULT 0, criado TEXT NOT NULL, erro TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT NOT NULL,
                    hora TEXT NOT NULL, mensagem TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS logs_job ON logs(job_id, id);
            """)
            for row in conn.execute("SELECT id FROM jobs WHERE status='rodando'").fetchall():
                conn.execute("INSERT INTO logs(job_id,hora,mensagem) VALUES(?,?,?)",
                             (row["id"], agora(), "Execução interrompida pelo encerramento do aplicativo. Reenvie para tentar novamente."))
            conn.execute("UPDATE jobs SET status='erro',erro='Aplicativo encerrado durante a execução.' WHERE status='rodando'")

    def listar(self):
        with closing(self.db()) as conn:
            return [dict(row) for row in conn.execute("SELECT * FROM jobs ORDER BY criado DESC, rowid DESC LIMIT 100")]

    def obter(self, job_id):
        with closing(self.db()) as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise KeyError("Job não encontrado.")
        return dict(row)

    def logs(self, job_id, desde=0):
        with closing(self.db()) as conn:
            return [dict(row) for row in conn.execute("SELECT * FROM logs WHERE job_id=? AND id>? ORDER BY id", (job_id, desde))]

    def criar(self):
        job_id = uuid4().hex
        with closing(self.db()) as conn, conn:
            conn.execute("INSERT INTO jobs(id,nome,status,criado) VALUES(?,?,?,?)", (job_id, "Teste de contagem", "pendente", agora()))
            conn.execute("INSERT INTO logs(job_id,hora,mensagem) VALUES(?,?,?)", (job_id, agora(), "Na fila. Este teste não altera suas mídias."))
        return self.obter(job_id)

    def cancelar(self, job_id):
        self.obter(job_id)
        with closing(self.db()) as conn, conn:
            changed = conn.execute("UPDATE jobs SET status='cancelado' WHERE id=? AND status IN ('pendente','rodando')", (job_id,)).rowcount
            if changed:
                conn.execute("INSERT INTO logs(job_id,hora,mensagem) VALUES(?,?,?)", (job_id, agora(), "Cancelado pelo usuário."))
        return self.obter(job_id)

    def atualizar(self, job_id, status, progresso, mensagem):
        with closing(self.db()) as conn, conn:
            changed = conn.execute("UPDATE jobs SET status=?,progresso=? WHERE id=? AND status IN ('pendente','rodando')",
                                   (status, progresso, job_id)).rowcount
            if changed:
                conn.execute("INSERT INTO logs(job_id,hora,mensagem) VALUES(?,?,?)", (job_id, agora(), mensagem))
        return bool(changed)

    async def executar(self):
        while True:
            with closing(self.db()) as conn:
                row = conn.execute("SELECT id FROM jobs WHERE status='pendente' ORDER BY rowid LIMIT 1").fetchone()
            if row is None:
                await asyncio.sleep(0.2)
                continue
            job_id = row["id"]
            if not self.atualizar(job_id, "rodando", 0, "Iniciando contagem de 1 até 10."):
                continue
            for number in range(1, 11):
                await asyncio.sleep(self.intervalo)
                if not self.atualizar(job_id, "feito" if number == 10 else "rodando", number * 10,
                                     f"{number}/10" + (" · Teste concluído com sucesso." if number == 10 else " · Contando…")):
                    break

    async def iniciar(self):
        self.preparar()
        self.worker = asyncio.create_task(self.executar())

    async def parar(self):
        if self.worker:
            self.worker.cancel()
            try:
                await self.worker
            except asyncio.CancelledError:
                pass
