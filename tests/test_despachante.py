from datetime import datetime
from zoneinfo import ZoneInfo
import pytest
from app.despachante import Despachante
from app.estado import gravar_json


def test_reserva_e_limite_por_rede(tmp_path):
    d=Despachante(tmp_path)
    d.salvar({'limite_diario':1,'regras':[{'tipo':'imagem','redes':['instagram'],'dia':0,'hora':'12:00'},{'tipo':'imagem','redes':['instagram'],'dia':0,'hora':'13:00'}]})
    now=datetime(2026,12,7,10,tzinfo=ZoneInfo('America/Sao_Paulo'))
    a={'id':'a','tipo':'imagem'};a['agendamento']=d.reservar(a,now);a['status']='ensaio';gravar_json(tmp_path/'a.json',a)
    b=d.reservar({'id':'b','tipo':'imagem'},now)
    assert b['data'].startswith('2026-12-14')
    assert d.reservar(a,now)['requestId']==a['agendamento']['requestId']


def test_ads_nao_reservado(tmp_path):
    d=Despachante(tmp_path)
    with pytest.raises(ValueError,match='excluído'):d.reservar({'id':'a','tipo':'ads'})
    with pytest.raises(ValueError):d.arquivo('../escape')


def test_psd_camadas(tmp_path):
    from app.artifice import gerar
    from psd_tools import PSDImage
    r=gerar(tmp_path,{'slides':[{'titulo':'Teste','texto':'Camadas separadas'}]})
    p=PSDImage.open(tmp_path/r['id']/'01.psd')
    assert [layer.name for layer in p]==['Fundo','Identidade','Título','Corpo','Numeração']

def test_envio_incerto_nao_repete(tmp_path,monkeypatch):
    import asyncio
    from app import mlabs
    d=Despachante(tmp_path);d.salvar({'ensaio':False,'profile_id':'teste'})
    gravar_json(tmp_path/'a.json',{'id':'a','status':'reservado'})
    calls=[]
    async def fail(*args):calls.append(args);raise TimeoutError()
    monkeypatch.setattr(mlabs,'agendar',fail)
    with pytest.raises(TimeoutError):asyncio.run(d.enviar('a',lambda _:None))
    with pytest.raises(ValueError):asyncio.run(d.enviar('a',lambda _:None))
    assert len(calls)==1
    assert d.itens()[0]['status']=='envio_incerto'


def test_revisao_ensaio_nao_publica(tmp_path,monkeypatch):
    import asyncio
    from PIL import Image
    from app import codex_bridge
    from app.despachante import Revisao
    pasta=tmp_path/'peca';pasta.mkdir();Image.new('RGB',(10,10)).save(pasta/'1.png')
    d=Despachante(tmp_path/'d');d.salvar({'regras':[{'tipo':'imagem','redes':['instagram'],'dia':i,'hora':'23:59'} for i in range(7)]})
    gravar_json(d.root/'a.json',{'id':'a','tipo':'imagem','pasta':str(pasta),'arquivos':['1.png']})
    async def aprovar(*args,**kwargs):
        assert kwargs['imagens']==[pasta/'1.png']
        return Revisao(aprovado=True,nota=9,motivos=['Legível'],alteracoes=[])
    monkeypatch.setattr(codex_bridge,'chamar',aprovar)
    result=asyncio.run(d.revisar('a',lambda _:None))
    assert result['status']=='ensaio' and result['revisoes'][0]['revisor']=='codex'
    assert 'recibo' not in result


def test_terceira_reprovacao_para(tmp_path,monkeypatch):
    import asyncio
    from PIL import Image
    from app import codex_bridge
    from app.despachante import Revisao
    Image.new('RGB',(10,10)).save(tmp_path/'1.png');d=Despachante(tmp_path/'d')
    gravar_json(d.root/'a.json',{'id':'a','tipo':'imagem','pasta':str(tmp_path),'arquivos':['1.png'],'revisoes':[{},{}]})
    async def reprovar(*args,**kwargs):return Revisao(aprovado=False,nota=1,motivos=['Erro'],alteracoes=['Corrigir'])
    monkeypatch.setattr(codex_bridge,'chamar',reprovar)
    result=asyncio.run(d.revisar('a',lambda _:None))
    assert result['status']=='precisa_humano'
    with pytest.raises(ValueError):asyncio.run(d.corrigir('a',lambda _:None))

def test_calendario_remoto_contrato_real(tmp_path,monkeypatch):
    import asyncio
    from app import mlabs
    d=Despachante(tmp_path);d.salvar({'profile_id':'perfil'})
    async def fake(*args,**kwargs):return [{'type':'text','text':'{"schedules":[{"id":"post","scheduledAt":"2026-12-22T13:00:00.000Z","channelSourceKey":"tiktok_business"}],"nextCursor":null}'}]
    monkeypatch.setattr(mlabs,'chamar',fake)
    asyncio.run(d.atualizar_remotos())
    from app.despachante import ler
    item=ler(tmp_path/'.cache/remotos.json',[])[0]
    assert item['agendamento']=={'data':'2026-12-22T10:00:00-03:00','redes':['tiktok_business']}

def test_despachante_acompanha_troca_da_pasta(tmp_path):
    atual=[tmp_path/'primeiro']
    d=Despachante(lambda:atual[0]);d.salvar({'limite_diario':2})
    atual[0]=tmp_path/'segundo'
    assert d.config().limite_diario==5
    d.salvar({'limite_diario':7})
    atual[0]=tmp_path/'primeiro'
    assert d.config().limite_diario==2
