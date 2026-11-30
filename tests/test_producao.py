import asyncio
from types import SimpleNamespace
import pytest
from app import producao, midias, formatos
from app.estado import gravar_json


def test_json_estrito():
    assert producao.extrair_json('<resultado>{"ok":true}</resultado>')['ok']
    with pytest.raises(ValueError): producao.extrair_json('Tudo certo!')


def test_identificacao_validada_e_confirmacao(tmp_path,monkeypatch):
    midias.estado(tmp_path,'renomear','feito')
    gravar_json(tmp_path/'.pm/transcricao.json',{'takes':[{'segmentos':[{'inicio':2,'texto':'Quem sou eu?'}]}]})
    async def fake(*args,**kwargs):
        return SimpleNamespace(status='feito',resposta='{"formato":"QuemSouEu","confianca":0.9,"evidencia":"Quem sou eu?"}',session_id='abc',log=tmp_path/'log')
    monkeypatch.setattr(producao,'rodar_job_claude',fake)
    cfg=SimpleNamespace(projetos=str(tmp_path))
    asyncio.run(producao.identificar(tmp_path,cfg,lambda _:None))
    assert midias.ler(tmp_path/'.pm/estado.json')['etapas']['formato']['status']=='aguardando_confirmacao'
    assert producao.confirmar_formato(tmp_path,cfg,'QuemSouEu')['confirmado']
    with pytest.raises(ValueError): producao.confirmar_formato(tmp_path,cfg,'Inexistente')


def test_regras_organizar_e_nao_postar():
    assert not formatos.regra('', 'Ads')['postar']
    assert formatos.regra('', 'Viral')['etapas']==[]
    assert 'thumbs' in formatos.regra('', 'PodCast')['etapas']
