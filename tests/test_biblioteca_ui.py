import asyncio
from app import biblioteca
from app.jobs import Jobs
from app.estado import gravar_json


def test_imagens_nao_recebem_generos_musicais(tmp_path):
    for arquivo in ['Imagens/logo_rockstar.png','Imagens/metal_liquido.png']:
        m=biblioteca.metadados(arquivo)
        assert m['generos']==[] and m['vibes']==[]
    assert 'Marcas' in biblioteca.metadados('Imagens/logo_rockstar.png')['temas']
    assert 'Hardware' in biblioteca.metadados('Imagens/metal liquido.png')['temas']
    gravar_json(tmp_path/'_indice.json',{'itens':[{'arquivo':'Imagens/logo_rockstar.png','tipo':'imagem','generos':['rock'],'vibes':['mistério']}]})
    assert biblioteca.ler(tmp_path)['itens'][0]['generos']==[]


def test_progresso_nao_zera_com_logs(tmp_path):
    jobs=Jobs(tmp_path/'jobs.db');jobs.preparar();j=jobs.criar('biblioteca')
    jobs.registrar_log(j['id'],{'evento':'progresso','percentual':73,'mensagem':'140/186 classificados'})
    jobs.registrar_log(j['id'],'Nova mensagem do SDK')
    jobs.registrar_log(j['id'],{'evento':'progresso','percentual':20,'mensagem':'Evento atrasado'})
    assert jobs.obter(j['id'])['progresso']==73
    assert jobs.logs(j['id'])[-1]['mensagem']=='Evento atrasado'
