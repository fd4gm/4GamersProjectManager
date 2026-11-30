import asyncio
from pathlib import Path
from types import SimpleNamespace
import pytest
from app import pipeline,midias,formatos
from app.monitor import Monitor
from app.jobs import Jobs
from app.estado import gravar_json

def test_monitor_estabilidade_proxies_e_evento_repetido(tmp_path):
    m=Monitor(None,None,tmp_path);m.root=tmp_path
    p=tmp_path/'26-11-30_Ads/Midia/fonte.mp4';p.parent.mkdir(parents=True);p.write_bytes(b'a')
    m.observar(p,0);assert not m.prontos(29)
    p.write_bytes(b'ab');m.observar(p,29);assert not m.prontos(30)
    assert m.prontos(60)=={'26-11-30_Ads'};assert not m.prontos(90)
    proxy=p.parent/'Proxies/a.mp4';proxy.parent.mkdir();proxy.write_bytes(b'x');m.observar(proxy,0);assert not m.prontos(100)

def test_pipeline_para_e_retoma_sem_repetir(tmp_path):
    p=tmp_path/'26-11-30_Ads';p.mkdir();cfg=SimpleNamespace(projetos=str(tmp_path),ferramentas='',biblioteca='')
    midias.estado(p,'renomear','feito');calls=[]
    async def trans(p,cfg,log):
        calls.append('transcrever');gravar_json(p/'.pm/transcricao.json',{'takes':[{}]});midias.estado(p,'transcrever','feito')
    async def identificar(p,cfg,log):
        calls.append('formato');gravar_json(p/'.pm/formato.json',{'formato':'Ads','confirmado':False});midias.estado(p,'formato','aguardando_confirmacao')
    async def fail(p,cfg,log):calls.append('cortes');raise ValueError('falha controlada')
    executor={'transcrever':trans,'formato':identificar,'cortes':fail}
    asyncio.run(pipeline.executar(p,cfg,lambda _:None,None,executores=executor))
    asyncio.run(pipeline.executar(p,cfg,lambda _:None,None,executores=executor))
    assert calls==['transcrever','formato']
    gravar_json(p/'.pm/formato.json',{'formato':'Ads','confirmado':True});midias.estado(p,'formato','feito')
    with pytest.raises(ValueError,match='controlada'):asyncio.run(pipeline.executar(p,cfg,lambda _:None,None,executores=executor))
    assert calls==['transcrever','formato','cortes']
    assert midias.ler(p/'.pm/estado.json')['etapas']['cortes']['status']=='erro'

def test_fila_nao_duplica_projeto_e_gate(tmp_path):
    j=Jobs(tmp_path/'jobs.db');j.preparar()
    a=j.criar('pipeline',{'nome':'Projeto'})
    assert j.criar('producao',{'nome':'Projeto','etapa':'cortes'})['id']==a['id']
    with pytest.raises(ValueError,match='renomeação'):asyncio.run(pipeline.executar(tmp_path,SimpleNamespace(),print,None))
    with pytest.raises(ValueError):formatos.Formato(chave='X',nome='X',etapas=['apagar'])
