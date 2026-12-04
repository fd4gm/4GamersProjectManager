"""Fila persistente e serial: no máximo um job de produção por vez."""
import asyncio
import json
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
        self.handlers = {}
        self.active = {}
        self.sessoes = set()
        self.loop = None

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
                CREATE TABLE IF NOT EXISTS orientacoes(id INTEGER PRIMARY KEY AUTOINCREMENT,job_id TEXT NOT NULL,texto TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pendente');
                CREATE TABLE IF NOT EXISTS notificacoes(id INTEGER PRIMARY KEY AUTOINCREMENT,job_id TEXT NOT NULL,titulo TEXT NOT NULL,texto TEXT NOT NULL);
            """)
            columns = {r[1] for r in conn.execute('PRAGMA table_info(jobs)')}
            for name, default in [('tipo', 'teste'), ('payload', '{}'), ('iniciado',''), ('finalizado','')]:
                if name not in columns:
                    conn.execute(f"ALTER TABLE jobs ADD COLUMN {name} TEXT NOT NULL DEFAULT '{default}'")
            for row in conn.execute("SELECT id FROM jobs WHERE status='rodando'").fetchall():
                conn.execute("INSERT INTO logs(job_id,hora,mensagem) VALUES(?,?,?)",
                             (row["id"], agora(), "Execução interrompida pelo encerramento do aplicativo. Reenvie para tentar novamente."))
            conn.execute("UPDATE jobs SET status='erro',erro='Aplicativo encerrado durante a execução.' WHERE status='rodando'")
            conn.execute("UPDATE orientacoes SET status='nao_entregue' WHERE status='pendente'")

    def listar(self):
        with closing(self.db()) as conn:
            return [self.tempos(dict(row),conn) for row in conn.execute("SELECT * FROM jobs ORDER BY criado DESC, rowid DESC LIMIT 100")]

    def por_projeto(self,nome):
        with closing(self.db()) as conn:
            return [self.tempos(dict(row),conn) for row in conn.execute("SELECT * FROM jobs WHERE json_extract(payload,'$.nome')=? ORDER BY criado,rowid",(nome,))]

    def renomear_projeto(self,anterior,novo,caminho):
        with closing(self.db()) as conn,conn:
            for row in conn.execute("SELECT id,nome,payload FROM jobs WHERE json_extract(payload,'$.nome')=?",(anterior,)).fetchall():
                payload=json.loads(row['payload']);payload['nome']=novo
                if 'caminho' in payload:payload['caminho']=str(caminho)
                conn.execute('UPDATE jobs SET nome=?,payload=? WHERE id=?',(row['nome'].replace(anterior,novo),json.dumps(payload,ensure_ascii=False),row['id']))

    def por_conversa(self,ident):
        with closing(self.db()) as conn:
            return [self.tempos(dict(r),conn) for r in conn.execute("SELECT * FROM jobs WHERE id=? OR json_extract(payload,'$.conversa_id')=? ORDER BY criado,rowid",(ident,ident))]

    def tempos(self,job,conn):
        inicio=job.get('iniciado')
        job['decorrido_segundos']=0;job['restante_segundos']=None
        if inicio:
            fim=job.get('finalizado') or agora()
            decorrido=max(0,int((datetime.fromisoformat(fim)-datetime.fromisoformat(inicio)).total_seconds()))
            job['decorrido_segundos']=decorrido
            if job['status']=='rodando':
                etapa=json.loads(job['payload']).get('etapa')
                historico=[]
                for row in conn.execute("SELECT iniciado,finalizado,payload FROM jobs WHERE tipo=? AND status='feito' AND iniciado!='' AND finalizado!='' ORDER BY criado DESC LIMIT 20",(job['tipo'],)):
                    if json.loads(row['payload']).get('etapa')==etapa:
                        historico.append((datetime.fromisoformat(row['finalizado'])-datetime.fromisoformat(row['iniciado'])).total_seconds())
                if historico:
                    from statistics import median
                    restante=int(median(historico))-decorrido
                    if restante>0:job['restante_segundos']=restante
        row=conn.execute('SELECT hora FROM logs WHERE job_id=? ORDER BY id DESC LIMIT 1',(job['id'],)).fetchone()
        job['ultima_atividade']=row['hora'] if row else job['criado']
        job['aceita_orientacao']=job['id'] in self.sessoes and job['status']=='rodando'
        job['orientacoes']=[dict(r) for r in conn.execute('SELECT id,texto,status FROM orientacoes WHERE job_id=? ORDER BY id',(job['id'],))]
        return job

    def orientar(self,job_id,texto):
        if not isinstance(texto,str) or not texto.strip() or len(texto)>6000:raise ValueError('Escreva uma orientação de até 6.000 caracteres.')
        with closing(self.db()) as conn,conn:
            conn.execute('BEGIN IMMEDIATE')
            row=conn.execute('SELECT status FROM jobs WHERE id=?',(job_id,)).fetchone()
            if not row or row['status']!='rodando' or job_id not in self.sessoes:raise ValueError('Não há sessão Claude ativa neste job. Use Responder quando ela terminar.')
            conn.execute('INSERT INTO orientacoes(job_id,texto) VALUES(?,?)',(job_id,texto.strip()))
            conn.execute('INSERT INTO logs(job_id,hora,mensagem) VALUES(?,?,?)',(job_id,agora(),'Orientação pendente: '+texto.strip()))

    def receber_orientacoes(self,job_id):
        with closing(self.db()) as conn,conn:
            conn.execute('BEGIN IMMEDIATE')
            rows=conn.execute("SELECT id,texto FROM orientacoes WHERE job_id=? AND status='pendente' ORDER BY id",(job_id,)).fetchall()
            if not rows:return ''
            conn.execute("UPDATE orientacoes SET status='entregue' WHERE job_id=? AND status='pendente'",(job_id,))
            conn.execute('INSERT INTO logs(job_id,hora,mensagem) VALUES(?,?,?)',(job_id,agora(),'Orientação entregue ao contexto da sessão (não confirma que já foi aplicada).'))
        return 'Orientações novas do usuário para a tarefa atual; incorpore sem reiniciar nem criar outra tarefa:\n'+'\n'.join(r['texto'] for r in rows)

    def encerrar_orientacoes(self,job_id):
        self.sessoes.discard(job_id)
        with closing(self.db()) as conn,conn:
            conn.execute("UPDATE orientacoes SET status='nao_entregue' WHERE job_id=? AND status='pendente'",(job_id,))

    def notificacoes(self,desde=None):
        with closing(self.db()) as conn:
            cursor=conn.execute('SELECT COALESCE(MAX(id),0) FROM notificacoes').fetchone()[0]
            itens=[] if desde is None else [dict(r) for r in conn.execute('SELECT * FROM notificacoes WHERE id>? ORDER BY id LIMIT 100',(desde,))]
            return {'cursor':itens[-1]['id'] if itens else cursor,'itens':itens}

    def obter(self, job_id):
        with closing(self.db()) as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise KeyError("Job não encontrado.")
        with closing(self.db()) as conn:
            return self.tempos(dict(row),conn)

    def projeto_ocupado(self,nome):
        with closing(self.db()) as conn:
            return any(json.loads(row['payload']).get('nome')==nome for row in conn.execute("SELECT payload FROM jobs WHERE status IN ('pendente','rodando')"))

    def logs(self, job_id, desde=0):
        with closing(self.db()) as conn:
            return [dict(row) for row in conn.execute("SELECT * FROM logs WHERE job_id=? AND id>? ORDER BY id", (job_id, desde))]

    def registrar_log(self, job_id, mensagem):
        if isinstance(mensagem,dict) and mensagem.get('evento')=='aguardando_confirmacao':
            return self.atualizar(job_id,'aguardando_confirmacao',self.obter(job_id)['progresso'],mensagem['mensagem'])
        if isinstance(mensagem,dict) and mensagem.get('evento')=='etapa':
            with closing(self.db()) as conn,conn:
                conn.execute('INSERT INTO notificacoes(job_id,titulo,texto) VALUES(?,?,?)',(job_id,'Etapa '+mensagem['status'],mensagem['mensagem']))
            mensagem=mensagem['mensagem']
        atual=self.obter(job_id)['progresso']
        progresso=atual
        if isinstance(mensagem,dict) and mensagem.get('evento')=='progresso':
            progresso=max(atual,min(99,max(0,int(mensagem['percentual']))))
            mensagem=mensagem['mensagem']
        return self.atualizar(job_id,'rodando',progresso,str(mensagem))

    def criar(self, tipo='teste', payload=None, nome='Teste de contagem'):
        job_id = uuid4().hex
        with closing(self.db()) as conn, conn:
            conn.execute('BEGIN IMMEDIATE')
            if tipo!='teste':
                for row in conn.execute("SELECT * FROM jobs WHERE status IN ('pendente','rodando')"):
                    antigo=json.loads(row['payload']);novo=payload or {}
                    if (novo.get('nome') and novo.get('nome')==antigo.get('nome')) or (tipo==row['tipo'] and antigo==novo):
                        return dict(row)
            conn.execute("INSERT INTO jobs(id,nome,status,criado,tipo,payload) VALUES(?,?,?,?,?,?)", (job_id, nome, "pendente", agora(), tipo, json.dumps(payload or {})))
            conn.execute("INSERT INTO logs(job_id,hora,mensagem) VALUES(?,?,?)", (job_id, agora(), "Na fila. Acompanhe os resultados e as confirmações na tela do projeto."))
        return self.obter(job_id)

    def cancelar(self, job_id):
        self.obter(job_id)
        if job_id in self.active:
            if self.loop:
                self.loop.call_soon_threadsafe(self.active[job_id].cancel)
        with closing(self.db()) as conn, conn:
            changed = conn.execute("UPDATE jobs SET status='cancelado' WHERE id=? AND status IN ('pendente','rodando')", (job_id,)).rowcount
            if changed:
                conn.execute('UPDATE jobs SET finalizado=? WHERE id=?',(agora(),job_id))
                conn.execute("INSERT INTO logs(job_id,hora,mensagem) VALUES(?,?,?)", (job_id, agora(), "Cancelado pelo usuário."))
        return self.obter(job_id)

    def atualizar(self, job_id, status, progresso, mensagem):
        with closing(self.db()) as conn, conn:
            changed = conn.execute("UPDATE jobs SET status=?,progresso=? WHERE id=? AND status IN ('pendente','rodando')",
                                   (status, progresso, job_id)).rowcount
            if changed:
                if status=='rodando':conn.execute("UPDATE jobs SET iniciado=? WHERE id=? AND iniciado=''",(agora(),job_id))
                elif status in ('feito','erro','aguardando_resposta','aguardando_confirmacao','cancelado'):conn.execute('UPDATE jobs SET finalizado=? WHERE id=?',(agora(),job_id))
                conn.execute("INSERT INTO logs(job_id,hora,mensagem) VALUES(?,?,?)", (job_id, agora(), mensagem))
                if status in ('feito','erro','aguardando_resposta','aguardando_confirmacao'):
                    nome=conn.execute('SELECT nome FROM jobs WHERE id=?',(job_id,)).fetchone()[0]
                    titulo={'feito':'Tarefa concluída','erro':'Tarefa falhou','aguardando_resposta':'Claude precisa de resposta','aguardando_confirmacao':'Confirmação necessária'}[status]
                    conn.execute('INSERT INTO notificacoes(job_id,titulo,texto) VALUES(?,?,?)',(job_id,titulo,nome))
        return bool(changed)

    async def executar(self):
        while True:
            with closing(self.db()) as conn:
                row = conn.execute("SELECT id FROM jobs WHERE status='pendente' ORDER BY rowid LIMIT 1").fetchone()
            if row is None:
                await asyncio.sleep(0.2)
                continue
            job_id = row["id"]
            job = self.obter(job_id)
            if job['tipo'] != 'teste':
                if not self.atualizar(job_id, 'rodando', 0, 'Iniciando ' + job['nome']):
                    continue
                async def run_handler():
                    handler = self.handlers.get(job['tipo'])
                    if handler is None:
                        raise ValueError('Executor indisponível: ' + job['tipo'])
                    from app.orientacoes import execucao_atual
                    token=execucao_atual.set((self,job_id))
                    try:await handler(json.loads(job['payload']), lambda msg: self.registrar_log(job_id, msg))
                    finally:execucao_atual.reset(token)
                task = asyncio.create_task(run_handler())
                self.active[job_id] = task
                try:
                    await task
                    self.atualizar(job_id, 'feito', 100, 'Concluído.')
                except asyncio.CancelledError:
                    if self.obter(job_id)['status'] != 'cancelado':
                        raise
                except Exception as exc:
                    self.atualizar(job_id, getattr(exc,'status','erro'), self.obter(job_id)['progresso'], str(exc))
                    with closing(self.db()) as conn, conn:
                        conn.execute('UPDATE jobs SET erro=? WHERE id=?', (str(exc), job_id))
                finally:
                    self.active.pop(job_id, None)
                continue
            if not self.atualizar(job_id, "rodando", 0, "Iniciando contagem de 1 até 10."):
                continue
            for number in range(1, 11):
                await asyncio.sleep(self.intervalo)
                if not self.atualizar(job_id, "feito" if number == 10 else "rodando", number * 10,
                                     f"{number}/10" + (" · Teste concluído com sucesso." if number == 10 else " · Contando…")):
                    break

    async def iniciar(self):
        self.loop = asyncio.get_running_loop()
        self.preparar()
        self.worker = asyncio.create_task(self.executar())

    async def parar(self):
        if self.worker:
            self.worker.cancel()
            try:
                await self.worker
            except asyncio.CancelledError:
                pass
