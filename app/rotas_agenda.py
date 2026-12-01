from datetime import datetime
import calendar
from pathlib import Path
from zoneinfo import ZoneInfo
from fastapi import APIRouter,Request
from app import agenda,projetos

def registrar(app,config,jobs,templates,contexto):
    router=APIRouter()
    async def consulta(payload,log):await agenda.consultar(Path(config.ler().projetos),log)
    jobs.handlers['agenda_consulta']=consulta
    async def legenda(payload,log):await agenda.legenda_curto(config.ler(),payload['id'],log)
    jobs.handlers['legenda']=legenda

    @router.get('/agenda')
    def tela(request:Request):return templates.TemplateResponse(request=request,name='agenda.html',context=contexto(request,'agenda'))

    @router.get('/api/agenda')
    def listar(mes:str):
        try:inicio=datetime.strptime(mes,'%Y-%m').replace(tzinfo=ZoneInfo('America/Sao_Paulo'))
        except ValueError:raise ValueError('Mês inválido.')
        service=agenda.Agenda(config.ler());data=service.ler();regras=agenda.calendario();ocupados=service.ocupados(data)
        dias=calendar.monthrange(inicio.year,inicio.month)[1]
        horarios=[]
        for grupo in ('longos','curtos'):
            for categoria in regras[grupo]:
                horarios.extend({'data':d.isoformat(),'categoria':categoria,'grupo':grupo,'ocupado':d.isoformat() in ocupados} for d in agenda.slots(regras,grupo,categoria,inicio,dias))
        return {**data,'slots':sorted(horarios,key=lambda s:s['data']), 'modo':'simulado',
                'remoto':agenda.midias.ler(service.root/'_agenda_remota.json',{}),
                'aviso':'Aprovar testa o envio localmente. Nenhum post é enviado. Consulte mLabs para atualizar os horários ocupados.'}

    @router.post('/api/agenda/consultar')
    def consultar():return jobs.criar('agenda_consulta',{},'Consultar mLabs (somente leitura)')

    @router.get('/api/calendario')
    def regras():return {'yaml':agenda.CALENDARIO.read_text(encoding='utf-8'),'dados':agenda.calendario()}

    @router.put('/api/calendario')
    def salvar_regras(value:dict):
        texto=value['yaml'] if 'yaml' in value else agenda.yaml.safe_dump(value['dados'],allow_unicode=True,sort_keys=False)
        agenda.validar_calendario(texto)
        with agenda._lock:
            temp=agenda.CALENDARIO.with_suffix('.tmp');temp.write_text(texto,encoding='utf-8');temp.replace(agenda.CALENDARIO)
        return {'ok':True}

    @router.post('/api/projeto/{nome}/agenda')
    def preparar(nome:str):return agenda.Agenda(config.ler()).preparar(nome)

    @router.put('/api/agenda/{ident}')
    def alterar(ident:str,value:dict):return agenda.Agenda(config.ler()).alterar(ident,value)

    @router.post('/api/agenda/{ident}/aprovar')
    def aprovar(ident:str):return agenda.Agenda(config.ler()).aprovar(ident)

    @router.post('/api/agenda/{ident}/legenda')
    def gerar_legenda(ident:str):return jobs.criar('legenda',{'id':ident},'Legenda de curto')

    app.include_router(router)
