"""Validação curta do Claude em cópias, nunca no projeto original."""
import asyncio
import json
from pathlib import Path
import shutil
import tempfile
from app import midias, producao
from app.config import detectar
from app.estado import gravar_json
from app.processos import executar


async def main():
    cfg = detectar()
    root = Path(cfg.projetos)
    base = root / '26-11-26_Teste/.pm/validacoes'
    pasta = Path(tempfile.mkdtemp(prefix='fase5_', dir=base)) / '26-11-26_QuemSouEu'
    (pasta/'Midia').mkdir(parents=True)
    source = root/'26-10-29_QuemSouEu'
    data = midias.ler(source/'CorteAuto/Take1_transcricao.json')
    segs = data if isinstance(data,list) else data.get('segmentos',data.get('segments',[]))
    segs = [{'inicio':s.get('inicio',s.get('start',s.get('i',0))), 'fim':s.get('fim',s.get('end',s.get('f',0))), 'texto':s.get('texto',s.get('text',s.get('w','')))} for s in segs]
    gravar_json(pasta/'.pm/transcricao.json', {'takes':[{'segmentos':[s for s in segs if s['inicio']<180]}]})
    midias.estado(pasta,'renomear','feito')
    print('Projeto de teste:',pasta,flush=True)
    result = await producao.identificar(pasta,cfg,print)
    print('IDENTIFICACAO',json.dumps(result,ensure_ascii=False),flush=True)
    producao.confirmar_formato(pasta,cfg,'QuemSouEu')
    original=source/'Midia/Take2_Video2_CameraRuim_AudioRuim_Marcos_IMG_7508.MOV'
    copia=pasta/'.pm/fonte.MOV'
    shutil.copy2(original,copia)
    out=pasta/'Midia/Take1_CameraCelular-Marcos_AudioCelular-Geral_IMG_7508.mp4'
    result=await executar(['ffmpeg','-v','error','-n','-hwaccel','cuda','-i',copia,'-t','60','-c:v','h264_nvenc','-c:a','aac',out])
    if result['codigo']: raise RuntimeError(result['stderr'])
    await producao.editar(pasta,cfg,'cortes',print,{'limite_teste':60,'nota':'Só uma câmera no teste; nenhuma mídia externa pode ser usada. Não solicitar confirmações; preserve o material e registre limitações.'})


if __name__=='__main__':
    asyncio.run(main())
