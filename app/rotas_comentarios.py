from datetime import datetime,timezone,timedelta
from pathlib import Path
import json
from pydantic import BaseModel,Field,ConfigDict
from fastapi import Request
from app.comentarios import Caixa
from app.config import dados_locais
from app.estado import gravar_json
from app import integracoes

class ConfigComentarios(BaseModel):
    model_config=ConfigDict(extra='forbid')
    ativo:bool=False
    automatico:bool=False
    intervalo_horas:int=Field(default=2,ge=1,le=168)
    dias:int=Field(default=14,ge=1,le=90)
    teto:int=Field(default=10,ge=1,le=50)
    mlabs:bool=False
    tiktok:bool=False

def registrar(app,config,jobs,templates,contexto,local):
    caixa=Caixa(Path(local)/'comentarios.db');cp=Path(local)/'comentarios_config.json';marca=Path(local)/'comentarios_atualizacao.json'
    def cfg():return ConfigComentarios.model_validate_json(cp.read_text()) if cp.exists() else ConfigComentarios()
    async def atualizar(payload,log):
        options=cfg();root=Path(config.ler().projetos)/'_central/Vigilante'
        result=await integracoes.chamar(config.ler().ferramentas,'youtube_listar',{'dias':options.dias})
        caixa.importar(result['itens']);log(f"YouTube: {len(result['itens'])} comentários importados.")
        if options.mlabs:
            from app.social_chat import coletar
            sociais=await coletar(root,options.dias,log);caixa.importar(sociais)
            log(f'mLabs: {len(sociais)} comentários e directs importados.')
        if options.tiktok:
            from app.tiktok_comentarios import coletar as coletar_tiktok
            sociais=await coletar_tiktok(root,options.dias,log);caixa.importar(sociais)
            log(f'TikTok: {len(sociais)} comentários importados.')
        gravar_json(marca,{'data':datetime.now(timezone.utc).isoformat(),'quantidade':len(result['itens'])})
        if options.automatico:
            limite=options.teto;inicio=datetime.now(timezone.utc)-timedelta(days=options.dias)
            for item in caixa.listar():
                if not limite:break
                if datetime.fromisoformat(item['dados']['data'].replace('Z','+00:00'))<inicio:continue
                if item['estado']=='novo':item=await caixa.sugerir(root,item['rede'],item['id'],log)
                if item['estado']=='sugerido':
                    await caixa.enviar(config.ler().ferramentas,item['rede'],item['id'],item['resposta'],True);limite-=1
                    log('Resposta enviada com recibo: '+item['id'])
    async def sugestao(payload,log):await caixa.sugerir(Path(config.ler().projetos)/'_central/Vigilante',payload['rede'],payload['id'],log)
    jobs.handlers['comentarios_coleta']=atualizar;jobs.handlers['comentarios_sugestao']=sugestao
    @app.get('/vigilante/comentarios')
    def tela(request: Request):return templates.TemplateResponse(request=request,name='comentarios.html',context=contexto(request,'vigilante'))
    @app.get('/api/comentarios')
    def listar():return {'itens':caixa.listar(),'config':cfg().model_dump()}
    @app.put('/api/comentarios/config')
    def configurar(value:ConfigComentarios):gravar_json(cp,value.model_dump());return value.model_dump()
    @app.post('/api/comentarios/atualizar')
    def coletar():return jobs.criar('comentarios_coleta',{},'Vigilante · Comentários YouTube')
    @app.post('/api/comentarios/{rede}/{ident}/sugerir')
    def sugerir(rede:str,ident:str):
        caixa.obter(rede,ident);return jobs.criar('comentarios_sugestao',{'rede':rede,'id':ident},'Sugestão de resposta')
    @app.post('/api/comentarios/{rede}/{ident}/enviar')
    async def enviar(rede:str,ident:str,value:dict):return await caixa.enviar(config.ler().ferramentas,rede,ident,value.get('texto'))
    async def verificar():
        options=cfg()
        if not options.ativo:return
        last=json.loads(marca.read_text()) if marca.exists() else {}
        if last.get('data') and datetime.now(timezone.utc)-datetime.fromisoformat(last['data'])<timedelta(hours=options.intervalo_horas):return
        # Reservar janela antes de enfileirar; falha fica visível, sem tempestade de retries.
        jobs.criar('comentarios_coleta',{},'Vigilante · Atualização periódica de comentários')
        gravar_json(marca,{'data':datetime.now(timezone.utc).isoformat(),'estado':'enfileirado'})
    return verificar
