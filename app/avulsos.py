"""Pedidos editoriais explícitos, com saída versionada e sem postagem de arquivos exportados."""
from pathlib import Path
from typing import Literal
from uuid import uuid4
from pydantic import BaseModel,Field
from fastapi import Request
from app.estado import gravar_json
from app import codex_bridge,artifice

class Pedido(BaseModel):
    pedido:str=Field(min_length=5,max_length=12000)
    tipo:Literal['imagem','carrossel','story','comunidade']='carrossel'
    quantidade:int=Field(default=1,ge=1,le=10)
    destino:Literal['agendar','pasta']='pasta'
    pasta:str=''

class Slide(BaseModel):
    titulo:str=Field(min_length=1,max_length=100)
    texto:str=Field(max_length=400)

class Brief(BaseModel):
    slides:list[Slide]=Field(min_length=1,max_length=10)
    legenda:str
    hashtags:list[str]
    fontes:list[str]

def registrar(app,config,jobs,templates,contexto):
    @app.get('/gerar-avulso')
    def tela(request:Request):return templates.TemplateResponse(request=request,name='avulsos.html',context=contexto(request,request.query_params.get('gerente','artifice')))
    @app.post('/api/avulsos')
    def criar(value:Pedido):
        if value.destino=='pasta' and (not value.pasta or not Path(value.pasta).is_absolute()):raise ValueError('Informe uma pasta de saída absoluta.')
        return jobs.criar('avulso',value.model_dump(),'Artífice · '+value.pedido[:70])
    async def executar(payload,log):
        value=Pedido.model_validate(payload)
        root=Path(value.pasta) if value.destino=='pasta' else Path(config.ler().projetos)/'_central/Artifice'
        root.mkdir(parents=True,exist_ok=True)
        conversa=Path(payload['conversa_pasta']) if payload.get('conversa_pasta') else root/'.pedidos'/uuid4().hex
        conversa.mkdir(parents=True,exist_ok=True)
        gravar_json(conversa/'pedido.json',value.model_dump())
        for i in range(value.quantidade):
            tipo=value.tipo if value.tipo in ('story','comunidade') else 'carrossel'
            brief=await codex_bridge.chamar(conversa,tipo,{'pedido':value.pedido,'tipo':value.tipo,'variacao':i+1,'quantidade':value.quantidade,'regra':'Se não houver fatos ou fontes suficientes, não inventar promoções, preços ou notícias.'},Brief,log,retomar=payload.get('retomar'))
            dados=brief.model_dump();dados['tipo']=value.tipo
            result=artifice.gerar(root,dados)
            from app.despachante import ler
            result['origem']={'gerente':'artifice','pasta':str(root),'session_id':ler(conversa/f'.pm/codex_ultima_{tipo}.json',{}).get('session_id'),'conversa':str(conversa)}
            gravar_json(root/result['id']/'briefing.json',result)
            if value.destino=='agendar':
                result.update(pasta=str(root/result['id']),status='manual_studio' if value.tipo=='comunidade' else 'aguardando_revisao')
                gravar_json(Path(config.ler().projetos)/'_central/Despachante'/f"{result['id']}.json",result)
            log({'evento':'progresso','percentual':round((i+1)*100/value.quantidade),'mensagem':'Peça exportada: '+str(root/result['id'])})
    jobs.handlers['avulso']=executar
