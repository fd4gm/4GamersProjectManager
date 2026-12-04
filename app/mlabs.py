"""Uma chamada MCP exata por sessão; argumentos não ficam a critério do modelo."""
import asyncio
import json
import shutil
from pathlib import Path
from claude_agent_sdk import ClaudeAgentOptions,HookMatcher,query


async def chamar(root,acao,argumentos,servidor='mlabs'):
    if servidor not in ('mlabs','tiktok'):raise ValueError('Servidor não permitido.')
    nome=('mcp__claude_ai_mLabs__' if servidor=='mlabs' else 'mcp__tiktok-social__')+acao
    permitidas={'list_profiles','list_channels','list_scheduled_posts','prepare_media_upload','get_media_upload','create_post','list_chat_posts','list_chat_post_comments','list_chats','list_chat_messages','reply_chat_post_comment','send_chat_message'}
    if servidor=='tiktok':permitidas={'discovery_search','discovery_search_recommend_get','discovery_cml_list_get','discovery_cml_post_list_get','account_user_comment_list_get','account_user_comment_reply_list_get','account_user_comment_reply_create','account_user_post_list_get','account_user_get'}
    if acao not in permitidas:raise ValueError('Operação mLabs inválida.')
    capturado=[];usado=False
    async def antes(data,*_):
        nonlocal usado
        tool=data.get('tool_name','')
        if tool=='ToolSearch':return {}
        if tool!=nome or data.get('tool_input')!=argumentos or usado:
            return {'hookSpecificOutput':{'hookEventName':'PreToolUse','permissionDecision':'deny','permissionDecisionReason':'Somente a operação exata reservada pelo aplicativo é permitida.'}}
        usado=True
        return {'hookSpecificOutput':{'hookEventName':'PreToolUse','permissionDecision':'allow'}}
    async def depois(data,*_):
        if data.get('tool_name')==nome:capturado.append(data.get('tool_response'))
        return {}
    options=ClaudeAgentOptions(cwd=Path(root),cli_path=shutil.which('claude'),setting_sources=['user'],
        permission_mode='dontAsk',allowed_tools=['ToolSearch',nome],tools=['ToolSearch'],
        disallowed_tools=['Bash','Write','Edit','Read','Agent'],max_turns=5,
        hooks={'PreToolUse':[HookMatcher(hooks=[antes],on_failure='block')],'PostToolUse':[HookMatcher(hooks=[depois],on_failure='block')]},env={'PYTHONIOENCODING':'utf-8'})
    pedido='O aplicativo tem autorização do usuário para esta operação exata no perfil configurado. Descubra e execute uma única vez a ferramenta '+nome+' com exatamente estes argumentos JSON. Não altere valores, não faça outras operações.\n'+json.dumps(argumentos,ensure_ascii=False)
    async with asyncio.timeout(240):
        async for _ in query(prompt=pedido,options=options):
            pass
    if not capturado:raise ValueError('mLabs não executou a operação; confira a conexão MCP.')
    value=capturado[0]
    if isinstance(value,str):
        try:value=json.loads(value)
        except ValueError:raise ValueError('Resposta mLabs não estruturada.')
    if isinstance(value,dict) and value.get('isError'):raise ValueError('mLabs recusou a operação.')
    return value


def objetos(value):
    if isinstance(value,dict):
        yield value
        for item in value.values():yield from objetos(item)
    elif isinstance(value,list):
        for item in value:yield from objetos(item)
    elif isinstance(value,str):
        try:parsed=json.loads(value)
        except ValueError:return
        if isinstance(parsed,(dict,list)):yield from objetos(parsed)


def campo(value,nome):
    for obj in objetos(value):
        if nome in obj:return obj[nome]
    raise ValueError('Resposta mLabs sem '+nome+'. Não é seguro prosseguir.')


async def agendar(root,item,profile_id,permitir=None):
    import mimetypes
    import requests
    perfis=await chamar(root,'list_profiles',{'search':'4Gamers','includeConnectedChannels':False})
    if not any(o.get('id')==profile_id and o.get('name')=='4Gamers' and o.get('active') for o in objetos(perfis)):
        raise ValueError('O perfil reservado não é o perfil 4Gamers ativo.')
    pasta=Path(item['pasta']).resolve();images=[];videos=[]
    for nome in item['arquivos']:
        p=(pasta/nome).resolve(strict=True)
        if not p.is_relative_to(pasta):raise ValueError('Mídia fora da pasta de entrega.')
        mime=mimetypes.guess_type(p.name)[0]
        result=await chamar(root,'prepare_media_upload',{'filename':p.name,'mimeType':mime,'sizeBytes':p.stat().st_size,'channels':item['agendamento']['redes']})
        upload=campo(result,'uploadId');url=campo(result,'uploadUrl')
        headers=campo(result,'headers')
        if campo(result,'method')!='PUT' or not isinstance(headers,dict):raise ValueError('Contrato de upload mLabs não suportado.')
        if not isinstance(url,str) or not url.startswith('https://'):raise ValueError('URL de upload inválida.')
        def enviar():
            with p.open('rb') as f:r=requests.put(url,data=f,headers=headers,timeout=180)
            r.raise_for_status()
        await asyncio.to_thread(enviar)
        for _ in range(30):
            result=await chamar(root,'get_media_upload',{'uploadId':upload})
            status=campo(result,'state')
            if status=='completed':break
            if status in ('failed','error'):raise ValueError('Processamento da mídia falhou no mLabs.')
            await asyncio.sleep(5)
        else:raise ValueError('Upload ainda não processado no mLabs.')
        ident=campo(result,'videoId' if mime.startswith('video/') else 'imageId')
        (videos if mime.startswith('video/') else images).append(str(ident))
    args={'profileId':profile_id,'content':item.get('legenda',''),'channels':item['agendamento']['redes'],'scheduledAt':item['agendamento']['data'],'status':'scheduled','requestId':item['agendamento']['requestId']}
    if images:args['imageIds']=images
    if videos:args['videoIds']=videos
    if videos:
        canais=[r for r in item['agendamento']['redes'] if r in ('youtube','youtube_shorts')]
        if canais:args['videoTitles']=[{'channelSourceKey':r,'videoId':v,'text':item.get('titulo','')[:100]} for r in canais for v in videos]
    if permitir is not None and not permitir():raise ValueError('Distribuição pausada antes de criar a postagem.')
    result=await chamar(root,'create_post',args)
    if not any(o.get('id') or o.get('postId') for o in objetos(result)):
        raise ValueError('mLabs retornou resultado sem identificador de postagem; conciliação necessária.')
    return result
