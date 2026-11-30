"""Validação explícita com cópias; não roda no pytest automático."""
import asyncio
from pathlib import Path
import shutil
import tempfile
from app import midias


async def main():
    root = Path.home() / 'Nextcloud/4Gamers/Midias/Projetos'
    base = root / '26-11-26_Teste/.pm/validacoes'
    base.mkdir(parents=True, exist_ok=True)
    pasta = Path(tempfile.mkdtemp(prefix='fase3_', dir=base))
    (pasta / 'Midia').mkdir()
    original = root / '26-11-25_Ads/Midia/Take3_AudioMicrofone-Rodrigo_Nova Gravação 546.m4a'
    copia = pasta / 'Midia/Nova Gravação 546.m4a'
    shutil.copy2(original, copia)
    value = await midias.inventariar(pasta)
    for item in value['itens']:
        item['focos_audio'] = ['Rodrigo']
    plano = midias.planejar(pasta, value['itens'])
    midias.aplicar(pasta, plano['id'])
    midias.desfazer(pasta, plano['id'])
    assert copia.read_bytes() == original.read_bytes()
    print('Cópia real: ffprobe, prévia, aplicação e desfazer OK:', pasta)
    print('Duração:', value['itens'][0]['duracao'])


if __name__ == '__main__':
    asyncio.run(main())
