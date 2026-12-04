from app import midias,producao,pipeline
from app.transcricao import transcrever

async def executar(projeto,cfg,log,thumb_handler,jobs=None):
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
        if estado.get('transcrever',{}).get('status')!='feito' or not midias.ler(projeto/'.pm/transcricao.json',{}).get('takes'):
            if cfg.motor_producao=='editio':
                from app.editio import executar as etapa_editio
                await etapa_editio(projeto,cfg,'transcrever',log)
            else:await transcrever(projeto,cfg.ferramentas,log)
        result=await producao.identificar(projeto,cfg,log)
        if result.get('confianca',0)<0.85:
            log({'evento':'aguardando_confirmacao','mensagem':'Formato com confiança baixa; confira antes de editar.'});return
        producao.confirmar_formato(projeto,cfg,result['formato'])
    if '_Entrada-' in projeto.name:
        from datetime import date
        from app import projetos
        from app.estado import gravar_json
        chave=midias.ler(projeto/'.pm/formato.json',{})['formato']
        nome=projetos.sugerir(str(projeto.parent),date.today(),chave)
        target=projeto.parent/nome
        if target.exists():
            from uuid import uuid4
            target=projeto.parent/(nome+'-'+uuid4().hex[:6])
        anterior=projeto.name;projeto.rename(target);projeto=target
        estado=midias.ler(projeto/'.pm/estado.json',{});estado['projeto']=target.name;gravar_json(projeto/'.pm/estado.json',estado)
        if jobs:jobs.renomear_projeto(anterior,target.name,target)
        log('Projeto identificado e nomeado: '+target.name)
    await pipeline.executar(projeto,cfg,log,thumb_handler)
