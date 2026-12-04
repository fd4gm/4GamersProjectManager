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
    tipo:Literal['imagem','video','musica','sfx','3d']='imagem'
    fonte:Literal['pixabay','unsplash','freesound','sketchfab']='pixabay'
    consulta:str=Field(min_length=1,max_length=100)
    pagina:int=Field(default=1,ge=1,le=100)

class Baixar(BaseModel):
    tipo:Literal['imagem','video','musica','sfx','3d']='imagem'
    fonte:Literal['pixabay','unsplash','freesound','sketchfab']='pixabay'
    id:str=Field(min_length=1,max_length=100)

def registrar(app,config,templates,contexto,local):
    lock=asyncio.Lock();marker=Path(local)/'unsplash_buscas.json'
    @app.get('/biblioteca/adicionar')
    @app.get('/artifice/bancos')
    def tela(request:Request):return templates.TemplateResponse(request=request,name='bancos.html',context=contexto(request,'biblioteca'))
    @app.post('/api/bancos/buscar')
    async def buscar(value:Busca):
        validar(value)
        if value.fonte in ('freesound','sketchfab'):
            dados={'consulta':value.consulta}
            if value.fonte=='freesound':
                dados['pagina']=value.pagina
                if value.tipo=='musica':dados['filtro_extra']='tag:music'
            return await integracoes.chamar(config.ler().ferramentas,value.fonte+'_buscar',dados)
        if value.fonte=='unsplash':
            async with lock:
                agora=datetime.now(timezone.utc);times=[s for s in ler(marker,[]) if datetime.fromisoformat(s)>agora-timedelta(hours=1)]
                if len(times)>=50:raise ValueError('Limite de 50 buscas Unsplash por hora atingido.')
                times.append(agora.isoformat());gravar_json(marker,times)
        dados={'consulta':value.consulta,'pagina':value.pagina}
        if value.fonte=='unsplash':dados['sob_demanda']=True
        result=await integracoes.chamar(config.ler().ferramentas,'buscar_unsplash' if value.fonte=='unsplash' else ('buscar_videos' if value.tipo=='video' else 'buscar_imagens'),dados)
        if value.tipo=='video':
            for item in result.get('itens',[]):item['previa']=item.get('miniatura','')
        return result
    download_lock=asyncio.Lock()
    @app.post('/api/bancos/baixar')
    async def baixar(value:Baixar):
        validar(value)
        async with download_lock:
            root=Path(config.ler().biblioteca)
            pasta=root/({'imagem':'Imagens','video':'Videos','musica':'Musicas','sfx':'Sfx','3d':'Modelos'}[value.tipo])/'Bancos'/value.fonte
            dados={'pasta':str(pasta)}
            if value.fonte=='freesound':acao='freesound_baixar';dados['som_id']=int(value.id)
            elif value.fonte=='sketchfab':acao='sketchfab_baixar';dados['uid']=value.id
            elif value.fonte=='unsplash':acao='baixar_unsplash';dados.update(foto_id=value.id,sob_demanda=True)
            elif value.tipo=='video':acao='baixar_video';dados['video_id']=int(value.id)
            else:acao='baixar_imagem';dados['imagem_id']=int(value.id)
            result=await integracoes.chamar(config.ler().ferramentas,acao,dados)
            if value.fonte in ('freesound','sketchfab'):
                arquivo=Path(result['arquivo']).resolve()
                if not arquivo.is_relative_to(root.resolve()):raise ValueError('Download fora da Biblioteca configurada.')
                manifest=arquivo.parent/'_fontes.json';rows=ler(manifest,[])
                registro={**result,'fonte':value.fonte,'arquivo':arquivo.name,'tags':result.get('tags',[])}
                gravar_json(manifest,[r for r in rows if r.get('arquivo')!=arquivo.name]+[registro])
            from app.biblioteca import indexar
            await indexar(root,somente=result['arquivo'])
            return {'ok':True,'aviso':result.get('aviso',''),'catalogado':True}


CAPACIDADES={'pixabay':['imagem','video'],'unsplash':['imagem'],'freesound':['sfx','musica'],'sketchfab':['3d']}
def validar(value):
    if value.tipo not in CAPACIDADES[value.fonte]:raise ValueError('Formato indisponível neste banco.')
