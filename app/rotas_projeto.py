from pathlib import Path
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import FileResponse
from app import midias, projetos
from pydantic import BaseModel, Field


class Execucao(BaseModel):
    informacoes_adicionais: str = Field(default='', max_length=6000)


def registrar(app, config, jobs, templates, contexto):
    router = APIRouter()
    def projeto(nome):
        return projetos.resolver(projetos.raiz_projetos(config.ler().projetos), nome)
    def exigir_ocioso(nome):
        if jobs.projeto_ocupado(nome):raise HTTPException(409,'Aguarde ou cancele o job deste projeto antes de alterar as mídias ou o formato.')

    async def transcricao_job(payload, log):
        from app.transcricao import transcrever
        if str(projeto(payload['nome']))!=payload.get('caminho'):raise ValueError('Pasta de projetos mudou; crie um novo job.')
        if config.ler().motor_producao=='editio':
            from app.editio import executar
            return await executar(projeto(payload['nome']),config.ler(),'transcrever',log,payload.get('extra'))
        if payload.get('extra',{}).get('informacoes_adicionais') or payload.get('extra',{}).get('retomar'):
            from app.producao import transcrever_assistido
            await transcrever_assistido(projeto(payload['nome']),config.ler(),log,payload['extra'])
        else:
            await transcrever(projeto(payload['nome']), config.ler().ferramentas, log, payload.get('limite'))
    jobs.handlers['transcrever'] = transcricao_job

    async def produzir_job(payload, log):
        from app.producao import identificar, editar
        path = projeto(payload['nome'])
        if str(path) != payload['caminho']:
            raise ValueError('A pasta de projetos mudou desde a criação do job.')
        etapa = payload['etapa']
        if config.ler().motor_producao=='editio' and etapa in ('transcrever','cortes','motion','render','melhores_cortes','thumbs'):
            from app.editio import executar
            return await executar(path,config.ler(),etapa,log,payload.get('extra'))
        if etapa == 'formato':
            await identificar(path, config.ler(), log, payload.get('extra'))
            log({'evento':'aguardando_confirmacao','mensagem':'Confirme o formato na tela do projeto.'})
        elif etapa == 'render':
            from app.render import renderizar
            await renderizar(path, log)
        else:
            await editar(path, config.ler(), etapa, log, payload.get('extra'))
    jobs.handlers['producao'] = produzir_job

    @router.get('/api/projeto/{nome}/rascunhos')
    def rascunhos(nome:str):
        import json
        projeto(nome)
        textos={}
        for job in jobs.listar():
            payload=json.loads(job['payload'])
            if payload.get('nome')!=nome:continue
            etapa=payload.get('etapa') or ('transcrever' if job['tipo']=='transcrever' else '')
            texto=payload.get('extra',{}).get('informacoes_adicionais','')
            if etapa and texto and etapa not in textos:textos[etapa]=texto
        return textos

    def contexto_resposta(job_id):
        import json
        job=jobs.obter(job_id)
        if job['status'] in ('rodando','pendente'):raise HTTPException(409,'Aguarde a sessão parar antes de responder.')
        if job['tipo'] not in ('producao','transcrever','tecelao','pipeline'):raise ValueError('Este job não tem sessão de edição para responder.')
        payload=json.loads(job['payload'])
        path=projeto(payload['nome'])
        if payload.get('caminho') and str(path)!=payload['caminho']:raise ValueError('A pasta do projeto mudou.')
        payload['caminho']=str(path)
        sessao=None;resposta=''
        for line in jobs.logs(job_id):
            try:msg=json.loads(line['mensagem'])
            except (ValueError,TypeError):continue
            if not isinstance(msg,dict):continue
            if msg.get('session_id'):sessao=msg['session_id']
            if msg.get('tipo')=='ResultMessage':resposta=msg.get('conteudo','')
        import re
        if not isinstance(sessao,str) or not re.fullmatch(r'[a-zA-Z0-9-]{1,100}',sessao):raise ValueError('Este job não possui sessão Claude recuperável.')
        return job,payload,sessao,resposta

    @router.get('/api/jobs/{job_id}/resposta')
    def ler_resposta(job_id:str):
        _,_,sessao,resposta=contexto_resposta(job_id)
        return {'session_id':sessao,'resposta':resposta}

    @router.post('/api/jobs/{job_id}/resposta')
    def responder(job_id:str,value:Execucao):
        job,payload,sessao,_=contexto_resposta(job_id)
        exigir_ocioso(payload['nome'])
        if not value.informacoes_adicionais.strip():raise ValueError('Escreva uma resposta.')
        payload['extra']={**payload.get('extra',{}),'retomar':sessao,'resposta_usuario':value.informacoes_adicionais.strip()}
        payload['respondendo_job']=job_id
        if job['tipo'] in ('tecelao','pipeline'):
            payload['etapa']=midias.ler(projeto(payload['nome'])/'.pm/editio_etapa.json',{}).get('etapa')
            if not payload['etapa']:raise ValueError('Etapa da sessão não identificada; confira o log.')
        return jobs.criar('producao' if job['tipo'] in ('tecelao','pipeline') else job['tipo'],payload,'Continuação · '+payload.get('etapa','transcrição')+' · '+payload['nome'])

    @router.get('/api/projeto/{nome}/editio')
    async def detectar_editio(nome:str):
        from app.editio import detectar
        return await detectar(projeto(nome),config.ler())

    @router.post('/api/projeto/{nome}/editio/proxima')
    async def proxima_editio(nome:str):
        from app.editio import detectar,TEMPOS
        p=projeto(nome);exigir_ocioso(nome)
        etapa=(await detectar(p,config.ler())).get('proxima')
        if etapa not in TEMPOS:raise ValueError('Próxima etapa requer o fluxo de textos/revisão/publicação: '+str(etapa))
        return jobs.criar('producao',{'nome':nome,'caminho':str(p),'etapa':etapa},'Editio · '+etapa+' · '+nome)

    @router.get('/api/projeto/{nome}/estado')
    def status(nome: str):
        path = projeto(nome)
        return {'estado': midias.ler(path / '.pm/estado.json', {}),
                'formato': midias.ler(path / '.pm/formato.json', {}),
                'resultados': {etapa: midias.ler(path / f'.pm/{etapa}.json', {}) for etapa in ('cortes','motion','render','melhores_cortes')}}

    @router.post('/api/projeto/{nome}/etapa/{etapa}')
    def executar_etapa(nome: str, etapa: str, value: Execucao = Execucao()):
        from app.transcricao import exigir_renomeado
        from app.producao import contexto_producao
        path = projeto(nome)
        exigir_ocioso(nome)
        exigir_renomeado(path)
        if etapa not in ('formato','cortes','motion','render','melhores_cortes'):
            raise ValueError('Etapa indisponível.')
        if etapa != 'formato':
            contexto_producao(path, config.ler())
        if etapa == 'render' and value.informacoes_adicionais.strip():
            raise ValueError('Render usa parâmetros fixos; informe orientações na etapa Motion.')
        return jobs.criar('producao', {'nome':nome,'caminho':str(path),'etapa':etapa,'extra':{'informacoes_adicionais':value.informacoes_adicionais.strip()}}, etapa + ' · ' + nome)

    @router.put('/api/projeto/{nome}/etapa-manual/{etapa}')
    def etapa_manual(nome: str, etapa: str, value: dict):
        exigir_ocioso(nome)
        from app.etapas_manuais import marcar
        marcar(projeto(nome), etapa, value)
        return status(nome)

    @router.get('/api/projeto/{nome}/referencias')
    def referencias(nome: str):
        root=Path(config.ler().biblioteca)/'Videos/Referencias_ClaudeMotion'
        return {'opcoes':sorted(p.name for p in root.glob('Referencia_*') if p.is_dir()),
                'atual':midias.ler(projeto(nome)/'.pm/motion_referencia.json',{})}

    @router.post('/api/projeto/{nome}/referencia')
    def referencia(nome: str,value: dict):
        exigir_ocioso(nome)
        from app.biblioteca import referencia
        formato=midias.ler(projeto(nome)/'.pm/formato.json',{}).get('formato')
        if not formato: raise ValueError('Confirme o formato primeiro.')
        return referencia(projeto(nome),config.ler(),formato,value.get('nomes',value.get('nome','Aleatoria')))

    @router.post('/api/projeto/{nome}/formato/confirmar')
    def confirmar(nome: str, value: dict):
        exigir_ocioso(nome)
        from app.producao import confirmar_formato
        return confirmar_formato(projeto(nome), config.ler(), value.get('formato'))

    @router.get('/api/projeto/{nome}/resultado')
    def arquivo(nome: str, arquivo: str):
        root = projeto(nome)
        path = (root / arquivo).resolve()
        if not path.is_relative_to(root) or not path.is_file() or path.suffix.lower() not in ('.mp4','.xml','.png','.psd','.srt'):
            raise HTTPException(404, 'Resultado não disponível.')
        return FileResponse(path, filename=path.name)

    @router.post('/api/projeto/{nome}/continuar/{etapa}')
    def continuar(nome: str, etapa: str):
        import os, re, shutil, subprocess
        if etapa not in ('formato','cortes','motion','melhores_cortes','textos'):
            raise ValueError('Etapa inválida.')
        root = projeto(nome)
        ident = midias.ler(root / f'.pm/{etapa}_sessao.json', {}).get('session_id', '')
        if not re.fullmatch('[a-zA-Z0-9-]{1,100}', ident):
            raise ValueError('Sessão Claude ainda não disponível.')
        cli = shutil.which('claude')
        if not cli:
            raise ValueError('Claude não encontrado.')
        subprocess.Popen([cli, '--resume', ident], cwd=root, creationflags=subprocess.CREATE_NEW_CONSOLE if os.name=='nt' else 0)
        return {'ok':True}

    @router.post('/api/projeto/{nome}/transcrever')
    def transcrever(nome: str,value:Execucao=Execucao()):
        from app.transcricao import exigir_renomeado
        exigir_renomeado(projeto(nome))
        exigir_ocioso(nome)
        return jobs.criar('transcrever', {'nome': nome,'caminho':str(projeto(nome)),'extra':{'informacoes_adicionais':value.informacoes_adicionais.strip()}}, 'Transcrição · ' + nome)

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
        exigir_ocioso(nome)
        return await midias.inventariar(projeto(nome))

    @router.post('/api/projeto/{nome}/renomear/previa')
    def previa(nome: str, value: dict):
        exigir_ocioso(nome)
        return midias.planejar(projeto(nome), value.get('itens', []))

    @router.post('/api/projeto/{nome}/sincronizar')
    async def sync(nome: str):
        exigir_ocioso(nome)
        return await midias.sincronizar(projeto(nome), config.ler().ferramentas)

    @router.post('/api/projeto/{nome}/renomear/aplicar')
    def aplicar(nome: str, value: dict):
        exigir_ocioso(nome)
        if value.get('confirmado') is not True:
            raise HTTPException(400, 'Confirme a prévia na tela.')
        return midias.aplicar(projeto(nome), value.get('id', ''))

    @router.post('/api/projeto/{nome}/renomear/desfazer')
    def desfazer(nome: str, value: dict):
        exigir_ocioso(nome)
        return midias.desfazer(projeto(nome), value.get('id', ''))

    @router.get('/api/projeto/{nome}/preview/{ident}')
    async def preview(nome: str, ident: str, audio: bool = False):
        return FileResponse(await midias.preview(projeto(nome), ident, audio))

    app.include_router(router)
