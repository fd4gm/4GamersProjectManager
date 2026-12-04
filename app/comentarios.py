"""Caixa de comentários e recibos persistentes, com reserva antes do envio público."""
from contextlib import closing
from datetime import datetime,timezone
import json
from pathlib import Path
import re
import sqlite3
from pydantic import BaseModel,ConfigDict,Field
from app import codex_bridge,integracoes

class Sugestao(BaseModel):
    model_config=ConfigDict(extra='forbid')
    resposta:str=Field(max_length=2000)
    precisa_humano:bool
    motivo:str

class Caixa:
    def __init__(self,path):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self.db()) as c,c:
            c.execute('CREATE TABLE IF NOT EXISTS comentarios(rede TEXT,id TEXT,dados TEXT,estado TEXT,resposta TEXT DEFAULT "",motivo TEXT DEFAULT "",recibo TEXT DEFAULT "",PRIMARY KEY(rede,id))')
    def db(self):
        c=sqlite3.connect(self.path,timeout=15);c.row_factory=sqlite3.Row;return c
    def importar(self,itens):
        with closing(self.db()) as c,c:
            for i in itens:
                estado='respondido' if i.get('respondido_pelo_canal') else 'novo'
                c.execute('INSERT INTO comentarios(rede,id,dados,estado) VALUES(?,?,?,?) ON CONFLICT(rede,id) DO UPDATE SET dados=excluded.dados,estado=CASE WHEN excluded.estado="respondido" THEN "respondido" ELSE comentarios.estado END',(i['rede'],i['comentario_id'],json.dumps(i,ensure_ascii=False),estado))
    def listar(self):
        with closing(self.db()) as c:return [{**dict(r),'dados':json.loads(r['dados'])} for r in c.execute('SELECT * FROM comentarios ORDER BY rowid DESC')]
    def obter(self,rede,ident):
        with closing(self.db()) as c:r=c.execute('SELECT * FROM comentarios WHERE rede=? AND id=?',(rede,ident)).fetchone()
        if not r:raise ValueError('Comentário não encontrado.')
        return {**dict(r),'dados':json.loads(r['dados'])}
    async def sugerir(self,root,rede,ident,log):
        item=self.obter(rede,ident)
        if item['estado'] in ('respondido','enviando','envio_incerto'):return item
        value=await codex_bridge.chamar(root,'comentario',item['dados'],Sugestao,log)
        humano=value.precisa_humano or item['dados'].get('precisa_verificar',False) or bool(re.search(r'pre[çc]o|estoque|garantia|reclama|processo|procon|golpe|fraude',item['dados']['texto'],re.I))
        with closing(self.db()) as c,c:
            c.execute('UPDATE comentarios SET resposta=?,motivo=?,estado=? WHERE rede=? AND id=? AND estado NOT IN ("respondido","enviando","envio_incerto")',(value.resposta,value.motivo,'humano' if humano else 'sugerido',rede,ident))
        return self.obter(rede,ident)
    async def enviar(self,ferramentas,rede,ident,texto,automatico=False):
        if rede not in ('youtube','instagram','facebook','tiktok'):raise ValueError('Adaptador desta rede ainda não está disponível.')
        if not isinstance(texto,str) or not 1<=len(texto.strip())<=2000:raise ValueError('Resposta deve ter de 1 a 2000 caracteres.')
        with closing(self.db()) as c,c:
            c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT estado,resposta FROM comentarios WHERE rede=? AND id=?',(rede,ident)).fetchone()
            if not r or r['estado'] in ('respondido','enviando','envio_incerto'):raise ValueError('Envio bloqueado: já respondido ou precisa reconciliar a tentativa anterior.')
            if automatico and (r['estado']!='sugerido' or texto!=r['resposta']):raise ValueError('Sem sugestão liberada para resposta automática.')
            c.execute('UPDATE comentarios SET estado="enviando",resposta=? WHERE rede=? AND id=?',(texto.strip(),rede,ident))
        try:
            if rede=='youtube':recibo=await integracoes.chamar(ferramentas,'youtube_responder',{'comentario_id':ident,'texto':texto.strip()})
            elif rede=='tiktok':
                from app.tiktok_comentarios import responder
                recibo=await responder(self.path.parent,self.obter(rede,ident)['dados'],texto.strip())
            else:
                from app.social_chat import responder
                recibo=await responder(self.path.parent,self.obter(rede,ident)['dados'],texto.strip())
            if not recibo.get('resposta_id') and not recibo.get('ja_respondido'):raise ValueError('Resposta sem recibo.')
        except BaseException:
            with closing(self.db()) as c,c:c.execute('UPDATE comentarios SET estado="envio_incerto" WHERE rede=? AND id=?',(rede,ident))
            raise
        with closing(self.db()) as c,c:c.execute('UPDATE comentarios SET estado="respondido",recibo=? WHERE rede=? AND id=?',(json.dumps({'resultado':recibo,'enviado_em':datetime.now(timezone.utc).isoformat()},ensure_ascii=False),rede,ident))
        return self.obter(rede,ident)
