import asyncio
import json
from types import SimpleNamespace
from datetime import datetime, timedelta
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from app import midias, transcricao, producao
from app.jobs import Jobs
from app.estado import gravar_json
from app.rotas_projeto import registrar


def test_takes_ja_nomeados_fora_do_plano_sao_transcritos(tmp_path,monkeypatch):
    pasta=tmp_path/'Midia';pasta.mkdir()
    for take in (1,2):
        for nome in ('Video1_AudioCamera-Geral','Video2_AudioMicrofones-Rodrigo-Marcos'):
            (pasta/f'Take{take}_{nome}.mp4').write_bytes(b'video')
    (pasta/'Proxies').mkdir();(pasta/'Proxies/Take3_AudioCamera-Geral.mp4').write_bytes(b'proxy')
    gravar_json(tmp_path/'.pm/renomear_previa.json',{'status':'feito','itens':[{'ignorar':True,'tem_audio':True,'take':1,'audio':'Microfone','novo':'Midia/Audio.mp3'}]})
    async def probe(*a,**kw):return {'codigo':0,'stdout':'{"streams":[{"codec_type":"audio"}]}','stderr':''}
    monkeypatch.setattr(transcricao,'executar',probe)
    itens=asyncio.run(transcricao.fontes_existentes(tmp_path))
    assert [i['take'] for i in itens]==[1,2]
    assert all('Microfones' in i['novo'] for i in itens)


def test_pergunta_nao_e_conclusao_e_sessao_preservada(tmp_path,monkeypatch):
    async def fake(*a,**kw):return SimpleNamespace(status='feito',resposta='Confirme: Rodrigo está à direita?',session_id='abc-123',log=tmp_path/'log')
    monkeypatch.setattr(producao,'rodar_job_claude',fake)
    with pytest.raises(producao.AguardandoResposta):
        asyncio.run(producao.chamar(tmp_path,'cortes',{},producao.Artefatos,lambda _:None,local=True))
    assert midias.ler(tmp_path/'.pm/cortes_sessao.json')['session_id']=='abc-123'
    assert not (tmp_path/'.pm/cortes.json').exists()


def test_responder_usa_sessao_do_job_e_preserva_instrucoes(tmp_path):
    p=tmp_path/'26-10-27_QuemSouEu';p.mkdir()
    cfg=SimpleNamespace(ler=lambda:SimpleNamespace(projetos=str(tmp_path)))
    jobs=Jobs(tmp_path/'jobs.db');jobs.preparar()
    old=jobs.criar('producao',{'nome':p.name,'caminho':str(p),'etapa':'cortes','extra':{'informacoes_adicionais':'Use Audio_2'}})
    jobs.registrar_log(old['id'],json.dumps({'tipo':'ResultMessage','session_id':'sessao-original','conteudo':'Qual lado?'}))
    jobs.atualizar(old['id'],'erro',10,'Resposta inválida')
    gravar_json(p/'.pm/cortes_sessao.json',{'session_id':'outra-sessao'})
    app=FastAPI();registrar(app,cfg,jobs,None,None)
    with TestClient(app) as c:
        assert c.get('/api/jobs/'+old['id']+'/resposta').json()['session_id']=='sessao-original'
        r=c.post('/api/jobs/'+old['id']+'/resposta',json={'informacoes_adicionais':'Rodrigo direita, Marcos esquerda'})
        assert r.status_code==200
        payload=json.loads(r.json()['payload'])
        assert payload['extra']['retomar']=='sessao-original'
        assert payload['extra']['informacoes_adicionais']=='Use Audio_2'
        assert 'Rodrigo direita' in payload['extra']['resposta_usuario']
        assert c.post('/api/jobs/'+old['id']+'/resposta',json={'informacoes_adicionais':'outra'}).status_code==409


def test_estimativa_usa_historico_e_tempo_nao_avanca_apos_terminar(tmp_path):
    jobs=Jobs(tmp_path/'jobs.db');jobs.preparar()
    old=jobs.criar('producao',{'etapa':'cortes'})
    inicio=datetime.now().astimezone()-timedelta(minutes=10)
    with jobs.db() as conn:
        conn.execute("UPDATE jobs SET status='feito',iniciado=?,finalizado=? WHERE id=?",(inicio.isoformat(),(inicio+timedelta(minutes=8)).isoformat(),old['id']))
    novo=jobs.criar('producao',{'etapa':'cortes'})
    jobs.atualizar(novo['id'],'rodando',10,'iniciou')
    assert 470<=jobs.obter(novo['id'])['restante_segundos']<=480
    jobs.atualizar(novo['id'],'aguardando_resposta',10,'pergunta')
    assert jobs.obter(novo['id'])['finalizado']
    assert jobs.obter(novo['id'])['restante_segundos'] is None


def test_worker_preserva_pausa(tmp_path):
    async def run():
        jobs=Jobs(tmp_path/'jobs.db')
        async def handler(payload,log):raise producao.AguardandoResposta('Confirme o lado')
        jobs.handlers['producao']=handler
        await jobs.iniciar()
        try:
            j=jobs.criar('producao',{})
            for _ in range(100):
                await asyncio.sleep(.01)
                if jobs.obter(j['id'])['status']=='aguardando_resposta':break
            assert jobs.obter(j['id'])['status']=='aguardando_resposta'
        finally:await jobs.parar()
    asyncio.run(run())


def test_transcricao_assistida_recebe_orientacao_e_valida_resumo(tmp_path,monkeypatch):
    midias.estado(tmp_path,'renomear','feito')
    rel='CorteAuto/transcricao/exec_1/resumo.json'
    gravar_json(tmp_path/rel,{'takes':[{'audio':'Audio_2.wav','segmentos':[{'inicio':0,'fim':1,'texto':'Oi','falante':'Rodrigo'}]}]})
    async def fake(projeto,prompt,*args,**kwargs):
        assert 'Rodrigo direita' in prompt
        return SimpleNamespace(status='feito',resposta=json.dumps({'arquivos':[rel]}),session_id='sessao-1',log=tmp_path/'log')
    monkeypatch.setattr(producao,'rodar_job_claude',fake)
    asyncio.run(producao.transcrever_assistido(tmp_path,SimpleNamespace(ferramentas='ferramentas'),lambda _:None,{'informacoes_adicionais':'Rodrigo direita'}))
    assert midias.ler(tmp_path/'.pm/transcricao.json')['takes'][0]['audio']=='Audio_2.wav'
    assert midias.ler(tmp_path/'.pm/estado.json')['etapas']['transcrever']['status']=='feito'
