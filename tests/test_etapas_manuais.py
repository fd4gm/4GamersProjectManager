from types import SimpleNamespace
import pytest
from app import midias, pipeline, biblioteca
from app.etapas_manuais import marcar
from app.transcricao import exigir_renomeado
from app.render import fonte
from app.rotas_projeto import Execucao


def test_reconhecer_renomeacao_sem_mover_midia(tmp_path):
    original=tmp_path/'take.mp4';original.write_bytes(b'original')
    marcar(tmp_path,'renomear',{'feito':True})
    exigir_renomeado(tmp_path)
    marcar(tmp_path,'renomear',{'feito':False})
    with pytest.raises(ValueError): exigir_renomeado(tmp_path)
    assert original.read_bytes()==b'original'


def test_cortes_existentes_alimentam_motion_e_reabertura_preserva(tmp_path):
    path=tmp_path/'CorteAuto';path.mkdir();(path/'corte.mp4').write_bytes(b'mp4')
    marcar(tmp_path,'cortes',{'feito':True,'arquivos':['CorteAuto/corte.mp4']})
    assert pipeline.completo(tmp_path,'cortes','feito')
    assert fonte(tmp_path,'cortes')==path/'corte.mp4'
    marcar(tmp_path,'cortes',{'feito':False,'arquivos':['CorteAuto/corte.mp4']})
    assert not pipeline.completo(tmp_path,'cortes','pendente')
    assert (path/'corte.mp4').exists()
    (path/'corte.mp4').unlink()
    assert not pipeline.completo(tmp_path,'cortes','feito')
    marcar(tmp_path,'cortes',{'feito':False,'arquivos':['CorteAuto/corte.mp4']})
    assert midias.ler(tmp_path/'.pm/estado.json')['etapas']['cortes']['status']=='pendente'


def test_marcacao_rejeita_arquivo_inexistente_ou_externo(tmp_path):
    with pytest.raises(ValueError):marcar(tmp_path,'cortes',{'feito':True})
    with pytest.raises(ValueError):marcar(tmp_path,'cortes',{'feito':True,'arquivos':['../fora.mp4']})
    assert not (tmp_path/'.pm/estado.json').exists()


def test_referencias_multiplas_persistem_subset(tmp_path):
    root=tmp_path/'biblioteca';project=tmp_path/'projeto';project.mkdir()
    for nome in ('Referencia_A','Referencia_B','Referencia_C'):
        (root/'Videos/Referencias_ClaudeMotion'/nome).mkdir(parents=True)
    cfg=SimpleNamespace(biblioteca=str(root),projetos=str(tmp_path))
    value=biblioteca.referencia(project,cfg,'QuemSouEu',['Referencia_A','Referencia_B'])
    assert value['nome'] in ('Referencia_A','Referencia_B')
    assert biblioteca.referencia(project,cfg,'QuemSouEu')['nome']==value['nome']
    with pytest.raises(ValueError):biblioteca.referencia(project,cfg,'QuemSouEu',['../fora'])


def test_informacoes_tem_limite_e_transcricao_manual_pula(tmp_path):
    assert Execucao(informacoes_adicionais='Preserve a abertura').informacoes_adicionais=='Preserve a abertura'
    with pytest.raises(ValueError):Execucao(informacoes_adicionais='x'*6001)
    marcar(tmp_path,'transcrever',{'feito':True})
    assert pipeline.completo(tmp_path,'transcrever','feito')


def test_pipeline_formato_confirmado_transcreve_dentro_dos_cortes(tmp_path,monkeypatch):
    import asyncio
    from app.estado import gravar_json
    marcar(tmp_path,'renomear',{'feito':True})
    gravar_json(tmp_path/'.pm/formato.json',{'formato':'QuemSouEu','confirmado':True})
    monkeypatch.setattr(pipeline,'regra',lambda *a:{'etapas':['transcrever','cortes']})
    calls=[]
    async def trans(*a):raise AssertionError('Não transcrever antes dos cortes')
    async def cortes(*a):calls.append('cortes')
    asyncio.run(pipeline.executar(tmp_path,None,lambda _:None,None,executores={'transcrever':trans,'cortes':cortes}))
    assert calls==['cortes']


def test_prompt_recebe_informacoes_e_etapas_sem_rodar_ia(tmp_path,monkeypatch):
    import asyncio
    from app import producao
    from app.estado import gravar_json
    marcar(tmp_path,'renomear',{'feito':True})
    gravar_json(tmp_path/'.pm/formato.json',{'formato':'QuemSouEu','confirmado':True})
    (tmp_path/'corte.mp4').write_bytes(b'mp4');(tmp_path/'corte.xml').write_text('<xml/>')
    async def fake(projeto, prompt, *args, **kwargs):
        assert 'Preserve a abertura' in prompt
        assert 'etapas_concluidas_manualmente' in prompt
        assert 'renomear' in prompt
        return SimpleNamespace(status='feito',resposta='{"arquivos":["corte.mp4","corte.xml"]}',session_id='teste',log=tmp_path/'log')
    monkeypatch.setattr(producao,'rodar_job_claude',fake)
    cfg=SimpleNamespace(projetos=str(tmp_path),biblioteca='',ferramentas='')
    asyncio.run(producao.editar(tmp_path,cfg,'cortes',lambda _:None,{'informacoes_adicionais':'Preserve a abertura'}))
