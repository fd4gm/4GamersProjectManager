"""Índice local; classificação heurística pode ser corrigida sem perder a revisão."""
import json
import random
import re
from pathlib import Path
from app import midias, processos
from app.estado import gravar_json

TIPOS = {'.mp3':'musica','.wav':'sfx','.m4a':'musica','.ogg':'sfx','.png':'imagem','.jpg':'imagem','.jpeg':'imagem','.webp':'imagem','.mp4':'video','.mov':'video','.glb':'3d','.fbx':'3d','.obj':'3d'}

def classificar(nome):
    text = nome.lower().replace('_',' ').replace('-',' ')
    if any(s in text for s in ('witcher','toguro')): return 'protegido'
    if any(s in text for s in ('ncs','copyright free','kevin macleod','monstercat')): return 'livre'
    if any(s in text for s in ('ost','official video','lyrics')): return 'protegido'
    return 'desconhecido'

def ler(root):
    return midias.ler(Path(root)/'_indice.json', {'itens':[]})

async def indexar(root, log=lambda _:None):
    root = Path(root).resolve()
    if not root.is_dir(): raise ValueError('Configure uma Biblioteca existente.')
    anteriores = {i['arquivo']:i for i in ler(root)['itens']}
    itens=[]
    for path in sorted(root.rglob('*')):
        if not path.is_file() or path.suffix.lower() not in TIPOS or not path.resolve().is_relative_to(root): continue
        rel=path.relative_to(root).as_posix()
        old=anteriores.get(rel,{})
        signature=f'{path.stat().st_size}:{path.stat().st_mtime_ns}'
        item={'arquivo':rel,'tipo':TIPOS[path.suffix.lower()], 'tags':re.findall(r'\w+',path.stem.lower()),
              'copyright':old.get('copyright') if old.get('revisado') else classificar(path.stem),
              'revisado':old.get('revisado',False),'assinatura':signature,'duracao':old.get('duracao')}
        if 'personag' in rel.lower(): item['tipo']='personagem'
        if item['tipo'] in ('musica','sfx','video') and old.get('assinatura')!=signature:
            result=await processos.executar(['ffprobe','-v','error','-show_entries','format=duration','-of','json',path],timeout=30)
            try: item['duracao']=float(json.loads(result['stdout'])['format']['duration'])
            except (ValueError,KeyError): item['aviso']='Duração indisponível'
        itens.append(item)
    gravar_json(root/'_indice.json',{'itens':itens})
    log(f'{len(itens)} itens indexados. Copyright heurístico exige conferência.')
    return {'itens':itens}

def copyright(root,arquivo,valor):
    if valor not in ('livre','protegido','desconhecido'): raise ValueError('Copyright inválido.')
    data=ler(root)
    item=next((i for i in data['itens'] if i['arquivo']==arquivo),None)
    if item is None: raise ValueError('Item não indexado.')
    item.update(copyright=valor,revisado=True)
    gravar_json(Path(root)/'_indice.json',data)
    return item

def permitidos(root,regra):
    return [i for i in ler(root)['itens'] if not any(s in i['arquivo'].lower() for s in ('witcher','toguro'))
            and (i['tipo'] not in ('musica','sfx') or regra['musica']!='sem_copyright' or i['copyright']=='livre')]

def referencia(projeto,cfg,formato,escolha='Aleatoria'):
    if formato=='X1Sorte':
        candidatos=sorted(p/'ClaudeMotion' for p in Path(cfg.projetos).glob('*_X1Sorte*') if p!=projeto and (p/'ClaudeMotion').is_dir())
        if not candidatos: raise ValueError('Falta ClaudeMotion de um X1Sorte anterior.')
        value=str(candidatos[-1])
    else:
        root=Path(cfg.biblioteca)/'Videos/Referencias_ClaudeMotion'
        opcoes=sorted(p.name for p in root.glob('Referencia_*') if p.is_dir())
        if not opcoes: raise ValueError('Referências de motion não encontradas na Biblioteca.')
        if escolha=='Aleatoria':
            anterior=midias.ler(projeto/'.pm/motion_referencia.json',{}).get('nome')
            escolha=anterior if anterior in opcoes else random.choice(opcoes)
        if escolha not in opcoes: raise ValueError('Referência inválida.')
        value=str(root/escolha)
    data={'nome':Path(value).name,'caminho':value}
    gravar_json(projeto/'.pm/motion_referencia.json',data)
    midias.estado(projeto,'referencia_motion','feito',**data)
    return data
