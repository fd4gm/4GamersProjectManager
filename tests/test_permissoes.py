from app.permissoes_claude import restricao


def test_bloqueia_escrita_externa_e_midia(tmp_path):
    assert restricao(tmp_path,'Write',{'file_path':str(tmp_path.parent/'fora.py')})
    assert restricao(tmp_path,'Edit',{'file_path':str(tmp_path/'Midia/a.mp4')})
    assert not restricao(tmp_path,'Write',{'file_path':str(tmp_path/'CorteAuto/plano.json')})


def test_comandos_combinados_e_login_bloqueados(tmp_path):
    assert restricao(tmp_path,'Bash',{'command':'cd /tmp; python script.py'})
    assert restricao(tmp_path,'Bash',{'command':'python -c "print(1)"'})
