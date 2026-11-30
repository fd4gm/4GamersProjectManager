from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo
import pytest
from app import agenda
from app.estado import gravar_json

def test_slots_terca_inativa_e_ocupado():
    r=agenda.calendario();inicio=datetime(2026,11,30,tzinfo=ZoneInfo('America/Sao_Paulo'))
    primeiro=agenda.proximo(r,'longos','produzido_desafio',[],inicio)
    assert primeiro=='2026-12-03T17:00:00-03:00'
    assert agenda.proximo(r,'longos','produzido_desafio',[primeiro],inicio)=='2026-12-10T17:00:00-03:00'

def test_fila_duplicidade_e_envio_mock(tmp_path):
    p=tmp_path/'26-11-30_X1Sorte';p.mkdir();(p/'Exports').mkdir();(p/'Exports/Final_v1.mp4').write_bytes(b'video de teste')
    gravar_json(p/'.pm/formato.json',{'formato':'X1Sorte'})
    gravar_json(p/'.pm/render.json',{'arquivos':['Exports/Final_v1.mp4'],'final':True})
    gravar_json(p/'.pm/textos.json',{'titulos':['Titulo'],'descricao':'Legenda','aprovado':True})
    gravar_json(p/'.pm/thumbs.json',{'arquivos':['a.png','b.png','c.png'],'aprovado':True})
    cfg=SimpleNamespace(projetos=str(tmp_path));a=agenda.Agenda(cfg)
    assert len(a.preparar(p.name)['itens'])==1
    assert len(a.preparar(p.name)['itens'])==1
    ident=a.ler()['itens'][0]['id'];item=a.aprovar(ident)
    assert item['status']=='simulado' and item['recibo']['publicado'] is False
    assert len(item['protocolo'])==4
    assert a.aprovar(ident)['recibo']['id']==item['recibo']['id']
    gravar_json(p/'.pm/formato.json',{'formato':'Ads'})
    assert agenda.elegiveis(p,cfg)==[]

def test_calendario_recusa_outro_perfil():
    with pytest.raises(ValueError):agenda.validar_calendario('fuso: America/Sao_Paulo\nperfis: [PC Upgrade]')
