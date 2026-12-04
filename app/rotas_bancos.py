import asyncio
from datetime import datetime,timezone,timedelta
from pathlib import Path
from typing import Literal
from pydantic import BaseModel,Field
from fastapi import Request
from app import integracoes
from app.estado import gravar_json
from app.despachante import ler


class Busca(BaseModel):
    fonte:Literal['pixabay','unsplash']='pixabay'
    consulta:str=Field(min_length=1,max_length=100)
    pagina:int=Field(default=1,ge=1,le=100)

class Baixar(BaseModel):
    fonte:Literal['pixabay','unsplash']='pixabay'
    id:str=Field(min_length=1,max_length=100)

def registrar(app,config,templates,contexto,local):
    lock=asyncio.Lock();marker=Path(local)/'unsplash_buscas.json'
    @app.get('/artifice/bancos')
    def tela(request:Request):return templates.TemplateResponse(request=request,name='bancos.html',context=contexto(request,'artifice'))
    @app.post('/api/bancos/buscar')
    async def buscar(value:Busca):
        if value.fonte=='unsplash':
            async with lock:
                agora=datetime.now(timezone.utc);times=[s for s in ler(marker,[]) if datetime.fromisoformat(s)>agora-timedelta(hours=1)]
                if len(times)>=50:raise ValueError('Limite de 50 buscas Unsplash por hora atingido.')
                times.append(agora.isoformat());gravar_json(marker,times)
        dados={'consulta':value.consulta,'pagina':value.pagina}
        if value.fonte=='unsplash':dados['sob_demanda']=True
        return await integracoes.chamar(config.ler().ferramentas,'buscar_unsplash' if value.fonte=='unsplash' else 'buscar_imagens',dados)
    @app.post('/api/bancos/baixar')
    async def baixar(value:Baixar):
        pasta=Path(config.ler().biblioteca)/'Imagens/Bancos'/value.fonte
        dados={'pasta':str(pasta)}
        if value.fonte=='unsplash':dados.update(foto_id=value.id,sob_demanda=True)
        else:dados['imagem_id']=int(value.id)
        return await integracoes.chamar(config.ler().ferramentas,'baixar_unsplash' if value.fonte=='unsplash' else 'baixar_imagem',dados)
