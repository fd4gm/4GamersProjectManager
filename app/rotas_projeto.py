from pathlib import Path
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import FileResponse
from app import midias, projetos


def registrar(app, config, jobs, templates, contexto):
    router = APIRouter()
    def projeto(nome):
        return projetos.resolver(projetos.raiz_projetos(config.ler().projetos), nome)

    async def transcricao_job(payload, log):
        from app.transcricao import transcrever
        await transcrever(projeto(payload['nome']), config.ler().ferramentas, log, payload.get('limite'))
    jobs.handlers['transcrever'] = transcricao_job

    @router.post('/api/projeto/{nome}/transcrever')
    def transcrever(nome: str):
        from app.transcricao import exigir_renomeado
        exigir_renomeado(projeto(nome))
        return jobs.criar('transcrever', {'nome': nome}, 'Transcrição · ' + nome)

    @router.get('/api/projeto/{nome}/transcricao')
    def ler_transcricao(nome: str):
        return midias.ler(projeto(nome) / '.pm/transcricao.json', {'takes': []})

    @router.get('/projeto/{nome}')
    def tela(nome: str, request: Request):
        path = projeto(nome)
        return templates.TemplateResponse(request=request, name='projeto.html', context={**contexto(request, 'projeto'), 'nome': path.name})

    @router.get('/api/projeto/{nome}/inventario')
    def inventario(nome: str):
        path = projeto(nome)
        return {**midias.ler(path / '.pm/inventario.json', {'itens': []}), 'plano': midias.ler(path / '.pm/renomear_previa.json', {})}

    @router.post('/api/projeto/{nome}/inventario')
    async def atualizar(nome: str):
        return await midias.inventariar(projeto(nome))

    @router.post('/api/projeto/{nome}/renomear/previa')
    def previa(nome: str, value: dict):
        return midias.planejar(projeto(nome), value.get('itens', []))

    @router.post('/api/projeto/{nome}/sincronizar')
    async def sync(nome: str):
        return await midias.sincronizar(projeto(nome), config.ler().ferramentas)

    @router.post('/api/projeto/{nome}/renomear/aplicar')
    def aplicar(nome: str, value: dict):
        if value.get('confirmado') is not True:
            raise HTTPException(400, 'Confirme a prévia na tela.')
        return midias.aplicar(projeto(nome), value.get('id', ''))

    @router.post('/api/projeto/{nome}/renomear/desfazer')
    def desfazer(nome: str, value: dict):
        return midias.desfazer(projeto(nome), value.get('id', ''))

    @router.get('/api/projeto/{nome}/preview/{ident}')
    async def preview(nome: str, ident: str, audio: bool = False):
        return FileResponse(await midias.preview(projeto(nome), ident, audio))

    app.include_router(router)
