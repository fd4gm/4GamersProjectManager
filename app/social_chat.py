"""Caixa mLabs: somente conversas existentes e IDs originados no retorno MCP."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
from typing import Literal
from pydantic import BaseModel
from app import mlabs,codex_bridge

class Mensagem(BaseModel):
    id:str
    rede:Literal['instagram','facebook','tiktok']
    texto:str
    autor:str
    data:str
    respondido:bool|None
    recebido:bool

class Mensagens(BaseModel):
    itens:list[Mensagem]

def valores(value):
    for obj in mlabs.objetos(value):
        for v in obj.values():
            if isinstance(v,str):yield v

async def perfil(root):
    result=await mlabs.chamar(root,'list_profiles',{'search':'4Gamers','includeConnectedChannels':False})
    ps=[o for o in mlabs.objetos(result) if o.get('name')=='4Gamers' and o.get('active')]
    if len(ps)!=1:raise ValueError('Perfil 4Gamers não identificado.')
    return ps[0]['id']

async def coletar(root,dias,log):
    profile=await perfil(root);itens=[];inicio=datetime.now(timezone.utc)-timedelta(days=dias)
    for tipo,lista,detalhe,chave in [('comentario','list_chat_posts','list_chat_post_comments','chatPostId'),('direct','list_chats','list_chat_messages','chatId')]:
        for page in range(1,11):
            result=await mlabs.chamar(root,lista,{'profileId':profile,'channelKeys':['instagram','facebook'],'page':page,'perPage':50})
            parents=mlabs.campo(result,'items')
            if not parents:break
            for parent in parents:
                parent_id=parent.get('id')
                if not parent_id:raise ValueError('mLabs devolveu conversa sem ID.')
                data=parent.get('publishedAt') or parent.get('postedAt') or parent.get('createdAt')
                if tipo=='comentario' and data:
                    try:
                        if datetime.fromisoformat(data.replace('Z','+00:00'))<inicio:continue
                    except (ValueError,TypeError):continue
                args={'profileId':profile,chave:parent_id,'perPage':100}
                seen=set()
                for _ in range(20):
                    raw=await mlabs.chamar(root,detalhe,args)
                    if not mlabs.campo(raw,'items'):break
                    normalized=await codex_bridge.chamar(Path(root),'normalizar_comentarios',{'tipo':tipo,'publicacao_ou_conversa':parent,'retorno':raw},Mensagens,log)
                    originais=set(valores(raw))
                    for m in normalized.itens:
                        if m.id not in originais:raise ValueError('Normalização inventou ID; lote recusado.')
                        if not m.recebido:continue
                        when=datetime.fromisoformat(m.data.replace('Z','+00:00'))
                        if when.tzinfo is None:raise ValueError('Mensagem sem fuso verificável.')
                        if when<inicio:continue
                        itens.append({'rede':m.rede,'tipo':tipo,'comentario_id':m.id,'texto':m.texto,'autor':m.autor,'data':m.data,'post':str(parent.get('title') or parent.get('text') or parent.get('name') or parent_id),'respondido_pelo_canal':m.respondido is True,'precisa_verificar':m.respondido is None,'mlabs':{'profileId':profile,chave:parent_id,**({'commentId':m.id} if tipo=='comentario' else {})}})
                    cursor=next((o.get('nextCursor') for o in mlabs.objetos(raw) if o.get('nextCursor')),None)
                    if not cursor or cursor in seen:break
                    seen.add(cursor);args['cursor']=cursor
                # Somente a mensagem recebida mais recente de cada direct fica respondível.
            if len(parents)<50:break
    directs={}
    for i in itens:
        if i['tipo']=='direct':
            key=i['mlabs']['chatId']
            if key not in directs or i['data']>directs[key]['data']:directs[key]=i
    return [i for i in itens if i['tipo']=='comentario']+list(directs.values())

async def responder(root,dados,texto):
    args=dados.get('mlabs')
    if not args:raise ValueError('Conversa sem referência original do mLabs.')
    profile=await perfil(root)
    if args['profileId']!=profile:raise ValueError('O perfil conectado mudou.')
    chave='chatPostId' if dados['tipo']=='comentario' else 'chatId'
    detalhe='list_chat_post_comments' if dados['tipo']=='comentario' else 'list_chat_messages'
    raw=await mlabs.chamar(root,detalhe,{'profileId':profile,chave:args[chave],'perPage':100})
    atual=await codex_bridge.chamar(Path(root),'normalizar_comentarios',{'tipo':dados['tipo'],'publicacao_ou_conversa':dados,'retorno':raw},Mensagens,lambda _:None)
    alvo=next((m for m in atual.itens if m.id==dados['comentario_id']),None)
    if alvo and alvo.respondido is True:return {'ja_respondido':True}
    if not alvo or alvo.respondido is not False:raise ValueError('Não foi possível confirmar que esta mensagem ainda precisa de resposta.')
    if dados['tipo']=='direct' and any(m.recebido and m.data>alvo.data for m in atual.itens):raise ValueError('Chegou mensagem mais recente; atualize a caixa antes de responder.')
    acao='reply_chat_post_comment' if dados['tipo']=='comentario' else 'send_chat_message'
    result=await mlabs.chamar(root,acao,{**args,'text':texto})
    ident=next((o.get('id') or o.get('messageId') or o.get('commentId') for o in mlabs.objetos(result) if o.get('id') or o.get('messageId') or o.get('commentId')),None)
    if not ident:raise ValueError('mLabs respondeu sem recibo identificável.')
    return {'resposta_id':ident,'resultado':result}
