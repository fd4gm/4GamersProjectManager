import base64
from io import BytesIO
from types import SimpleNamespace
import pytest
from PIL import Image
from app import imagens,publicacao,midias
from app.estado import gravar_json

def test_import_png_versionado_e_validacao(tmp_path):
    cfg=SimpleNamespace(biblioteca=str(tmp_path/'Biblioteca'))
    b=BytesIO();Image.new('RGBA',(20,20)).save(b,format='PNG');encoded=base64.b64encode(b.getvalue()).decode()
    a=imagens.importar(tmp_path,encoded,cfg,'Visitante')
    c=imagens.importar(tmp_path,encoded,cfg,'Visitante')
    assert a['arquivo']!=c['arquivo']
    assert (tmp_path/'Biblioteca/Imagens/ParaThumb/Convidados/Visitante_v1.png').is_file()
    with pytest.raises(ValueError):imagens.importar(tmp_path,encoded,cfg,'../fora')

def test_aprovacao_reserva_episodio_uma_vez(tmp_path):
    cfg=SimpleNamespace(projetos=str(tmp_path))
    p=tmp_path/'Projeto';p.mkdir();f=p/'Final.mp4';f.write_bytes(b'mp4')
    gravar_json(p/'.pm/render.json',{'arquivos':['Final.mp4']})
    gravar_json(p/'.pm/formato.json',{'formato':'X1Sorte'})
    value={'titulos':['A','B','C'],'frases_thumb':['A','B','C'],'descricao':'Descrição','capitulos':'00:00 Início','tags':['hardware'],'episodio':{'numero':3,'evidencia':'manual'},'fonte':str(f)}
    gravar_json(p/'.pm/textos.json',value)
    publicacao.salvar(p,cfg,value,True);publicacao.salvar(p,cfg,value,True)
    assert midias.ler(tmp_path/'_episodios.json')['X1Sorte']==3
    f2=p/'Final2.mp4';f2.write_bytes(b'mp4');gravar_json(p/'.pm/render.json',{'arquivos':['Final2.mp4']})
    with pytest.raises(ValueError,match='render mudou'):publicacao.salvar(p,cfg,value,True)
