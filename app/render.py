"""Render final explícito e versionado; nunca sobrescreve export anterior."""
from pathlib import Path
from app import midias, processos
from app.estado import gravar_json

def proximo(root,stem,ext):
    root.mkdir(parents=True,exist_ok=True)
    n=1
    while (root/f'{stem}_v{n}{ext}').exists(): n+=1
    return root/f'{stem}_v{n}{ext}'

def fonte(projeto,etapa):
    arquivos=midias.ler(projeto/f'.pm/{etapa}.json',{}).get('arquivos',[])
    for nome in arquivos:
        path=(projeto/nome).resolve()
        if path.is_relative_to(projeto.resolve()) and path.is_file() and path.suffix.lower()=='.mp4': return path
    raise ValueError(f'Nenhum MP4 validado na etapa {etapa}.')

async def renderizar(projeto,log):
    source=fonte(projeto,'motion')
    target=proximo(projeto/'Exports',projeto.name+'_Final','.mp4')
    midias.estado(projeto,'render','rodando')
    try:
        result=await processos.executar(['ffmpeg','-nostdin','-n','-hwaccel','cuda','-i',source,'-map','0:v:0','-map','0:a?',
            '-c:v','h264_nvenc','-preset','p5','-cq','19','-c:a','aac','-b:a','192k','-movflags','+faststart',target])
        log(result)
        if result['codigo'] or not target.is_file(): raise ValueError('Render NVENC falhou: '+result['stderr'][-3000:])
        value={'arquivos':[target.relative_to(projeto).as_posix()],'fonte':str(source),'final':True}
        gravar_json(projeto/'.pm/render.json',value)
        midias.estado(projeto,'render','feito')
        return value
    except BaseException as exc:
        midias.estado(projeto,'render','erro',erro=str(exc) or 'Cancelado')
        raise
