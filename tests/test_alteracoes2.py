import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo
import pytest
from app.vigilante import Catalogo
from app.despachante import Despachante,Regra
from app.rotas_bancos import Busca,validar
from app.biblioteca import indexar,ler
from app.estado import gravar_json


def test_rss_defaults_seed_once_preserve_removal(tmp_path):
    cat=Catalogo(tmp_path)
    cfg=cat.config();assert len(cfg['fontes'])==12 and cfg['tiktok']
    cfg['fontes']=cfg['fontes'][1:];cfg['tiktok']=False
    cat.configurar(cfg)
    assert len(Catalogo(tmp_path).config()['fontes'])==11
    assert not cat.config()['tiktok']


def test_weekly_multi_day_and_legacy_migration(tmp_path):
    assert Regra(tipo='longo',redes=['youtube'],dia=4,hora='12:00').dias==[4]
    d=Despachante(tmp_path)
    d.salvar({'regras':[{'tipo':'longo','redes':['youtube','facebook'],'dias':[0,2,4],'hora':'12:00'}]})
    slot=d.reservar({'id':'teste','tipo':'longo'},datetime(2026,12,1,13,tzinfo=ZoneInfo('America/Sao_Paulo')))
    assert slot['data'].startswith('2026-12-02T12:00')
    assert slot['redes']==['youtube','facebook']
    with pytest.raises(ValueError):Regra(tipo='longo',redes=['youtube'],dias=[8],hora='12:00')


def test_provider_rejects_unavailable_formats():
    for fonte,tipo in [('pixabay','musica'),('unsplash','video'),('sketchfab','sfx')]:
        with pytest.raises(ValueError):validar(Busca(fonte=fonte,tipo=tipo,consulta='teste'))


def test_targeted_catalog_preserves_other_items_and_source(tmp_path):
    (tmp_path/'old.png').write_bytes(b'old')
    asyncio.run(indexar(tmp_path))
    asset=tmp_path/'new.png';asset.write_bytes(b'new')
    gravar_json(tmp_path/'_fontes.json',[{'arquivo':'new.png','fonte':'pixabay','pagina':'https://pixabay.com/photos/123','licenca':'Pixabay Content License','tags':['computador'],'autor':'Autor'}])
    asyncio.run(indexar(tmp_path,somente=asset))
    items=ler(tmp_path)['itens'];assert len(items)==2
    new=next(i for i in items if i['arquivo']=='new.png')
    assert new['copyright']=='livre' and 'computador' in new['tags']
    with pytest.raises(ValueError):asyncio.run(indexar(tmp_path,somente=tmp_path.parent/'outside.png'))


def test_personagens_follow_file_type(tmp_path):
    from app.biblioteca import metadados
    assert metadados('Personagens/rodrigo.png')['tipo']=='imagem'
    assert metadados('Personagens/rodrigo.glb')['tipo']=='3d'
