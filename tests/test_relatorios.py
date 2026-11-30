import asyncio
import sys
from app.config import ConfigStore, Configuracao
from app.relatorios import Relatorios, periodo, diagnostico
from app.processos import executar
import pytest


def test_periodo():
    assert periodo('2024-02') == ('2024-02-01', '2024-02-29')
    with pytest.raises(ValueError):
        periodo('2026-13')


def test_erro_token_temporario(tmp_path):
    fake = tmp_path / 'token.txt'
    fake.write_text('fake')
    result = asyncio.run(executar([sys.executable, '-c', "import sys; print('OAuthException code 190 token inválido', file=sys.stderr); sys.exit(3)"]))
    assert result['codigo'] == 3
    assert 'OAuthException' in result['stderr']
    assert 'Graph API Explorer' in diagnostico('instagram', result['stderr'])
    assert fake.read_text() == 'fake'


def test_tres_exportadores_isolados(tmp_path):
    from app.relatorios import REDES
    for rede in REDES:
        script = tmp_path / 'tools' / rede / 'exportar.py'
        script.parent.mkdir(parents=True)
        script.write_text("from pathlib import Path\ndef gerar(inicio, fim):\n SAIDA.mkdir(parents=True,exist_ok=True)\n p=SAIDA/'fake.xlsx'\n p.write_bytes(b'teste')\n print('Planilha: '+str(p))\n", encoding='utf-8')
    config = ConfigStore(tmp_path / 'config.json')
    config.salvar(Configuracao(projetos=str(tmp_path), ferramentas=str(tmp_path/'tools'), biblioteca=str(tmp_path), relatorios=str(tmp_path/'reports')))
    rel = Relatorios(config, tmp_path/'data')
    value = rel.criar('2026-11')
    asyncio.run(rel.gerar({'id':value['id']}, lambda _: None))
    assert all(r['status']=='feito' and r['arquivo'] for r in rel.ler(value['id'])['redes'].values())
