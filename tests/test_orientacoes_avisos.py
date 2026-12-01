import asyncio
import pytest
from app.jobs import Jobs
from app.permissoes_claude import criar_hook


def test_orientacao_entregue_uma_vez_mesmo_job(tmp_path):
    jobs=Jobs(tmp_path/'jobs.db');jobs.preparar()
    job=jobs.criar('producao',{'nome':'teste'})
    jobs.atualizar(job['id'],'rodando',10,'Iniciou')
    with pytest.raises(ValueError):jobs.orientar(job['id'],'direita')
    jobs.sessoes.add(job['id'])
    jobs.orientar(job['id'],'Rodrigo à direita')
    hook=criar_hook(tmp_path,lambda:jobs.receber_orientacoes(job['id']))
    value=asyncio.run(hook({'tool_name':'Read','tool_input':{}},None,None))
    assert 'Rodrigo à direita' in value['hookSpecificOutput']['additionalContext']
    assert asyncio.run(hook({'tool_name':'Read','tool_input':{}},None,None))=={}
    assert jobs.obter(job['id'])['orientacoes'][0]['status']=='entregue'
    assert len(jobs.listar())==1


def test_negacao_nao_consumiu_orientacao_e_fim_nao_promete_entrega(tmp_path):
    jobs=Jobs(tmp_path/'jobs.db');jobs.preparar();job=jobs.criar('producao')
    jobs.atualizar(job['id'],'rodando',10,'Iniciou');jobs.sessoes.add(job['id'])
    jobs.orientar(job['id'],'Detalhe')
    hook=criar_hook(tmp_path,lambda:jobs.receber_orientacoes(job['id']))
    denied=asyncio.run(hook({'tool_name':'Bash','tool_input':{'command':'del arquivo'}},None,None))
    assert denied['hookSpecificOutput']['permissionDecision']=='deny'
    assert jobs.obter(job['id'])['orientacoes'][0]['status']=='pendente'
    jobs.encerrar_orientacoes(job['id'])
    assert jobs.obter(job['id'])['orientacoes'][0]['status']=='nao_entregue'
    with pytest.raises(ValueError):jobs.orientar(job['id'],'tarde')


def test_avisos_confirmacao_nao_vira_concluido(tmp_path):
    jobs=Jobs(tmp_path/'jobs.db');jobs.preparar();j=jobs.criar('pipeline')
    jobs.atualizar(j['id'],'rodando',10,'Iniciou')
    jobs.registrar_log(j['id'],{'evento':'etapa','status':'concluída','mensagem':'cortes'})
    jobs.registrar_log(j['id'],{'evento':'aguardando_confirmacao','mensagem':'Confirme formato'})
    assert not jobs.atualizar(j['id'],'feito',100,'Concluído')
    assert jobs.obter(j['id'])['status']=='aguardando_confirmacao'
    avisos=jobs.notificacoes(0)
    assert len(avisos['itens'])==2
    assert avisos['itens'][-1]['titulo']=='Confirmação necessária'
    assert jobs.notificacoes(avisos['cursor'])['itens']==[]
    assert jobs.notificacoes()['itens']==[]


def test_reinicio_nao_deixa_orientacao_pendente(tmp_path):
    jobs=Jobs(tmp_path/'jobs.db');jobs.preparar();job=jobs.criar('producao')
    jobs.atualizar(job['id'],'rodando',10,'Iniciou');jobs.sessoes.add(job['id'])
    jobs.orientar(job['id'],'Detalhe')
    restarted=Jobs(jobs.path);restarted.preparar()
    assert restarted.obter(job['id'])['orientacoes'][0]['status']=='nao_entregue'
    assert not restarted.obter(job['id'])['aceita_orientacao']


def test_bridge_entrega_post_tool_e_limpa_sessao(tmp_path,monkeypatch):
    from app import claude_bridge
    from app.orientacoes import execucao_atual
    jobs=Jobs(tmp_path/'jobs.db');jobs.preparar();job=jobs.criar('producao')
    jobs.atualizar(job['id'],'rodando',10,'Iniciou')
    monkeypatch.setattr(claude_bridge.shutil,'which',lambda _: 'claude')
    async def query(**kwargs):
        assert jobs.obter(job['id'])['aceita_orientacao']
        jobs.orientar(job['id'],'Rodrigo direita')
        hook=kwargs['options'].hooks['PostToolUse'][0].hooks[0]
        result=await hook({},None,None)
        assert 'Rodrigo direita' in result['hookSpecificOutput']['additionalContext']
        yield 'teste'
        raise RuntimeError('falha simulada')
    monkeypatch.setattr(claude_bridge,'query',query)
    token=execucao_atual.set((jobs,job['id']))
    try:
        result=asyncio.run(claude_bridge.rodar_job_claude(tmp_path,'teste',[],local=True))
    finally:
        execucao_atual.reset(token)
    assert result.status=='erro'
    assert not jobs.obter(job['id'])['aceita_orientacao']
    assert jobs.obter(job['id'])['orientacoes'][0]['status']=='entregue'
