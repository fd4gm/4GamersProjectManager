"""Trecho real de 60 s, só em cópia dentro do projeto Teste."""
import asyncio
from pathlib import Path
import shutil
import tempfile
from app import midias
from app.transcricao import transcrever


async def main():
    root = Path.home() / 'Nextcloud/4Gamers/Midias/Projetos'
    base = root / '26-11-26_Teste/.pm/validacoes'
    base.mkdir(parents=True, exist_ok=True)
    pasta = Path(tempfile.mkdtemp(prefix='fase4_', dir=base))
    (pasta / 'Midia').mkdir()
    original = root / '26-11-25_Ads/Midia/Take3_AudioMicrofone-Rodrigo_Nova Gravação 546.m4a'
    shutil.copy2(original, pasta / 'Midia/Nova Gravação 546.m4a')
    value = await midias.inventariar(pasta)
    for item in value['itens']:
        item['focos_audio'] = ['Rodrigo']
    plano = midias.planejar(pasta, value['itens'])
    midias.aplicar(pasta, plano['id'])
    print('Projeto de validação:', pasta, flush=True)
    await transcrever(pasta, root / '_ferramentas', print, limite=60)


if __name__ == '__main__':
    asyncio.run(main())
