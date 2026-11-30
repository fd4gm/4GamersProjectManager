import sys
from pathlib import Path
from fastapi import APIRouter
from app import midias,projetos,publicacao,imagens,processos
from app.estado import gravar_json

def registrar(app,config,jobs):
    router=APIRouter()
    def projeto(nome):return projetos.resolver(projetos.raiz_projetos(config.ler().projetos),nome)

    async def executar(payload,log):
        p=projeto(payload['nome'])
        if str(p)!=payload['caminho']:raise ValueError('Pasta de projetos mudou.')
        etapa=payload['etapa'];cfg=config.ler()
        midias.estado(p,etapa,'rodando')
        try:
            if etapa=='textos':await publicacao.gerar(p,cfg,log)
            elif etapa=='thumbs':
                conf=p/'.pm/thumbs_config.json';gravar_json(conf,cfg.model_dump())
                cmd=[sys.executable,'-m','app.thumbs',p,conf]
                if payload.get('raster'):cmd.append('--raster')
                r=await processos.executar(cmd);log(r)
                if r['codigo']:raise ValueError(r['stderr'])
            elif etapa=='imagem':await imagens.aguardar(p,cfg,payload['pasta'],log)
        except BaseException as exc:
            midias.estado(p,etapa,'erro',erro=str(exc) or 'Cancelado');raise
    jobs.handlers['publicacao']=executar

    @router.get('/api/projeto/{nome}/publicacao')
    def ler(nome:str):
        p=projeto(nome)
        return {'textos':midias.ler(p/'.pm/textos.json',{}),'thumbs':midias.ler(p/'.pm/thumbs.json',{}),
                'prompt':imagens.PROMPT,'url':imagens.CHATGPT,'downloads':str(Path.home()/'Downloads')}

    @router.post('/api/projeto/{nome}/publicacao/{etapa}')
    def rodar(nome:str,etapa:str,value:dict):
        if etapa not in ('textos','thumbs','imagem'):raise ValueError('Etapa inválida.')
        p=projeto(nome)
        if etapa=='thumbs' and not midias.ler(p/'.pm/textos.json',{}).get('aprovado'):raise ValueError('Aprove os textos primeiro.')
        return jobs.criar('publicacao',{'nome':nome,'caminho':str(p),'etapa':etapa,'raster':value.get('raster',False),'pasta':value.get('pasta','')},etapa+' · '+nome)

    @router.put('/api/projeto/{nome}/textos')
    def textos(nome:str,value:dict):return publicacao.salvar(projeto(nome),config.ler(),value,value.get('aprovado') is True)

    @router.post('/api/projeto/{nome}/thumbs/aprovar')
    def thumbs(nome:str,value:dict):
        p=projeto(nome);data=midias.ler(p/'.pm/thumbs.json',{})
        if len(data.get('arquivos',[]))!=4:raise ValueError('Gere as três thumbs primeiro.')
        principal=value.get('principal',0)
        if principal not in (0,1,2):raise ValueError('Escolha uma das três thumbs.')
        data.update(aprovado=True,principal=principal);gravar_json(p/'.pm/thumbs.json',data);midias.estado(p,'thumbs','feito');return data

    @router.put('/api/projeto/{nome}/thumbs/opcoes')
    def opcoes(nome:str,value:dict):
        gravar_json(projeto(nome)/'.pm/thumbs_opcoes.json',value);return {'ok':True}

    @router.post('/api/projeto/{nome}/imagem/importar')
    def importar(nome:str,value:dict):return imagens.importar(projeto(nome),value['png'],config.ler(),value.get('convidado',''))

    @router.post('/api/projeto/{nome}/imagem/frame')
    async def frame(nome:str,value:dict):return await imagens.frame(projeto(nome),float(value.get('segundos',0)))

    app.include_router(router)
