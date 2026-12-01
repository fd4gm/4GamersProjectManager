from app.biblioteca import thumbnail_modelo


def test_thumbnail_local_prioriza_nome_e_nao_le_modelo(tmp_path):
    pasta = tmp_path / 'Modelos' / 'GPU'
    pasta.mkdir(parents=True)
    (pasta / 'thumb.jpg').write_bytes(b'preview')
    assert thumbnail_modelo(tmp_path, 'Modelos/GPU/gpu.glb') == 'Modelos/GPU/thumb.jpg'
    (pasta / 'gpu.png').write_bytes(b'preview especifica')
    assert thumbnail_modelo(tmp_path, 'Modelos/GPU/gpu.glb') == 'Modelos/GPU/gpu.png'


def test_thumbnail_ausente_e_fora_da_biblioteca(tmp_path):
    root = tmp_path / 'biblioteca'
    root.mkdir()
    (tmp_path / 'thumb.jpg').write_bytes(b'fora')
    assert thumbnail_modelo(root, '../modelo.glb') is None
    assert thumbnail_modelo(root, 'modelo.glb') is None
