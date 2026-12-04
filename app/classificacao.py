from datetime import datetime,timedelta
from pydantic import BaseModel,Field,ConfigDict
from app.codex_bridge import chamar
from app.estado import gravar_json
from app.vigilante import dias

class Nota(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:str
    nota:float=Field(ge=0,le=10,allow_inf_nan=False)
    tags:list[str]=Field(max_length=30)
    duplicata_de:str|None

class Lote(BaseModel):
    model_config=ConfigDict(extra='forbid')
    itens:list[Nota]

async def classificar(catalogo,log):
    itens=catalogo.itens();ids={i['id'] for i in itens}
    pendentes=[i for i in itens if not i.get('avaliado_em')]
    for n in range(0,len(pendentes),20):
        lote=pendentes[n:n+20];esperados={i['id'] for i in lote}
        value=await chamar(catalogo.root,'classificar',{'itens':lote,'contexto':[{'id':i['id'],'titulo':i['titulo']} for i in itens[:200]]},Lote,log)
        if len(value.itens)!=len(lote) or {i.id for i in value.itens}!=esperados:raise ValueError('Classificação omitiu ou repetiu IDs.')
        for v in value.itens:
            if v.duplicata_de and (v.duplicata_de not in ids or v.duplicata_de==v.id):raise ValueError('Duplicata apontou ID inválido.')
        mapa={i['id']:i.get('duplicata_de') for i in itens}
        mapa.update({i.id:i.duplicata_de for i in value.itens})
        for ident in esperados:
            vistos=set();cursor=ident
            while cursor:
                if cursor in vistos:raise ValueError('Classificação criou ciclo de duplicatas.')
                vistos.add(cursor);cursor=mapa.get(cursor)
        for v in value.itens:
            item=next(i for i in lote if i['id']==v.id)
            item.update(nota=v.nota,tags=v.tags,duplicata_de=v.duplicata_de,avaliado_em=datetime.now().astimezone().isoformat(),avaliador='codex',expira=(datetime.fromisoformat(item['coletado'])+timedelta(days=dias(v.nota))).isoformat())
            gravar_json(catalogo.root/'itens'/f"{item['id']}.json",item)
        log(f'Classificadas {min(n+20,len(pendentes))}/{len(pendentes)} pautas.')
