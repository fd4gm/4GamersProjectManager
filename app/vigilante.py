"""Catálogo editorial persistente e coleta RSS/JSON, sem depender de contas sociais."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import json
import math
import re
import threading
import xml.etree.ElementTree as ET
import requests
from app.estado import gravar_json


def agora(): return datetime.now(timezone.utc)
def dias(nota):
    if not math.isfinite(nota) or not 0 <= nota <= 10: raise ValueError('Nota deve estar entre 0 e 10.')
    return 1 if nota <= 3 else 4 if nota <= 5 else 7 if nota <= 8 else 14

def texto(value): return re.sub(r'<[^>]+>', '', str(value or '')).strip()[:12000]


class Catalogo:
    def __init__(self, root):
        self.root=Path(root); self.lock=threading.RLock()
    def config(self):
        p=self.root/'fontes.json'
        with self.lock:
            value=json.loads(p.read_text(encoding='utf-8')) if p.exists() else {'ativo':False,'fontes':[]}
            if not value.get('fontes_padrao_versao'):
                from app.fontes_padrao import completar
                value=completar(value);gravar_json(p,value)
            return value
    def configurar(self,value):
        fontes=value.get('fontes',[])
        if not isinstance(fontes,list) or len(fontes)>100: raise ValueError('Até 100 fontes.')
        for f in fontes:
            if f.get('tipo') not in ('rss','json'): raise ValueError('Fonte deve ser RSS ou JSON.')
            if not str(f.get('url','')).startswith('https://'): raise ValueError('Use uma URL HTTPS.')
            dias(float(f.get('nota',5)))
        limite=int(value.get('pecas_por_coleta',0))
        if not 0<=limite<=10:raise ValueError('Limite de produção entre 0 e 10 por coleta.')
        with self.lock: gravar_json(self.root/'fontes.json',{'fontes_padrao_versao':1,'ativo':bool(value.get('ativo')),'tiktok':bool(value.get('tiktok')),'fontes':fontes,'pecas_por_coleta':limite,'nota_minima':float(value.get('nota_minima',6))})
        return self.config()
    def itens(self):
        with self.lock:
            return sorted([json.loads(p.read_text(encoding='utf-8')) for p in (self.root/'itens').glob('*.json')],key=lambda i:i['coletado'],reverse=True)
    def adicionar(self,item):
        titulo=texto(item.get('titulo')); url=str(item.get('url','')).strip()
        if not titulo or not url.startswith(('http://','https://')): raise ValueError('Título e URL da fonte são obrigatórios.')
        nota=float(item.get('nota',5)); duracao=dias(nota)
        ident=sha256(url.split('#')[0].encode()).hexdigest()
        value={'id':ident,'titulo':titulo,'url':url,'resumo':texto(item.get('resumo')),'tags':list(dict.fromkeys(str(t).strip().lower()[:60] for t in item.get('tags',[]) if str(t).strip()))[:30], 'nota':nota,'publicado':str(item.get('publicado',''))[:100],'coletado':agora().isoformat(),'expira':(agora()+timedelta(days=duracao)).isoformat(),'fonte':texto(item.get('fonte')),'tipo':item.get('tipo','noticia')}
        imagem=str(item.get('imagem_url',''))
        value['imagem_url']=imagem if imagem.startswith('https://') else ''
        with self.lock:
            p=self.root/'itens'/f'{ident}.json'
            if p.exists(): return json.loads(p.read_text(encoding='utf-8'))
            gravar_json(p,value)
        return value
    def limpar(self,now=None):
        now=now or agora(); total=0
        with self.lock:
            for item in self.itens():
                if datetime.fromisoformat(item['expira'])<=now:
                    (self.root/'itens'/f"{item['id']}.json").unlink();total+=1
        return total
    def coletar(self,log):
        config=self.config(); erros=[]; total=0
        for fonte in config['fontes']:
            if not fonte.get('ativo',True): continue
            try:
                with requests.get(fonte['url'],timeout=(10,30),stream=True,headers={'User-Agent':'4GamersPM/1.0 RSS reader'}) as response:
                    response.raise_for_status(); data=bytearray()
                    for parte in response.iter_content(65536):
                        data.extend(parte)
                        if len(data)>4_000_000: raise ValueError('Fonte excede 4 MB.')
                if fonte['tipo']=='json':
                    parsed=json.loads(data); rows=parsed if isinstance(parsed,list) else parsed.get('itens',[])
                else:
                    root=ET.fromstring(data); rows=[]
                    for entry in list(root.findall('.//item'))+list(root.findall('.//{http://www.w3.org/2005/Atom}entry')):
                        def campo(name):
                            el=entry.find(name)
                            if el is None: el=entry.find('{http://www.w3.org/2005/Atom}'+name)
                            return (el.text or el.get('href','')) if el is not None else ''
                        imagem=next((el.get('url','') for el in entry.iter() if el.tag.split('}')[-1] in ('content','thumbnail','enclosure') and el.get('url','').startswith('https://') and (el.tag.split('}')[-1]!='enclosure' or el.get('type','').startswith('image/'))),'')
                        if not imagem:imagem=next((el.text for el in entry.iter() if el.tag.split('}')[-1]=='picture' and (el.text or '').startswith('https://')),'')
                        rows.append({'titulo':campo('title'),'url':campo('link'),'resumo':campo('description') or campo('summary'),'publicado':campo('pubDate') or campo('published'),'imagem_url':imagem})
                for item in rows[:100]:
                    self.adicionar({**item,'fonte':fonte.get('nome',fonte['url']),'nota':fonte.get('nota',5),'tags':fonte.get('tags',[])+item.get('tags',[])})
                    total+=1
                log('Fonte coletada: '+fonte.get('nome',fonte['url']))
            except (requests.RequestException,ValueError,ET.ParseError,TypeError,KeyError) as exc:
                erros.append({'fonte':fonte.get('nome',fonte['url']),'erro':str(exc)});log('Falha na fonte: '+str(exc))
        removidos=self.limpar()
        result={'data':agora().isoformat(),'processados':total,'expirados':removidos,'erros':erros}
        gravar_json(self.root/'ultima_coleta.json',result)
        if erros and not total: raise ValueError('Nenhuma fonte foi coletada: '+str(erros))
        return result
