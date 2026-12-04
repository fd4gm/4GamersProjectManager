"""Adaptadores externos em processo separado; credenciais pertencem aos módulos instalados."""
import importlib.util
import json
from pathlib import Path
import sys
from datetime import datetime,timedelta,timezone


def carregar(path,nome):
    sys.path.insert(0,str(path.parent))
    spec=importlib.util.spec_from_file_location(nome,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


def youtube(root,acao,dados):
    modulo=carregar(root/'youtube/yt_comentarios.py','pm_yt_comentarios')
    api=modulo._api();canal=modulo._canal_id()
    if acao=='youtube_responder':
        ident=dados['comentario_id']
        # Conferir todas as respostas, não somente o fragmento retornado por commentThreads.
        page=None
        while True:
            r=api.comments().list(part='snippet',parentId=ident,maxResults=100,pageToken=page,textFormat='plainText').execute()
            if any(i['snippet'].get('authorChannelId',{}).get('value')==canal for i in r.get('items',[])):
                return {'ja_respondido':True}
            page=r.get('nextPageToken')
            if not page:break
        return modulo.responder(ident,dados['texto'])
    limite=datetime.now(timezone.utc)-timedelta(days=int(dados.get('dias',14)))
    uploads=api.channels().list(part='contentDetails',mine=True).execute()['items'][0]['contentDetails']['relatedPlaylists']['uploads']
    videos=[];page=None
    for _ in range(20):
        r=api.playlistItems().list(part='contentDetails,snippet',playlistId=uploads,maxResults=50,pageToken=page).execute()
        antigos=False
        for v in r.get('items',[]):
            data=v['contentDetails'].get('videoPublishedAt') or v['snippet']['publishedAt']
            if datetime.fromisoformat(data.replace('Z','+00:00'))<limite:antigos=True;continue
            videos.append((v['contentDetails']['videoId'],v['snippet']['title']))
        page=r.get('nextPageToken')
        if antigos or not page:break
    itens=[]
    for video,titulo in videos:
        page=None
        for _ in range(20):
            try:r=api.commentThreads().list(part='snippet,replies',videoId=video,maxResults=100,pageToken=page,textFormat='plainText',order='time').execute()
            except Exception as exc:
                if 'commentsDisabled' in str(exc):break
                raise
            for v in r.get('items',[]):
                item=modulo._fio(v)
                # Quando há respostas omitidas, buscar todas antes de sugerir novo envio.
                if item['total_respostas']>len(item['respostas']) and not item['respondido_pelo_canal']:
                    next_page=None
                    while True:
                        rs=api.comments().list(part='snippet',parentId=item['comentario_id'],maxResults=100,pageToken=next_page).execute()
                        if any(q['snippet'].get('authorChannelId',{}).get('value')==canal for q in rs.get('items',[])):
                            item['respondido_pelo_canal']=True;break
                        next_page=rs.get('nextPageToken')
                        if not next_page:break
                itens.append({**item,'rede':'youtube','tipo':'comentario','post':titulo})
            page=r.get('nextPageToken')
            if not page:break
    return {'itens':itens,'canal':canal}


def main():
    root=Path(sys.argv[1]).resolve();acao=sys.argv[2];dados=json.load(sys.stdin)
    if acao in ('youtube_listar','youtube_responder'):value=youtube(root,acao,dados)
    elif acao in ('freesound_buscar','freesound_baixar'):
        m=carregar(root/'freesound/fs_core.py','pm_freesound')
        if acao.endswith('buscar'):
            value=m.buscar(**dados)
            value['itens']=[{**s,'descricao':s['nome'],'audio':s.get('previa_mp3'),'previa':''} for s in value.pop('sons')]
        else:value=m.baixar(**dados)
    elif acao in ('sketchfab_buscar','sketchfab_baixar'):
        m=carregar(root/'3d/sketchfab.py','pm_sketchfab')
        if acao.endswith('buscar'):
            rows=[];seen=set()
            for lic in m.LIC_COMERCIAL:
                result=m.get(m.API+'/search',type='models',q=dados['consulta'],downloadable='true',license=lic,count=12)
                for raw in result.get('results',[]):
                    if raw['uid'] in seen or raw.get('isAgeRestricted'):continue
                    seen.add(raw['uid']);s=m.resumo(raw)
                    rows.append({**s,'id':s['uid'],'pagina':s['url'],'previa':s['thumb'],'descricao':s['nome']})
            value={'total':len(rows),'itens':rows}
        else:
            import contextlib,io
            from types import SimpleNamespace
            m.MODELOS=Path(dados['pasta'])
            uid=dados['uid']
            if not __import__('re').fullmatch('[0-9a-f]{32}',uid):raise ValueError('Modelo inválido.')
            with contextlib.redirect_stdout(io.StringIO()):
                m.baixar_um(uid,SimpleNamespace(forcar=False,nome='',categoria='Importados',formato='glb',max_textura=0,projeto=''))
            infos=list(m.MODELOS.rglob('*_'+uid[:6]+'/info.json'))
            if not infos:raise ValueError('Modelo não foi baixado.')
            info=json.loads(infos[0].read_text(encoding='utf-8'))
            value={**info,'arquivo':str(infos[0].parent/info['arquivo']),'pagina':info['url'],'credito':info['creditos']}
    else:
        permitidas={'buscar_imagens','buscar_videos','baixar_imagem','baixar_video','buscar_unsplash','baixar_unsplash'}
        if acao not in permitidas:raise ValueError('Integração não permitida.')
        if 'unsplash' in acao and not dados.pop('sob_demanda',False):raise ValueError('Unsplash somente sob demanda.')
        m=carregar(root/'imagens_livres/il_core.py','pm_imagens_livres');value=getattr(m,acao)(**dados)
    print(json.dumps(value,ensure_ascii=False))

if __name__=='__main__':main()
