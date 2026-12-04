"""Comentários da própria conta TikTok; nunca cria comentários de primeiro nível."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
from app import mlabs,codex_bridge
from app.social_chat import Mensagens,valores

def campo(value,nome,default=None):
    return next((o[nome] for o in mlabs.objetos(value) if nome in o),default)

def data(value):
    if str(value).isdigit():
        n=int(value);return datetime.fromtimestamp(n/1000 if n>10**12 else n,timezone.utc)
    d=datetime.fromisoformat(str(value).replace('Z','+00:00'))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)

async def chamar(root,acao,args):
    result=await mlabs.chamar(root,acao,args,servidor='tiktok')
    code=campo(result,'code')
    if code not in (0,'0'):raise ValueError('TikTok recusou a operação; confira a conexão e permissões da conta.')
    return result

async def normalizar(root,post,raw,log):
    perfil=await chamar(root,'account_user_get',{'fields':['username','display_name']})
    value=await codex_bridge.chamar(Path(root),'normalizar_comentarios',{'tipo':'comentario','rede':'tiktok','perfil_do_canal':perfil,'publicacao_ou_conversa':post,'retorno':raw},Mensagens,log)
    ids=set(valores(raw))
    if any(m.id not in ids or m.rede!='tiktok' for m in value.itens):raise ValueError('Normalização TikTok incompatível com retorno original.')
    return value

async def coletar(root,dias,log):
    inicio=datetime.now(timezone.utc)-timedelta(days=dias);itens=[];cursor=None
    for _ in range(20):
        args={'fields':['item_id','create_time','caption','media_type'],'max_count':20}
        if cursor is not None:args['cursor']=cursor
        posts=await chamar(root,'account_user_post_list_get',args)
        videos=campo(posts,'videos',[]);antigo=False
        for post in videos:
            if data(post['create_time'])<inicio:antigo=True;continue
            c=0
            for _ in range(30):
                raw=await chamar(root,'account_user_comment_list_get',{'video_id':post['item_id'],'cursor':c,'max_count':30,'include_replies':True,'sort_field':'create_time','sort_order':'desc','status':'PUBLIC'})
                # Respostas embutidas são limitadas: ausência delas não comprova ausência de resposta.
                if not any('comment_id' in o for o in mlabs.objetos(raw)):break
                normalized=await normalizar(root,post,raw,log)
                for m in normalized.itens:
                    if not m.recebido:continue
                    itens.append({'rede':'tiktok','tipo':'comentario','comentario_id':m.id,'texto':m.texto,'autor':m.autor,'data':m.data,'post':post.get('caption',''),'respondido_pelo_canal':m.respondido is True,'precisa_verificar':m.respondido is None,'tiktok':{'video_id':post['item_id'],'comment_id':m.id}})
                novo=campo(raw,'cursor')
                if not campo(raw,'has_more',False) or novo==c:break
                c=novo
        novo=campo(posts,'cursor')
        if antigo or not campo(posts,'has_more',False) or novo==cursor:break
        cursor=novo
    return itens

async def responder(root,dados,texto):
    if len(texto)>1200:raise ValueError('TikTok permite até 1200 caracteres nesta resposta.')
    args=dados.get('tiktok')
    if not args:raise ValueError('Comentário sem referência original TikTok.')
    raw=await chamar(root,'account_user_comment_list_get',{'video_id':args['video_id'],'comment_ids':[args['comment_id']],'max_count':1,'include_replies':True,'status':'PUBLIC'})
    replies=[];cursor=0
    for _ in range(100):
        r=await chamar(root,'account_user_comment_reply_list_get',{**args,'cursor':cursor,'max_count':30,'status':'PUBLIC'})
        replies.append(r);novo=campo(r,'cursor')
        if not campo(r,'has_more',False):break
        if novo==cursor:raise ValueError('Paginação de respostas não avançou.')
        cursor=novo
    else:raise ValueError('Histórico de respostas excede limite; revisão humana necessária.')
    value=await normalizar(root,dados,{'comentario':raw,'todas_as_respostas':replies},lambda _:None)
    alvo=next((m for m in value.itens if m.id==args['comment_id']),None)
    if alvo and alvo.respondido is True:return {'ja_respondido':True}
    if not alvo or alvo.respondido is not False:raise ValueError('Não foi possível confirmar ausência de resposta; envio bloqueado.')
    result=await chamar(root,'account_user_comment_reply_create',{**args,'text':texto})
    ident=campo(result,'comment_id')
    if not ident:raise ValueError('Resposta TikTok sem recibo.')
    return {'resposta_id':ident,'resultado':result}
