import asyncio
from types import SimpleNamespace
from app import biblioteca,render
from app.estado import gravar_json

def test_copyright_e_revisao(tmp_path):
    (tmp_path/'NCS.png').write_bytes(b'png')
    asyncio.run(biblioteca.indexar(tmp_path))
    biblioteca.copyright(tmp_path,'NCS.png','protegido')
    assert asyncio.run(biblioteca.indexar(tmp_path))['itens'][0]['copyright']=='protegido'
    assert biblioteca.classificar('The Witcher NCS')=='protegido'
    gravar_json(tmp_path/'_indice.json',{'itens':[{'arquivo':'x.mp3','tipo':'musica','copyright':'desconhecido'},{'arquivo':'NCS.mp3','tipo':'musica','copyright':'livre'}]})
    assert len(biblioteca.permitidos(tmp_path,{'musica':'sem_copyright'}))==1

def test_referencia_persistente_e_versoes(tmp_path):
    for n in (1,2): (tmp_path/f'Videos/Referencias_ClaudeMotion/Referencia_{n}').mkdir(parents=True)
    cfg=SimpleNamespace(biblioteca=str(tmp_path),projetos=str(tmp_path))
    a=biblioteca.referencia(tmp_path,cfg,'Ads')
    assert biblioteca.referencia(tmp_path,cfg,'Ads')==a
    p=render.proximo(tmp_path/'Exports','Final','.mp4'); p.write_bytes(b'1')
    assert render.proximo(tmp_path/'Exports','Final','.mp4').name=='Final_v2.mp4'
