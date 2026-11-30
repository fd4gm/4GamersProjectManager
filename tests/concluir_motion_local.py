import asyncio
from pathlib import Path
import sys
from app import processos,midias,render
from app.config import detectar
from app.estado import gravar_json

async def main():
    cfg=detectar();p=Path(cfg.projetos)/'26-11-26_Teste/.pm/validacoes/fase6_piemor04/26-11-26_Ads'
    scripts=p/'ClaudeMotion/Ads_teste/scripts'
    for args in [('04_render.py','compor','v1'),('05_mixar.py','v1'),('06_validar.py','v1')]:
        r=await processos.executar([sys.executable,scripts/args[0],*args[1:]],cwd=p)
        print(r,flush=True)
        if r['codigo']:raise ValueError(r['stderr'])
    arq='ClaudeMotion/Ads_teste/saida/Ads_teste_Motion_v1.mp4'
    if not (p/arq).is_file():raise ValueError('MP4 ausente')
    gravar_json(p/'.pm/motion.json',{'arquivos':[arq],'observacoes':'Composição/mix/validação concluídos diretamente após interrupção da sessão SDK. Teste parcial de 60 s.'})
    midias.estado(p,'motion','feito')
    print(await render.renderizar(p,print),flush=True)

if __name__=='__main__':asyncio.run(main())
