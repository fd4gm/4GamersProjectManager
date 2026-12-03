from datetime import timedelta
import pytest
from PIL import Image
from app.vigilante import Catalogo,dias,agora
from app.artifice import gerar

@pytest.mark.parametrize('nota,esperado',[(0,1),(3,1),(3.1,4),(5,4),(5.1,7),(8,7),(8.01,14),(10,14)])
def test_retencao(nota,esperado):assert dias(nota)==esperado

def test_catalogo(tmp_path):
    c=Catalogo(tmp_path)
    a=c.adicionar({'titulo':'Notícia','url':'https://example.org/1','nota':3})
    assert c.adicionar({'titulo':'Outro título','url':'https://example.org/1','nota':10})==a
    assert len(c.itens())==1
    assert c.limpar(agora()+timedelta(days=2))==1
    assert c.itens()==[]
    with pytest.raises(ValueError):c.adicionar({'titulo':'X','url':'javascript:alert(1)'})

def test_psd_png_validos(tmp_path):
    r=gerar(tmp_path,{'slides':[{'titulo':'4Gamers','texto':'Teste de exportação'}]})
    for ext in ('png','psd'):
        with Image.open(tmp_path/r['id']/('01.'+ext)) as im:
            im.load();assert im.size==(1080,1350)

def test_rotas(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import create_app
    from app.config import ConfigStore,Configuracao
    cp=tmp_path/'config.json'
    ConfigStore(cp).salvar(Configuracao(projetos=str(tmp_path/'Projetos'),ferramentas=str(tmp_path/'tools'),biblioteca=str(tmp_path/'lib'),relatorios=str(tmp_path/'reports')))
    with TestClient(create_app(cp,tmp_path/'local')) as client:
        for url in ('/','/vigilante','/artifice','/api/central/catalogo','/api/central/pecas','/api/central/config'):
            assert client.get(url).status_code==200
