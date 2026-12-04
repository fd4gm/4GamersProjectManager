import asyncio,json
from pathlib import Path
from types import SimpleNamespace
import pytest
from app.comentarios import Caixa
from app import integracoes
from app.classificacao import classificar,Lote
from app.vigilante import Catalogo
from app import classificacao


def test_comentarios_recibo_e_nao_duplica(tmp_path,monkeypatch):
    c=Caixa(tmp_path/'c.db');c.importar([{'rede':'youtube','comentario_id':'a','texto':'Obrigado','data':'2026-12-04T12:00:00Z'}]);calls=[]
    async def enviar(*args):calls.append(args);return {'resposta_id':'recibo'}
    monkeypatch.setattr(integracoes,'chamar',enviar)
    asyncio.run(c.enviar('', 'youtube','a','Valeu'))
    with pytest.raises(ValueError):asyncio.run(c.enviar('','youtube','a','Valeu'))
    c.importar([{'rede':'youtube','comentario_id':'a','texto':'Obrigado','respondido_pelo_canal':False}])
    assert c.obter('youtube','a')['estado']=='respondido'
    assert len(calls)==1


def test_timeout_comentario_nao_repete(tmp_path,monkeypatch):
    c=Caixa(tmp_path/'c.db');c.importar([{'rede':'youtube','comentario_id':'a','texto':'Oi'}])
    async def enviar(*args):raise TimeoutError()
    monkeypatch.setattr(integracoes,'chamar',enviar)
    with pytest.raises(TimeoutError):asyncio.run(c.enviar('','youtube','a','Oi'))
    assert c.obter('youtube','a')['estado']=='envio_incerto'
    with pytest.raises(ValueError):asyncio.run(c.enviar('','youtube','a','Oi'))


def test_classificacao_atomica_contrato(tmp_path,monkeypatch):
    c=Catalogo(tmp_path);a=c.adicionar({'url':'https://example.org/a','titulo':'A','nota':3})
    async def fake(*args):return Lote.model_validate({'itens':[{'id':a['id'],'nota':9,'tags':['hardware'],'duplicata_de':None}]})
    monkeypatch.setattr(classificacao,'chamar',fake)
    asyncio.run(classificar(c,lambda _:None));r=c.itens()[0]
    assert r['nota']==9 and r['avaliador']=='codex'
    from datetime import datetime
    assert (datetime.fromisoformat(r['expira'])-datetime.fromisoformat(r['coletado'])).days==14


def test_pixabay_manifesto_preservado(tmp_path):
    from app.biblioteca import indexar
    from PIL import Image
    p=tmp_path/'Imagens/livres/pixabay';p.mkdir(parents=True)
    Image.new('RGB',(5,5)).save(p/'pc.png')
    (p/'_fontes.json').write_text(json.dumps([{'arquivo':'pc.png','fonte':'pixabay','pagina':'https://pixabay.com/photos/pc-1/','licenca':'Pixabay Content License','tags':'computer, hardware','autor':'Teste','baixado_em':'2026-12-04'}]))
    r=asyncio.run(indexar(tmp_path))['itens'][0]
    assert r['copyright']=='livre' and r['origem_tags']=='pixabay' and 'computer' in r['tags']


def test_editio_rejeita_artefato_externo(tmp_path,monkeypatch):
    from app import editio,producao,midias
    ferramentas=tmp_path/'tools';(ferramentas/'editio').mkdir(parents=True);(ferramentas/'editio/editio.py').touch()
    p=tmp_path/'26-12-04_Teste';p.mkdir();midias.estado(p,'renomear','feito')
    async def fake(*args,**kwargs):return editio.ResultadoEditio(projeto=p.name,status='ok',arquivos=['../out.xml','../out.mp4'])
    monkeypatch.setattr(producao,'chamar',fake)
    with pytest.raises(ValueError):asyncio.run(editio.executar(p,SimpleNamespace(ferramentas=str(ferramentas)),'cortes',lambda _:None))
    assert midias.ler(p/'.pm/estado.json')['etapas']['cortes']['status']=='erro'

def test_entrada_estabilidade_originais_e_recuperacao(tmp_path):
    from app.entrada import Entrada
    inbox=tmp_path/'_Entrada';inbox.mkdir();source=inbox/'Camera.mp4';source.write_bytes(b'video-sintetico')
    entrada=Entrada()
    assert entrada.verificar(tmp_path,0) is None
    assert entrada.verificar(tmp_path,119) is None
    nome=entrada.verificar(tmp_path,121)
    assert source.exists() and (tmp_path/nome/'Midia/Camera.mp4').read_bytes()==source.read_bytes()
    (tmp_path/'_central/entrada_processada.json').unlink()
    nova=Entrada();assert nova.verificar(tmp_path,200) is None
    assert nova.verificar(tmp_path,400) is None
