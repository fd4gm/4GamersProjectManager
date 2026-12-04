from urllib.parse import quote
from pydantic import BaseModel,Field
from app import mlabs,codex_bridge

class Tendencias(BaseModel):
    termos:list[str]=Field(max_length=20)

async def coletar(catalogo,log):
    result=await mlabs.chamar(catalogo.root,'discovery_search',{'is_personalized':False},servidor='tiktok')
    value=await codex_bridge.chamar(catalogo.root,'tendencias',{'retorno':result},Tendencias,log)
    import json
    raw=json.dumps(result,ensure_ascii=False).casefold()
    for termo in value.termos:
        if termo.casefold() not in raw:raise ValueError('Normalização de tendências inventou termo.')
        catalogo.adicionar({'titulo':termo,'url':'https://www.tiktok.com/search?q='+quote(termo),'fonte':'TikTok discovery_search','tipo':'tendencia','resumo':'Termo retornado pela descoberta TikTok. É sinal de interesse, não comprovação de fatos.','tags':['tiktok','tendencias'],'nota':5})
    log(f'TikTok: {len(value.termos)} termos de descoberta catalogados.')
