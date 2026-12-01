"""Reconhecimento explícito de trabalho anterior, sem alterar mídias."""
from app import midias
from app.estado import gravar_json


def marcar(projeto, etapa, value):
    if etapa not in ('renomear', 'transcrever', 'cortes', 'motion', 'render', 'melhores_cortes'):
        raise ValueError('Etapa não permite marcação manual.')
    if not isinstance(value.get('feito'), bool):
        raise ValueError('Informe se a etapa está feita.')
    anterior = midias.ler(projeto/'.pm/estado.json',{}).get('etapas',{}).get(etapa,{})
    if anterior.get('status')=='rodando':
        raise ValueError('Aguarde a execução da etapa.')
    if not value['feito']:
        midias.estado(projeto, etapa, 'pendente', manual=False)
        return
    arquivos = value.get('arquivos', [])
    if not isinstance(arquivos, list) or not all(isinstance(a, str) for a in arquivos):
        raise ValueError('Informe caminhos relativos de arquivos.')
    for arquivo in arquivos:
        path = (projeto/arquivo).resolve()
        if not path.is_relative_to(projeto.resolve()) or not path.is_file() or path.suffix.lower() not in ('.mp4', '.xml', '.json', '.srt', '.md'):
            raise ValueError('Arquivo ausente ou fora do projeto: '+arquivo)
    if value['feito'] and etapa in ('cortes', 'motion', 'render') and not any(a.lower().endswith('.mp4') for a in arquivos):
        raise ValueError('Indique o MP4 existente para a próxima etapa poder utilizá-lo.')
    if value['feito'] and arquivos and etapa in ('cortes', 'motion', 'render', 'melhores_cortes'):
        anterior = midias.ler(projeto/f'.pm/{etapa}.json', {})
        gravar_json(projeto/f'.pm/{etapa}.json', {**anterior, 'arquivos':arquivos, 'manual':True})
    midias.estado(projeto, etapa, 'feito' if value['feito'] else 'pendente', manual=value['feito'])
