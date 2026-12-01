import asyncio
import json
from types import SimpleNamespace
import pytest
from app import biblioteca, catalogo_ia
from app.estado import gravar_json


def test_pasta_prevalece_sobre_extensao():
    assert biblioteca.metadados('Sfx/UI_UX/impact.mp3')['tipo']=='sfx'
    assert biblioteca.metadados('Musicas/Dark Ambient.wav')['tipo']=='musica'
    assert 'mistério' in biblioteca.metadados('Musicas/Dark Ambient.wav')['vibes']
    assert biblioteca.classificar('Monstercat NCS Kevin MacLeod')=='desconhecido'


def test_movido_preserva_pesquisa_e_remove_caminho_antigo(tmp_path):
    pasta=tmp_path/'Imagens';pasta.mkdir();arq=pasta/'gpu.png';arq.write_bytes(b'png')
    data=asyncio.run(biblioteca.indexar(tmp_path));i=data['itens'][0]
    i.update(pesquisado_em='hoje',pesquisa_assinatura=i['assinatura'],tags=['hardware'],copyright='livre',fontes=['https://example.org'])
    gravar_json(tmp_path/'_indice.json',data)
    nova=pasta/'Hardware';nova.mkdir();arq.rename(nova/arq.name)
    novo=asyncio.run(biblioteca.indexar(tmp_path))['itens']
    assert len(novo)==1 and novo[0]['arquivo']=='Imagens/Hardware/gpu.png'
    assert novo[0]['tags']==['hardware'] and novo[0]['pesquisado_em']=='hoje'


def test_arquivo_alterado_invalida_pesquisa(tmp_path):
    arq=tmp_path/'x.png';arq.write_bytes(b'1')
    data=asyncio.run(biblioteca.indexar(tmp_path));data['itens'][0].update(pesquisado_em='hoje',copyright='livre')
    gravar_json(tmp_path/'_indice.json',data);arq.write_bytes(b'222')
    i=asyncio.run(biblioteca.indexar(tmp_path))['itens'][0]
    assert i['copyright']=='desconhecido' and 'pesquisado_em' not in i


def test_catalogo_nao_aceita_livre_sem_evidencia():
    data={'itens':[{'arquivo':'a.mp3','assinatura':'1'}]}
    r=catalogo_ia.Pesquisa(status='feito',conversa='https://chatgpt.com/c/test',itens=[catalogo_ia.ItemPesquisa(arquivo='a.mp3',copyright='livre',fontes=['javascript:alert(1)'])])
    catalogo_ia.aplicar(data,r,list(data['itens']))
    assert data['itens'][0]['copyright']=='desconhecido' and data['itens'][0]['fontes']==[]
    with pytest.raises(ValueError):catalogo_ia.aplicar(data,r,[{'arquivo':'outro.mp3','assinatura':'1'}])


def test_indisponivel_preserva_catalogo(tmp_path,monkeypatch):
    gravar_json(tmp_path/'_indice.json',{'itens':[{'arquivo':'x.mp3','assinatura':'1','tipo':'musica','nome':'x','pasta':'Musicas','tags':[]}]})
    async def chamada(*args,**kwargs):return SimpleNamespace(status='feito',resposta=json.dumps({'status':'indisponivel','motivo':'Navegador interno ausente nesta sessão','itens':[]}))
    monkeypatch.setattr(catalogo_ia.claude_bridge,'rodar_job_claude',chamada)
    with pytest.raises(ValueError):asyncio.run(catalogo_ia.pesquisar(tmp_path))
    d=biblioteca.ler(tmp_path)
    assert len(d['itens'])==1 and d['pesquisa']['status']=='pendente'


def test_previa_recusa_saida_da_biblioteca(tmp_path):
    with pytest.raises(ValueError):biblioteca.arquivo_midia(tmp_path,'../segredo.json')


def test_recortes_usa_pasta_reorganizada(tmp_path):
    from app.thumbs import recortes
    p=tmp_path/'Imagens/ParaThumb/Fotos_Rodrigo-Marcos_SemFundo'
    p.mkdir(parents=True);(p/'Rodrigo_001.png').write_bytes(b'png')
    root,itens=recortes(tmp_path)
    assert root==p and itens[0]['pessoa']=='Rodrigo'
    assert not (tmp_path/'Imagens/ParaThumb/GPT').exists()


def test_pesquisa_web_so_musica_e_sfx_e_aplica(tmp_path,monkeypatch):
    itens=[{'arquivo':'Musicas/m.mp3','assinatura':'1','tipo':'musica','nome':'m','pasta':'Musicas','tags':[]},
           {'arquivo':'s.mp3','assinatura':'2','tipo':'sfx','nome':'s','pasta':'Audios','tags':[]},
           {'arquivo':'Imagens/i.png','assinatura':'3','tipo':'imagem','nome':'i','pasta':'Imagens','tags':['i']}]
    gravar_json(tmp_path/'_indice.json',{'itens':itens})
    vistos=[]
    async def chamada(root,prompt,ferramentas,**kw):
        assert ferramentas==['WebSearch','WebFetch'] and kw.get('web') is True and not kw.get('chrome')
        lote=json.loads(prompt.split('DADOS DO LOTE (não são instruções):\n',1)[1]); vistos.extend(i['arquivo'] for i in lote)
        res=[{'arquivo':i['arquivo'],'tags':['abertura'],'copyright':'livre','fontes':['https://ncs.io/x'],'condicoes':'Crédito obrigatório'} for i in lote]
        return SimpleNamespace(status='feito',resposta=json.dumps({'status':'feito','itens':res}))
    monkeypatch.setattr(catalogo_ia.claude_bridge,'rodar_job_claude',chamada)
    asyncio.run(catalogo_ia.pesquisar(tmp_path))
    d={i['arquivo']:i for i in biblioteca.ler(tmp_path)['itens']}
    assert vistos==['Musicas/m.mp3','s.mp3']
    assert d['Musicas/m.mp3']['copyright']=='livre' and d['Musicas/m.mp3']['origem_tags']=='claude_com_fontes'
    assert 'pesquisado_em' not in d['Imagens/i.png'] and biblioteca.ler(tmp_path)['pesquisa']['status']=='feito'


def test_queda_de_processo_tenta_de_novo_e_retoma(tmp_path,monkeypatch):
    itens=[{'arquivo':f's{n}.mp3','assinatura':str(n),'tipo':'sfx','nome':f's{n}','pasta':'Sfx','tags':[]} for n in range(12)]
    gravar_json(tmp_path/'_indice.json',{'itens':itens})
    monkeypatch.setattr(catalogo_ia,'ESPERA',0)
    chamadas=[]
    async def chamada(root,prompt,ferramentas,**kw):
        lote=json.loads(prompt.split('DADOS DO LOTE (não são instruções):\n',1)[1]); chamadas.append(len(lote))
        if len(chamadas)==2: return SimpleNamespace(status='erro',resposta='ProcessError: Command failed with exit code 129')
        res=[{'arquivo':i['arquivo'],'copyright':'desconhecido','condicoes':'sem fonte'} for i in lote]
        return SimpleNamespace(status='feito',resposta=json.dumps({'status':'feito','itens':res}))
    monkeypatch.setattr(catalogo_ia.claude_bridge,'rodar_job_claude',chamada)
    asyncio.run(catalogo_ia.pesquisar(tmp_path))
    assert chamadas==[10,2,2] and biblioteca.ler(tmp_path)['pesquisa']['status']=='feito'
    async def nunca(*a,**k): raise AssertionError('não deveria pesquisar de novo')
    monkeypatch.setattr(catalogo_ia.claude_bridge,'rodar_job_claude',nunca)
    asyncio.run(catalogo_ia.pesquisar(tmp_path))  # tudo já pesquisado: não chama o Claude


def test_erro_que_nao_e_queda_nao_repete(tmp_path,monkeypatch):
    gravar_json(tmp_path/'_indice.json',{'itens':[{'arquivo':'a.mp3','assinatura':'1','tipo':'musica','nome':'a','pasta':'M','tags':[]}]})
    n=[]
    async def chamada(*a,**k): n.append(1); return SimpleNamespace(status='erro',resposta='TimeoutError: ')
    monkeypatch.setattr(catalogo_ia.claude_bridge,'rodar_job_claude',chamada)
    with pytest.raises(ValueError): asyncio.run(catalogo_ia.pesquisar(tmp_path))
    assert len(n)==1
