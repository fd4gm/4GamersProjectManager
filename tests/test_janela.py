from app.janela import icone
from PIL import Image


def test_icone_windows(tmp_path):
    path = icone(tmp_path)
    with Image.open(path) as image:
        assert image.format == 'ICO'
        assert image.width > 0


def test_launcher_separa_janela_servidor():
    from app.janela import ROOT
    text = (ROOT / 'scripts/iniciar.ps1').read_text(encoding='utf-8-sig')
    assert "'app.janela'" in text
    assert "'app.main:app'" in text
    assert 'Stop-Process' not in text
