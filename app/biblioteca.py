"""Índice local; classificação heurística pode ser corrigida sem perder a revisão."""
import json
import random
import re
import asyncio
import weakref
from pathlib import Path
from app import midias, processos
from app.estado import gravar_json

TIPOS = {'.mp3':'musica','.wav':'sfx','.m4a':'musica','.ogg':'sfx','.png':'imagem','.jpg':'imagem','.jpeg':'imagem','.webp':'imagem','.mp4':'video','.mov':'video','.glb':'3d','.fbx':'3d','.obj':'3d','.flac':'musica','.aac':'musica','.aiff':'sfx','.gif':'imagem','.avif':'imagem','.mkv':'video','.webm':'video','.blend':'3d','.gltf':'3d'}

def classificar(nome):
    text = nome.lower().replace('_',' ').replace('-',' ')
    if any(s in text for s in ('witcher','toguro','official video','lyrics')): return 'protegido'
    # Nome de artista/canal não comprova autorização para uma gravação específica.
    return 'desconhecido'


def ler(root):
    data=midias.ler(Path(root)/'_indice.json', {'itens':[]})
    for item in data['itens']:
        if item.get('tipo')=='personagem': item['tipo']=TIPOS.get(Path(item['arquivo']).suffix.lower(),'imagem')
        if item.get('tipo') not in ('musica','sfx'):
            meta=metadados(item['arquivo'])
            item.update(generos=[],vibes=[],temas=meta['temas'],usos=meta['usos'])
        if item.get('tipo') == '3d':
            item['preview'] = thumbnail_modelo(root, item['arquivo'])
        if item.get('pesquisado_em'):
            item['evidencia_licenca']='fontes_citadas' if item.get('fontes') else 'nao_identificada'
            if item.get('origem_tags')=='pesquisa_web': item['origem_tags']='claude_com_fontes' if item.get('fontes') else 'claude_inferencia'
    return data


def thumbnail_modelo(root, arquivo):
    """Reaproveita somente imagens locais; nunca abre o modelo 3D."""
    root = Path(root).resolve()
    modelo = (root / arquivo).resolve()
    if not modelo.is_relative_to(root):
        return None
    for nome in (modelo.stem, 'thumb', 'preview', 'thumbnail'):
        for ext in ('.jpg', '.png', '.webp', '.jpeg'):
            path = (modelo.parent / (nome + ext)).resolve()
            if path.is_relative_to(root) and path.is_file():
                return path.relative_to(root).as_posix()
    return None


def metadados(rel):
    import unicodedata
    path=Path(rel)
    texto=unicodedata.normalize('NFKD',rel).encode('ascii','ignore').decode().lower()
    partes=texto.replace('\\','/').split('/')
    tipo=TIPOS[path.suffix.lower()]
    if any(p in ('sfx','sons','efeitos sonoros') for p in partes[:-1]): tipo='sfx'
    elif any(p in ('musicas','music','trilhas') for p in partes[:-1]) and tipo in ('musica','sfx'): tipo='musica'
    tags=list(dict.fromkeys(t for t in re.findall(r'[a-z0-9]+',texto.rsplit('.',1)[0]) if len(t)>2 and not t.isdigit()))[:24]
    grupos={'suspense':['suspense','tension','tense','thriller'],'mistério':['mystery','misterio','dark'],
            'investigação':['detective','investig','spy'],'briga':['fight','battle','combat','briga'],
            'épico':['epic','epico'],'alegre':['happy','fun','upbeat','alegre'],'calmo':['calm','relax','chill'],
            'terror':['horror','scary','terror'],'humor':['comedy','funny','comedia']}
    vibes=[tag for tag,palavras in grupos.items() if any(p in texto for p in palavras)]
    generos=[g for g in ('rock','jazz','lofi','ambient','cinematic','orchestral','hip hop','electronic','funk','pop','metal') if re.search(r'(?<![a-z])'+re.escape(g)+r'(?![a-z])',texto)]
    temas=[];usos=[]
    if tipo not in ('musica','sfx'):
        generos=[];vibes=[]
        temas_map={'Hardware':['hardware','gpu','cpu','rtx','pc','gamer','processador','placa','memoria','gabinete','metal liquido'],
            'Pessoas':['rodrigo','marcos','fellipe','avatar','fotos','personagens'],
            'Jogos':['gameplay','rockstar','gta','minecraft','jogo'],
            'Tecnologia':['tech','tecnologia','windows','codigo','hacker','terminal'],
            'Arquitetura':['arquitetura','architecture'],'Dinheiro':['dinheiro','dolares','money'],
            'Marcas':['logo','logotipo','rockstar'],'Texturas':['texturas','textura','texture','hdri']}
        usos_map={'Thumbnail':['parathumb','thumbs','thumb','thumbnail'],
            'Recorte sem fundo':['semfundo','transparente'],'Referência':['referencias','referencia'],
            'Fundo':['fundos','fundo','hdri','texturas'],'Elemento gráfico':['elementos','logo','logotipo'],
            'Cena de apoio':['videos-lucas','cinematic','gameplay'],'Foto':['fotos','foto'],'Modelo 3D':['modelos','fbx','glb','obj']}
        def detectar(mapa):
            return [tag for tag,palavras in mapa.items() if any(re.search(r'(?<![a-z0-9])'+re.escape(w)+r'(?![a-z0-9])',texto) for w in palavras)]
        temas=detectar(temas_map);usos=detectar(usos_map)
    return {'temas':temas,'usos':usos,'nome':path.stem,'pasta':path.parent.as_posix(),'tipo':tipo,'tags':tags,'vibes':vibes,'generos':generos,'origem_tags':'nome_e_pasta'}


_locks=weakref.WeakKeyDictionary()

async def indexar(root, log=lambda _:None, somente=None):
    """Serialize updates; bank downloads can index one file without rescanning the acervo."""
    locks=_locks.setdefault(asyncio.get_running_loop(),{})
    async with locks.setdefault(str(Path(root).resolve()),asyncio.Lock()):
        return await _indexar(root,log,somente)


async def _indexar(root, log=lambda _:None, somente=None):
    from datetime import datetime, timezone
    root = Path(root).resolve()
    if not root.is_dir(): raise ValueError('Configure uma Biblioteca existente.')
    anteriores = {i['arquivo']:i for i in ler(root)['itens']}
    # Recupera metadados de arquivos movidos somente quando a assinatura é única.
    assinaturas={}
    for i in anteriores.values(): assinaturas.setdefault(i.get('assinatura'),[]).append(i)
    alvo=Path(somente).resolve() if somente else None
    if alvo and (not alvo.is_relative_to(root) or not alvo.is_file()):raise ValueError('Arquivo fora da Biblioteca.')
    itens=[i for rel,i in anteriores.items() if rel!=alvo.relative_to(root).as_posix()] if alvo else []
    registros={}
    manifestos=[alvo.parent/'_creditos.json',alvo.parent/'_fontes.json'] if alvo else [*root.rglob('_creditos.json'),*root.rglob('_fontes.json')]
    for manifesto in manifestos:
        if not manifesto.resolve().is_relative_to(root):continue
        registros_fonte=midias.ler(manifesto,[])
        if not isinstance(registros_fonte,list):continue
        for registro in registros_fonte:
            if not isinstance(registro,dict):continue
            if manifesto.name=='_creditos.json':registro={**registro,'fonte':'freesound'}
            arquivo=(manifesto.parent/str(registro.get('arquivo',''))).resolve()
            if arquivo.is_relative_to(root) and arquivo.parent==manifesto.parent.resolve():
                registros[arquivo.relative_to(root).as_posix()]=registro
    for path in ([alvo] if alvo else sorted(root.rglob('*'))):
        if not path.is_file() or path.suffix.lower() not in TIPOS or not path.resolve().is_relative_to(root): continue
        rel=path.relative_to(root).as_posix()
        stat=path.stat(); signature=f'{stat.st_size}:{stat.st_mtime_ns}'
        candidatos=assinaturas.get(signature,[])
        old=anteriores.get(rel,{})
        if not old and len(candidatos)==1 and candidatos[0]['arquivo'] not in [rel] and not (root/candidatos[0]['arquivo']).exists(): old=candidatos[0]
        igual=old.get('assinatura')==signature
        item={**metadados(rel),'arquivo':rel,'copyright':classificar(path.stem),'revisado':False,
              'assinatura':signature,'duracao':old.get('duracao') if igual else None,'fontes':[]}
        if igual:
            for key in ('copyright','revisado','fontes','condicoes','pesquisado_em','pesquisa_assinatura','evidencia_licenca'):
                if key in old and (key!='copyright' or old.get('revisado') or old.get('pesquisado_em')): item[key]=old[key]
            if old.get('pesquisado_em'):
                for key in ('tags','vibes','generos','origem_tags'):
                    if key in old: item[key]=old[key]
        if item['tipo'] in ('musica','sfx','video') and not igual:
            result=await processos.executar(['ffprobe','-v','error','-show_entries','format=duration','-of','json',path],timeout=30)
            try: item['duracao']=float(json.loads(result['stdout'])['format']['duration'])
            except (ValueError,KeyError,TypeError): item['aviso']='Duração indisponível'
        registro=registros.get(rel)
        if registro and registro.get('fonte') in ('pixabay','unsplash','freesound','sketchfab'):
            pagina=str(registro.get('pagina',''));licenca=str(registro.get('licenca',''))
            from urllib.parse import urlparse
            host=(urlparse(pagina).hostname or '').lower()
            provedor=registro['fonte']
            dominio='freesound.org' if provedor=='freesound' else provedor+'.com'
            permitido=licenca in ('CC0','CC-BY') if provedor=='freesound' else bool(registro.get('comercial')) if provedor=='sketchfab' else bool(licenca)
            if host in (dominio,'www.'+dominio) and pagina.startswith('https://') and permitido:
                tags=registro.get('tags',[])
                if isinstance(tags,str):tags=[t.strip() for t in tags.split(',') if t.strip()]
                item.update(copyright='livre',revisado=True,fontes=[pagina],condicoes=licenca,
                            tags=list(dict.fromkeys(item['tags']+tags)),origem_tags=provedor,
                            credito=registro.get('credito',''),autor=registro.get('autor',''),
                            evidencia_licenca='manifesto_banco',pesquisado_em=registro.get('baixado_em',''))
        itens.append(item)
        if len(itens)%100==0: log(f'{len(itens)} arquivos catalogados…')
    data={'versao':2,'atualizado_em':datetime.now(timezone.utc).isoformat(),'itens':itens}
    gravar_json(root/'_indice.json',data)
    log(f'{len(itens)} itens catalogados na estrutura atual. Nenhuma mídia foi movida.')
    return data


def arquivo_midia(root, arquivo):
    root=Path(root).resolve()
    path=(root/arquivo).resolve()
    if not path.is_relative_to(root) or path.suffix.lower() not in TIPOS or not path.is_file():
        raise ValueError('Arquivo de mídia não encontrado na Biblioteca.')
    return path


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
    selecionadas=[]
    if formato=='X1Sorte':
        candidatos=sorted(p/'ClaudeMotion' for p in Path(cfg.projetos).glob('*_X1Sorte*') if p!=projeto and (p/'ClaudeMotion').is_dir())
        if not candidatos: raise ValueError('Falta ClaudeMotion de um X1Sorte anterior.')
        value=str(candidatos[-1])
    else:
        root=Path(cfg.biblioteca)/'Videos/Referencias_ClaudeMotion'
        opcoes=sorted(p.name for p in root.glob('Referencia_*') if p.is_dir())
        if not opcoes: raise ValueError('Referências de motion não encontradas na Biblioteca.')
        salvo=midias.ler(projeto/'.pm/motion_referencia.json',{})
        if isinstance(escolha,list):
            if any(not isinstance(n,str) or n not in opcoes for n in escolha): raise ValueError('Referência inválida.')
            selecionadas=list(dict.fromkeys(escolha))
            escolha=random.choice(selecionadas or opcoes)
        elif escolha=='Aleatoria':
            selecionadas=[n for n in salvo.get('selecionadas',[]) if n in opcoes]
            opcoes=selecionadas or opcoes
        if escolha=='Aleatoria':
            anterior=midias.ler(projeto/'.pm/motion_referencia.json',{}).get('nome')
            escolha=anterior if anterior in opcoes else random.choice(opcoes)
        if escolha not in opcoes: raise ValueError('Referência inválida.')
        value=str(root/escolha)
    data={'nome':Path(value).name,'caminho':value,'selecionadas':selecionadas}
    gravar_json(projeto/'.pm/motion_referencia.json',data)
    midias.estado(projeto,'referencia_motion','feito',**data)
    return data
