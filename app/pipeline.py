"""Orquestração retomável: a fila global serializa processamento pesado."""
from pathlib import Path
from app import midias,formatos,producao,biblioteca,render,publicacao,agenda
from app.transcricao import exigir_renomeado,transcrever
from app.estado import gravar_json

ETAPAS=formatos.ETAPAS

def regra(projeto,cfg):
    chave=midias.ler(projeto/'.pm/formato.json',{}).get('formato')
    if not chave:
        chave=projeto.name.split('_',1)[-1].split('-',1)[0]
    value=formatos.regra(cfg.projetos,chave)
    if not value:raise ValueError('Selecione e confirme um formato para este projeto.')
    if any(e not in ETAPAS for e in value['etapas']):raise ValueError('A sequência contém uma etapa desconhecida; revise Configurações.')
    return value

def completo(projeto,etapa,status,automatico=False):
    if status!='feito':return False
    if etapa=='transcrever' and midias.ler(projeto/'.pm/estado.json',{}).get('etapas',{}).get(etapa,{}).get('manual'):
        return True
    arquivo={'transcrever':'transcricao','formato':'formato','cortes':'cortes','motion':'motion','render':'render','textos':'textos','thumbs':'thumbs','melhores_cortes':'melhores_cortes'}.get(etapa)
    if not arquivo:return True
    data=midias.ler(projeto/f'.pm/{arquivo}.json',{})
    if not data:return False
    if etapa=='formato':return data.get('confirmado',False)
    if etapa in ('textos','thumbs') and not data.get('aprovado') and not automatico:return False
    return all((projeto/a).resolve().is_relative_to(projeto.resolve()) and (projeto/a).is_file() for a in data.get('arquivos',[]))

async def executar(projeto,cfg,log,thumb_handler,um_passo=False,executores=None):
    exigir_renomeado(projeto)
    rules=regra(projeto,cfg)
    automatico=getattr(cfg,'motor_producao','legado')=='editio'
    if not rules['etapas']:
        log('Este formato apenas organiza arquivos.');return
    for etapa in rules['etapas']:
        status=midias.ler(projeto/'.pm/estado.json',{}).get('etapas',{}).get(etapa,{}).get('status')
        if status in ('aguardando_confirmacao','aguardando_resposta'):
            log({'evento':'aguardando_confirmacao','mensagem':'Aguardando confirmação/resposta: '+etapa});return
        if completo(projeto,etapa,status,automatico):continue
        if getattr(cfg,'motor_producao','legado')=='legado' and etapa=='transcrever' and 'cortes' in rules['etapas'] and midias.ler(projeto/'.pm/formato.json',{}).get('confirmado'):
            log('Formato confirmado: a transcrição será reutilizada ou feita dentro de Cortes, em CorteAuto.')
            continue
        if etapa not in ('transcrever','formato','biblioteca') and not midias.ler(projeto/'.pm/formato.json',{}).get('confirmado'):
            raise ValueError('Confirme o formato antes de continuar.')
        log('Executando etapa: '+etapa)
        midias.estado(projeto,etapa,'rodando')
        try:
            if executores and etapa in executores:await executores[etapa](projeto,cfg,log)
            elif getattr(cfg,'motor_producao','legado')=='editio' and etapa in ('transcrever','cortes','motion','render','thumbs','melhores_cortes'):
                from app.editio import executar as executar_editio
                await executar_editio(projeto,cfg,etapa,log)
            elif etapa=='transcrever':await transcrever(projeto,cfg.ferramentas,log)
            elif etapa=='formato':await producao.identificar(projeto,cfg,log)
            elif etapa in ('cortes','motion','melhores_cortes'):await producao.editar(projeto,cfg,etapa,log)
            elif etapa=='render':await render.renderizar(projeto,log)
            elif etapa=='biblioteca':
                if not (Path(cfg.biblioteca)/'_indice.json').exists():await biblioteca.indexar(cfg.biblioteca,log)
                gravar_json(projeto/'.pm/biblioteca.json',{'itens':biblioteca.permitidos(cfg.biblioteca,rules)})
                midias.estado(projeto,etapa,'feito')
            elif etapa=='textos':await publicacao.gerar(projeto,cfg,log)
            elif etapa=='thumbs':await thumb_handler({'nome':projeto.name,'caminho':str(projeto),'etapa':'thumbs'},log)
            elif etapa=='agendar':
                if automatico:
                    from app.despachante import entregar_video
                    ident=entregar_video(projeto,cfg)
                    log('Entrega ao revisor: '+str(ident or 'formato sem publicação'))
                    midias.estado(projeto,etapa,'feito')
                else:agenda.Agenda(cfg).preparar(projeto.name);midias.estado(projeto,etapa,'aguardando_confirmacao')
        except BaseException as exc:
            midias.estado(projeto,etapa,getattr(exc,'status','erro'),erro=str(exc) or 'Cancelado');raise
        after=midias.ler(projeto/'.pm/estado.json',{}).get('etapas',{}).get(etapa,{}).get('status')
        if automatico and etapa in ('textos','thumbs') and after=='aguardando_confirmacao':
            midias.estado(projeto,etapa,'feito',observacoes='Produção concluída; aprovação editorial será feita pelo Despachante.')
            after='feito'
        if after=='aguardando_confirmacao':
            log({'evento':'aguardando_confirmacao','mensagem':'Confirme a etapa '+etapa+' na tela do projeto para continuar.'});return
        log({'evento':'etapa','status':'concluída','mensagem':projeto.name+' · '+etapa})
        if um_passo:return

def invalidar(projeto):
    """Mídia nova exige nova revisão; resultados existentes são preservados no disco."""
    value=midias.ler(projeto/'.pm/estado.json',{'etapas':{}})
    for etapa in list(value.get('etapas',{})):
        if etapa not in ('inventario','referencia_motion'):value['etapas'][etapa]={'status':'pendente'}
    value.setdefault('etapas',{})['renomear']={'status':'aguardando_confirmacao'}
    gravar_json(projeto/'.pm/estado.json',value)
    f=midias.ler(projeto/'.pm/formato.json',{})
    if f:f['confirmado']=False;gravar_json(projeto/'.pm/formato.json',f)
