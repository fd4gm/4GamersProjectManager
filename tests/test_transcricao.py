from app.transcricao import melhores, juntar, exigir_renomeado
import pytest


def test_portao_renomeacao(tmp_path):
    with pytest.raises(ValueError, match='renomeação'):
        exigir_renomeado(tmp_path)


def test_prioridade_audio_e_exclusoes():
    itens = [{'take':1,'audio':'Camera','tem_audio':True}, {'take':1,'audio':'Microfone','tem_audio':True}, {'take':2,'audio':'Microfone','tem_audio':True,'audio_ruim':True}]
    assert melhores(itens) == [itens[1]]


def test_falantes_por_sobreposicao():
    s = [{'inicio':0,'fim':4,'texto':'Olá'}, {'inicio':5,'fim':9,'texto':'Teste'}]
    result = juntar(s,[{'inicio':0,'fim':4,'falante':'Rodrigo'}, {'inicio':5,'fim':9,'falante':'Desconhecido_1'}])
    assert [i['falante'] for i in result] == ['Rodrigo','Fellipe/Outro']
