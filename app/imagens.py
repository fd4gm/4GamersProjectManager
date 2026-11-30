"""Importação semiautomática: nunca gera imagens nem altera o download original."""
import asyncio
import base64
from io import BytesIO
from pathlib import Path
import re
import time
from PIL import Image
from app import processos,midias
from app.render import proximo,fonte
from app.estado import gravar_json

CHATGPT='https://chatgpt.com/g/g-p-6b09eae1b7c08191aaedfdf3dfd61d3f/project'
PROMPT='No projeto Claude, aba Work: remova o fundo e entregue PNG transparente em alta qualidade. Preserve exatamente rosto, expressão, feições e proporções da pessoa do frame. Não invente ou deforme características. Mantenha braços e mãos completos.'

def importar(projeto,conteudo,cfg,convidado=''):
    if len(conteudo)>40_000_000: raise ValueError('PNG excede 40 MB.')
    data=base64.b64decode(conteudo,validate=True)
    im=Image.open(BytesIO(data)); im.verify()
    if im.format!='PNG': raise ValueError('Importe um PNG válido.')
    if convidado and not re.fullmatch('[A-Za-z][A-Za-z0-9]{0,39}',convidado): raise ValueError('Nome do convidado sem acentos ou espaços.')
    path=proximo(projeto/'Inserts/IA',convidado or 'Imagem','.png')
    with path.open('xb') as f:f.write(data)
    if convidado:
        guest=proximo(Path(cfg.biblioteca)/'Imagens/ParaThumb/Convidados',convidado,'.png')
        with guest.open('xb') as f:f.write(data)
    value={'arquivo':path.relative_to(projeto).as_posix(),'revisao_identidade':True}
    gravar_json(projeto/'.pm/imagem_importada.json',value)
    return value

async def aguardar(projeto,cfg,pasta,log,timeout=300):
    root=Path(pasta).resolve()
    if not root.is_dir(): raise ValueError('Pasta de downloads inexistente.')
    antes={p.name for p in root.glob('*.png')}
    vistos={};inicio=time.monotonic()
    while time.monotonic()-inicio<timeout:
        for p in root.glob('*.png'):
            if p.name in antes:continue
            sig=(p.stat().st_size,p.stat().st_mtime_ns)
            old=vistos.get(p.name)
            if old and old[0]==sig and time.monotonic()-old[1]>=30:
                result=importar(projeto,base64.b64encode(p.read_bytes()).decode(),cfg)
                log(result);return result
            if not old or old[0]!=sig: vistos[p.name]=(sig,time.monotonic())
        await asyncio.sleep(2)
    raise ValueError('Nenhum PNG novo e estável chegou em 5 minutos. Importe manualmente ou tente novamente.')

async def frame(projeto,segundos):
    if not 0<=segundos<=100000:raise ValueError('Tempo inválido.')
    out=proximo(projeto/'Inserts/Thumbs','Convidado_frame','.png')
    r=await processos.executar(['ffmpeg','-v','error','-n','-ss',str(segundos),'-i',fonte(projeto,'render'),'-frames:v','1',out])
    if r['codigo'] or not out.exists():raise ValueError('Não foi possível extrair esse frame.')
    return {'arquivo':out.relative_to(projeto).as_posix(),'prompt':PROMPT,'url':CHATGPT}
