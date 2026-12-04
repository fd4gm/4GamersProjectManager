import asyncio
from contextlib import asynccontextmanager
from datetime import date
import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.config import ConfigStore, Configuracao, dados_locais, detectar
from app.jobs import Jobs
from app import formatos, projetos
from app.sistema import diagnosticar
from app.relatorios import Relatorios

ROOT = Path(__file__).resolve().parents[1]


class NovoProjeto(BaseModel):
    data: date
    formato: str


def create_app(config_path: Path | None = None, data_dir: Path | None = None, intervalo: float = 1) -> FastAPI:
    config = ConfigStore(config_path)
    jobs = Jobs((data_dir or dados_locais()) / "jobs.db", intervalo)
    relatorios = Relatorios(config, data_dir or dados_locais())
    jobs.handlers['relatorio'] = relatorios.gerar
    jobs.handlers['resumo'] = relatorios.resumo
    async def indexar_biblioteca(payload,log):
        from app.biblioteca import indexar
        root=Path(config.ler().biblioteca)
        await indexar(root,log)
        from app.catalogo_ia import pesquisar
        await pesquisar(root,log)
    jobs.handlers['biblioteca']=indexar_biblioteca
    from app.monitor import Monitor
    monitor=Monitor(config,jobs,data_dir or dados_locais())

    @asynccontextmanager
    async def lifespan(app):
        await jobs.iniciar()
        await monitor.iniciar()
        central_task=asyncio.create_task(rotina_central())
        try:
            yield
        finally:
            central_task.cancel()
            try: await central_task
            except asyncio.CancelledError: pass
            await monitor.parar()
            await jobs.parar()

    app = FastAPI(title="4Gamers Project Manager", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.jobs = jobs
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.middleware("http")
    async def local_only(request, call_next):
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            expected = str(request.base_url).rstrip("/")
            if request.headers.get("X-PM-Request") != "1" or (origin and origin != expected):
                return JSONResponse({"detail": "Requisição externa recusada."}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        # Immutable assets survive navigation; HTML/API state always remains fresh.
        response.headers["Cache-Control"] = "public, max-age=3600" if request.url.path.startswith('/assets/') else "no-cache" if request.url.path.startswith('/static/') else "no-store"
        return response

    for error in (ValueError, OSError, KeyError):
        async def error_handler(request, exc):
            code = 409 if isinstance(exc, FileExistsError) else 404 if isinstance(exc, KeyError) else 400
            detail = exc.args[0] if isinstance(exc, KeyError) and exc.args else str(exc)
            return JSONResponse({"detail": detail}, status_code=code)
        app.add_exception_handler(error, error_handler)

    templates = Jinja2Templates(directory=ROOT / "app/templates")
    app.mount("/static", StaticFiles(directory=ROOT / "app/static"), name="static")
    app.mount("/assets", StaticFiles(directory=ROOT / "assets"), name="assets")

    def pasta_projetos() -> str:
        try:
            return config.ler().projetos
        except (OSError, ValueError):
            return ""

    def contexto(request, page):
        return {"request": request, "page": page, "formatos": formatos.mapa(pasta_projetos()), "hoje": date.today().isoformat()}

    from app.gerentes import registrar as registrar_gerentes
    rotina_central=registrar_gerentes(app,config,jobs,templates,contexto)
    from app.rotas_comentarios import registrar as registrar_comentarios
    app.state.verificar_comentarios=registrar_comentarios(app,config,jobs,templates,contexto,data_dir or dados_locais())
    from app.rotas_bancos import registrar as registrar_bancos
    registrar_bancos(app,config,templates,contexto,data_dir or dados_locais())
    from app.avulsos import registrar as registrar_avulsos
    registrar_avulsos(app,config,jobs,templates,contexto)

    @app.get("/api/health")
    def health():
        return {"app": "4GamersPM", "versao": "1.0.0-preview.4", "fase": 9, "workspace": str(ROOT)}

    @app.get("/projetos")
    def painel(request: Request):
        return templates.TemplateResponse(request=request, name="painel.html", context=contexto(request, "painel"))

    @app.get('/')
    def central(request: Request):
        recentes=jobs.listar()
        c=contexto(request,'central')
        c.update(ativos=sum(j['status'] in ('rodando','pendente') for j in recentes),erros=sum(j['status']=='erro' for j in recentes),gerentes=[
            ('vigilante','O Vigilante','vigilante','Fontes, tendências e referências.','/vigilante','RSS e catálogo disponíveis'),
            ('tecelao','O Tecelão','video-editor','Mídias, cortes, motion e finalização.','/projetos','Edição disponível'),
            ('artifice','O Artífice','design','Posts, carrosséis e peças estáticas.','/artifice','PNG e PSD disponíveis'),
            ('despachante','O Despachante','calendar','Calendário e distribuição de conteúdo.','/despachante','Entregas e agenda')])
        return templates.TemplateResponse(request=request,name='central.html',context=c)

    @app.get('/despachante')
    def despachante_page(request:Request):
        return templates.TemplateResponse(request=request,name='despachante.html',context=contexto(request,'despachante'))
    @app.get('/vigilante')
    @app.get('/artifice')
    def gerente_page(request: Request):
        vigilante=request.url.path=='/vigilante'
        c=contexto(request,'vigilante' if vigilante else 'artifice')
        c.update(gerente='O Vigilante' if vigilante else 'O Artífice',titulo='Inteligência editorial' if vigilante else 'Criação visual',descricao='Pesquisa e catálogo de informações para produção.' if vigilante else 'Produção de imagens e carrosséis a partir de pautas.',pendencia='Configurar fontes e implementar coleta diária, classificação e expiração do catálogo.' if vigilante else 'Implementar composição de peças, exportação PSD e entrega ao Despachante.')
        return templates.TemplateResponse(request=request,name='gerente.html',context=c)

    @app.get('/projeto/{nome}/conversa')
    def conversa_page(nome: str,request: Request):
        c=contexto(request,'projeto');c['nome']=nome
        return templates.TemplateResponse(request=request,name='conversa.html',context=c)

    @app.get('/api/jobs/{job_id}/mensagens')
    def mensagens_job(job_id:str):
        job=jobs.obter(job_id);p=json.loads(job['payload']);mensagens=[]
        extra=p.get('extra',{})
        texto=extra.get('resposta_usuario') or extra.get('informacoes_adicionais') or p.get('informacoes_adicionais') or p.get('pedido')
        if texto:mensagens.append({'autor':'Você','texto':texto})
        for line in jobs.logs(job_id):
            try:m=json.loads(line['mensagem'])
            except (ValueError,TypeError):continue
            if isinstance(m,dict) and m.get('tipo')=='AssistantMessage' and isinstance(m.get('conteudo'),list):
                for bloco in m['conteudo']:
                    if bloco.get('text'):mensagens.append({'autor':m.get('agente','Claude'),'texto':bloco['text']})
        for o in job['orientacoes']:mensagens.append({'autor':'Você · '+o['status'],'texto':o['texto']})
        return mensagens

    @app.get('/api/projeto/{nome}/conversa')
    def conversa_historico(nome:str):
        projetos.resolver(Path(config.ler().projetos).resolve(),nome)
        execucoes=jobs.por_projeto(nome);mensagens=[]
        for job in execucoes:
            for m in mensagens_job(job['id']):mensagens.append({**m,'job_id':job['id'],'execucao':job['nome'],'hora':job['criado']})
        return {'jobs':execucoes,'mensagens':mensagens}

    @app.get('/conversa/execucao/{ident}')
    def conversa_execucao(ident:str,request:Request):
        jobs.obter(ident)
        return templates.TemplateResponse(request=request,name='conversa_avulso.html',context={**contexto(request,'artifice'),'ident':ident})

    @app.get('/api/conversa/execucao/{ident}')
    def historico_avulso(ident:str):
        job=jobs.obter(ident);payload=json.loads(job['payload']);root=payload.get('conversa_id') or ident
        js=jobs.por_conversa(root)
        return {'jobs':js,'mensagens':[dict(m,execucao=j['nome']) for j in js for m in mensagens_job(j['id'])]}

    @app.post('/api/jobs/{ident}/resposta-avulso')
    def responder_avulso(ident:str,value:dict):
        job=jobs.obter(ident)
        if job['tipo']!='avulso' or job['status'] in ('rodando','pendente'):raise ValueError('Aguarde terminar a geração avulsa.')
        texto=value.get('texto','')
        if not isinstance(texto,str):raise ValueError('Resposta deve ser texto.')
        texto=texto.strip()
        if not 1<=len(texto)<=12000:raise ValueError('Resposta deve ter de 1 a 12000 caracteres.')
        sessao=None
        for line in jobs.logs(ident):
            try:m=json.loads(line['mensagem'])
            except (TypeError,ValueError):continue
            if isinstance(m,dict) and m.get('agente')=='Codex' and m.get('session_id') and m.get('projeto'):sessao=m
        if not sessao:raise ValueError('A execução não registrou uma sessão Codex retomável.')
        payload=json.loads(job['payload']);payload.update(pedido=texto,quantidade=1,retomar=sessao['session_id'],conversa_pasta=sessao['projeto'],conversa_id=payload.get('conversa_id') or ident)
        return jobs.criar('avulso',payload,'Artífice · Continuação da peça')

    @app.get("/configuracoes")
    def configuracoes(request: Request):
        return templates.TemplateResponse(request=request, name="configuracoes.html", context=contexto(request, "config"))

    @app.get("/jobs")
    def jobs_page(request: Request):
        return templates.TemplateResponse(request=request, name="jobs.html", context=contexto(request, "jobs"))

    @app.get('/relatorios')
    def reports_page(request: Request):
        return templates.TemplateResponse(request=request, name='relatorios.html', context=contexto(request, 'relatorios'))

    @app.get('/biblioteca')
    def library_page(request: Request):
        return templates.TemplateResponse(request=request,name='biblioteca.html',context=contexto(request,'biblioteca'))

    @app.get('/api/biblioteca')
    def library():
        from app.biblioteca import ler
        return ler(config.ler().biblioteca)

    @app.get('/api/biblioteca/catalogo')
    def library_catalog():
        root=Path(config.ler().biblioteca)
        if not (root/'_indice.json').is_file(): raise ValueError('Atualize o índice primeiro.')
        return FileResponse(root/'_indice.json',filename='catalogo-biblioteca.json',media_type='application/json')

    @app.get('/api/biblioteca/midia')
    def library_media(arquivo: str):
        from app.biblioteca import arquivo_midia
        return FileResponse(arquivo_midia(config.ler().biblioteca,arquivo))

    @app.get('/api/midias/avisos')
    def notificacoes():
        from app import midias
        root=Path(config.ler().projetos)
        return {'itens':[i for i in monitor.avisos()['itens'] if midias.ler(root/i['projeto']/'.pm/estado.json',{}).get('etapas',{}).get('renomear',{}).get('status')=='aguardando_confirmacao']}

    @app.post('/api/biblioteca/indexar')
    def library_index():
        return jobs.criar('biblioteca',{},'Indexar Biblioteca')

    @app.put('/api/biblioteca/copyright')
    def library_copyright(value: dict):
        from app.biblioteca import copyright
        return copyright(config.ler().biblioteca,value['arquivo'],value['copyright'])

    @app.post('/api/relatorios')
    def new_report(value: dict):
        result = relatorios.criar(value.get('mes', ''))
        return {**result, 'job': jobs.criar('relatorio', {'id': result['id']}, 'Relatório ' + result['mes'])}

    @app.get('/api/relatorios/{ident}')
    def get_report(ident: str):
        return relatorios.ler(ident)

    @app.post('/api/relatorios/{ident}/resumo')
    def report_summary(ident: str):
        relatorios.ler(ident)
        return jobs.criar('resumo', {'id': ident}, 'Resumo mensal')

    @app.get('/api/relatorios/{ident}/{rede}/arquivo')
    def report_file(ident: str, rede: str):
        value = relatorios.ler(ident)['redes'][rede]
        path = Path(value.get('arquivo', '')).resolve()
        if not path.is_relative_to(Path(config.ler().relatorios).resolve()) or not path.is_file():
            raise HTTPException(404, 'Planilha indisponível.')
        return FileResponse(path, filename=path.name)

    @app.get("/api/config")
    def get_config():
        try:
            return {"config": config.ler().model_dump(), "aviso": ""}
        except (OSError, ValueError) as exc:
            return {"config": detectar().model_dump(), "aviso": f"Não foi possível ler a configuração salva: {exc}. Revise e salve novamente."}

    @app.put("/api/config")
    def set_config(value: Configuracao):
        config.salvar(value)
        return {"ok": True}

    @app.get("/api/config/detectar")
    def detect_config():
        return detectar()

    @app.post("/api/sistema")
    async def system_check(value: Configuracao):
        return await diagnosticar(value)

    @app.get("/api/formatos")
    def get_formatos():
        pasta = pasta_projetos()
        try:
            itens, aviso = formatos.ler(pasta), ""
        except (OSError, ValueError) as exc:
            itens, aviso = [dict(f) for f in formatos.PADRAO], f"Não foi possível ler {formatos.ARQUIVO}: {exc}. Mostrando a lista padrão."
        try:
            uso = {}
            for p in projetos.listar(pasta):
                uso[p["formato"]] = uso.get(p["formato"], 0) + 1
        except (OSError, ValueError):
            uso = {}
        return {"formatos": [{**f, "projetos": uso.get(f["chave"], 0)} for f in itens], "aviso": aviso,
                "editavel": formatos._arquivo(pasta) is not None}

    @app.get("/api/formatos/sugestao")
    def sugestao_formato(nome: str = ""):
        return {"chave": formatos.chave_sugerida(nome), "sigla": formatos.sigla_sugerida(nome) if nome.strip() else ""}

    @app.post("/api/formatos", status_code=201)
    def add_formato(value: formatos.Formato):
        formatos.adicionar(pasta_projetos(), value)
        return get_formatos()

    @app.delete("/api/formatos/{chave}")
    def delete_formato(chave: str):
        formatos.excluir(pasta_projetos(), chave)
        return get_formatos()

    @app.put('/api/formatos')
    def update_formato(value: formatos.Formato):
        formatos.editar(pasta_projetos(), value)
        return get_formatos()

    @app.get("/api/projetos")
    def projects():
        return projetos.listar(config.ler().projetos)

    @app.get("/partials/projetos")
    def project_cards(request: Request, busca: str = "", formato: str = "", status: str = ""):
        aviso = ""
        try:
            all_items = projetos.listar(config.ler().projetos)
        except (ValueError, OSError) as exc:
            aviso, all_items = str(exc), []
        items = [p for p in all_items if busca.casefold() in (p["nome"] + p["titulo"]).casefold()
                 and (not formato or p["formato"] == formato) and (not status or p["status"] == status)]
        return templates.TemplateResponse(request=request, name="projetos.html", context={
            "items": items, "aviso": aviso, "total": len(all_items), "filtrados": bool(busca or formato or status),
            "revisao": sum(p["status"] == "aguardando_confirmacao" for p in all_items),
            "andamento": sum(p["status"] == "rodando" for p in all_items)})

    @app.post("/api/projetos", status_code=201)
    def create_project(value: NovoProjeto):
        return projetos.criar(config.ler().projetos, value.data, value.formato)

    @app.get('/api/nome-projeto')
    def project_name(data: date, formato: str):
        if formato not in formatos.mapa(pasta_projetos()):
            raise ValueError('Formato inválido.')
        return {'nome': projetos.sugerir(pasta_projetos(), data, formato)}

    @app.get("/api/projetos/{nome}")
    def project(nome: str):
        root = projetos.raiz_projetos(config.ler().projetos)
        path = projetos.resolver(root, nome)
        return {**projetos.resumir(path), "caminho": str(path)}

    @app.post("/api/projetos/{nome}/abrir")
    def open_project(nome: str):
        path = projetos.resolver(projetos.raiz_projetos(config.ler().projetos), nome)
        if os.name != "nt":
            raise HTTPException(400, "Abrir pasta está disponível no Windows.")
        os.startfile(path)
        return {"ok": True}

    @app.get("/api/jobs")
    def get_jobs():
        return jobs.listar()

    @app.get('/api/notificacoes')
    def notificacoes(desde:int|None=None):
        return jobs.notificacoes(desde)

    @app.post('/api/jobs/{job_id}/orientacao')
    def orientar_job(job_id:str,value:dict):
        jobs.orientar(job_id,value.get('texto'))
        return jobs.obter(job_id)

    @app.post("/api/jobs/teste", status_code=201)
    def new_job():
        return jobs.criar()

    @app.post("/api/jobs/{job_id}/cancelar")
    def cancel_job(job_id: str):
        return jobs.cancelar(job_id)

    @app.post("/api/jobs/{job_id}/reenviar", status_code=201)
    def retry_job(job_id: str):
        old = jobs.obter(job_id)
        if old["status"] in ("pendente", "rodando"):
            raise HTTPException(409, "Aguarde ou cancele o job antes de reenviar.")
        return jobs.criar(old['tipo'], json.loads(old['payload']), old['nome'])

    @app.get('/api/jobs/{job_id}/log')
    def job_log(job_id: str):
        job=jobs.obter(job_id)
        linhas=[f"{job['nome']} — {job['id']}",f"Status: {job['status']} | Progresso: {job['progresso']}%",'']
        linhas.extend(f"[{l['hora']}] {l['mensagem']}" for l in jobs.logs(job_id))
        return {'texto':'\n'.join(linhas)}

    @app.get("/api/jobs/{job_id}/eventos")
    async def events(job_id: str, request: Request):
        jobs.obter(job_id)
        try:
            cursor = max(0, int(request.headers.get("last-event-id", "0")))
        except ValueError:
            cursor = 0

        async def stream():
            nonlocal cursor
            while not await request.is_disconnected():
                for line in jobs.logs(job_id, cursor):
                    cursor = line["id"]
                    yield f"id: {cursor}\nevent: log\ndata: {json.dumps(line, ensure_ascii=False)}\n\n"
                current = jobs.obter(job_id)
                yield f"event: status\ndata: {json.dumps(current, ensure_ascii=False)}\n\n"
                if current["status"] in ("feito", "erro", "cancelado", "aguardando_resposta", "aguardando_confirmacao"):
                    yield "event: fim\ndata: {}\n\n"
                    break
                await asyncio.sleep(0.4)
        return StreamingResponse(stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})

    from app.rotas_projeto import registrar
    registrar(app, config, jobs, templates, contexto)
    from app.rotas_publicacao import registrar as registrar_publicacao
    registrar_publicacao(app,config,jobs)
    from app.rotas_agenda import registrar as registrar_agenda
    registrar_agenda(app,config,jobs,templates,contexto)
    async def pipeline_job(payload,log):
        from app.pipeline import executar
        path=projetos.resolver(projetos.raiz_projetos(config.ler().projetos),payload['nome'])
        if str(path)!=payload['caminho']:raise ValueError('A pasta de projetos mudou.')
        await executar(path,config.ler(),log,jobs.handlers['publicacao'],payload.get('um_passo',False))
    jobs.handlers['pipeline']=pipeline_job
    async def tecelao_job(payload,log):
        from app.tecelao import executar
        path=projetos.resolver(projetos.raiz_projetos(config.ler().projetos),payload['nome'])
        await executar(path,config.ler(),log,jobs.handlers['publicacao'],jobs)
    jobs.handlers['tecelao']=tecelao_job
    @app.post('/api/projeto/{nome}/tecelao')
    def tecelao_start(nome:str):
        projetos.resolver(projetos.raiz_projetos(config.ler().projetos),nome)
        return jobs.criar('tecelao',{'nome':nome},'Tecelão · '+nome)

    @app.post('/api/projeto/{nome}/pipeline')
    def pipeline_start(nome:str,value:dict):
        from app.transcricao import exigir_renomeado
        path=projetos.resolver(projetos.raiz_projetos(config.ler().projetos),nome)
        exigir_renomeado(path)
        return jobs.criar('pipeline',{'nome':nome,'caminho':str(path),'um_passo':value.get('um_passo',False)},'Pipeline · '+nome)
    return app


app = create_app()
