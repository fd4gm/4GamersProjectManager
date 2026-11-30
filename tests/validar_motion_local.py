"""Validação Ads curta em cópia; sem tocar no original."""
import asyncio
from pathlib import Path
import shutil
import tempfile
from app import producao,midias,processos,render
from app.config import detectar
from app.estado import gravar_json

async def main():
    cfg=detectar(); root=Path(cfg.projetos)
    p=Path(tempfile.mkdtemp(prefix='fase6_',dir=root/'26-11-26_Teste/.pm/validacoes'))/'26-11-26_Ads'
    (p/'Midia').mkdir(parents=True)
    src=root/'26-11-25_Ads/Midia/Take3_CameraCanonEosR3-Rodrigo_AudioCamera-Geral_MVI_2914.MP4'
    copia=p/'Midia/Fonte.mp4'; shutil.copy2(src,copia)
    clip=p/'CorteAuto/Ads_teste.mp4'; clip.parent.mkdir()
    r=await processos.executar(['ffmpeg','-v','error','-n','-hwaccel','cuda','-i',copia,'-t','60','-vf','scale=1280:-2','-c:v','h264_nvenc','-c:a','aac',clip])
    if r['codigo']: raise RuntimeError(r['stderr'])
    midias.estado(p,'renomear','feito')
    producao.confirmar_formato(p,cfg,'Ads')
    gravar_json(p/'.pm/cortes.json',{'arquivos':[clip.relative_to(p).as_posix()]})
    print('PROJETO',p,flush=True)
    await producao.editar(p,cfg,'motion',print,{'limite_teste':60,'nota':'Trecho de teste Ads de 60 s. Não usar outra mídia de projetos. Não pedir confirmação; registre limitações.'})
    print(await render.renderizar(p,print),flush=True)

if __name__=='__main__': asyncio.run(main())
