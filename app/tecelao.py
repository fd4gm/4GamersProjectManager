from app import midias,producao,pipeline
from app.transcricao import transcrever

async def executar(projeto,cfg,log,thumb_handler):
    estado=midias.ler(projeto/'.pm/estado.json',{}).get('etapas',{})
    if estado.get('renomear',{}).get('status')!='feito':
        inv=await midias.inventariar(projeto)
        if not inv['itens']:raise ValueError('Nenhuma mídia bruta disponível para organizar.')
        for item in inv['itens']:
            if item['video']:
                item['camera']=item['camera'] or 'Desconhecida'
                item['foco_camera']=item['foco_camera'] or 'Participantes'
            if item['tem_audio']:item['focos_audio']=item['focos_audio'] or ['Participantes']
        plano=midias.planejar(projeto,inv['itens'])
        midias.aplicar(projeto,plano['id']);log('Organização automática concluída com log de desfazer.')
    formato=midias.ler(projeto/'.pm/formato.json',{})
    if not formato.get('confirmado'):
        if not midias.ler(projeto/'.pm/transcricao.json',{}).get('takes'):await transcrever(projeto,cfg.ferramentas,log)
        result=await producao.identificar(projeto,cfg,log)
        if result.get('confianca',0)<0.85:
            log({'evento':'aguardando_confirmacao','mensagem':'Formato com confiança baixa; confira antes de editar.'});return
        producao.confirmar_formato(projeto,cfg,result['formato'])
    await pipeline.executar(projeto,cfg,log,thumb_handler)
