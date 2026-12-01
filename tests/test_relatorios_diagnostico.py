from app.relatorios import diagnostico


def test_permissao_negada_nao_vira_token_expirado():
    erro = "File \"yt_core.py\", line 44, in credenciais\n    TOKEN.write_text(...)\nPermissionError: [Errno 13] Permission denied: 'token.json'"
    assert 'permissão negada' in diagnostico('youtube', erro)


def test_token_vencido_continua_indicando_login():
    assert 'login.py' in diagnostico('youtube', "google.auth.exceptions.RefreshError: ('invalid_grant: Token has been expired or revoked.')")
    assert '29/01/2027' in diagnostico('instagram', 'OAuthException code 190')
