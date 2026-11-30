from app import midias
from app.estado import gravar_json
import pytest


def preparar(tmp_path):
    projeto = tmp_path/'26-11-26_Teste'
    pasta = projeto/'Midia'
    pasta.mkdir(parents=True)
    original = pasta/'MVI_123.MP4'
    original.write_bytes(b'midia-de-teste')
    item = dict(id='1',arquivo='Midia/MVI_123.MP4',original=original.name,assinatura=midias.assinatura(original),video=True,tem_audio=True,camera='CanonEosR3',audio='Microfone',foco_camera='Rodrigo',focos_audio=['Rodrigo','Marcos'],take=1,ignorar=False,audio_ruim=False)
    gravar_json(projeto/'.pm/inventario.json', {'itens':[item], 'premiere':False})
    return projeto,item


def test_take_transitivo_e_tolerancia():
    itens=[{'inicio':0,'duracao':10},{'inicio':30,'duracao':30},{'inicio':81,'duracao':2}]
    assert [i['take'] for i in midias.agrupar(itens)] == [1,1,2]


def test_rename_desfazer_preserva_conteudo(tmp_path):
    projeto,item=preparar(tmp_path)
    plano=midias.planejar(projeto,[item])
    assert plano['movimentos'][0]['depois']=='Midia/Take1_CameraCanonEosR3-Rodrigo_AudioMicrofone-Rodrigo-Marcos_MVI_123.MP4'
    midias.aplicar(projeto,plano['id'])
    assert not (projeto/item['arquivo']).exists()
    midias.desfazer(projeto,plano['id'])
    assert (projeto/item['arquivo']).read_bytes()==b'midia-de-teste'


def test_recusa_modificacao_e_traversal(tmp_path):
    projeto,item=preparar(tmp_path)
    plano=midias.planejar(projeto,[item])
    (projeto/item['arquivo']).write_bytes(b'alterado')
    with pytest.raises(ValueError): midias.aplicar(projeto,plano['id'])
    with pytest.raises(ValueError): midias.seguro(projeto,'../segredo.txt')
    with pytest.raises(ValueError): midias.seguro(projeto,'Midia/Proxies/video.mp4')


def test_recusa_foco_incompleto(tmp_path):
    projeto,item=preparar(tmp_path)
    item['focos_audio']=[]
    with pytest.raises(ValueError): midias.planejar(projeto,[item])
