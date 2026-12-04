"""Entrada global: lotes estáveis, cópia verificável e originais preservados."""
from datetime import datetime
from pathlib import Path
import shutil
import time
from uuid import uuid4
from app.estado import gravar_json
from app.midias import ler

EXT={'.mp4','.mov','.mkv','.m4a','.wav','.mp3','.avi','.mts','.mxf'}

class Entrada:
    def __init__(self):self.assinatura=None;self.desde=0
    def verificar(self,root,now=None):
        root=Path(root).resolve();inbox=root/'_Entrada'
        if not inbox.is_dir():return None
        arquivos=[p for p in sorted(inbox.rglob('*')) if p.is_file() and p.suffix.lower() in EXT and p.resolve().is_relative_to(inbox.resolve()) and not p.is_symlink()]
        historico=ler(root/'_central/entrada_processada.json',{})
        atuais={str(p):f'{p.stat().st_size}:{p.stat().st_mtime_ns}' for p in arquivos}
        for journal in root.glob('*/.pm/entrada.json'):
            for item in ler(journal,{}).get('arquivos',[]):
                if atuais.get(item.get('origem'))==item.get('assinatura'):
                    historico[item['arquivo']]=item['assinatura']
        novos=[p for p in arquivos if historico.get(p.relative_to(inbox).as_posix())!=f'{p.stat().st_size}:{p.stat().st_mtime_ns}']
        assinatura=[(str(p),p.stat().st_size,p.stat().st_mtime_ns) for p in novos]
        now=time.monotonic() if now is None else now
        if assinatura!=self.assinatura:self.assinatura=assinatura;self.desde=now;return None
        if not novos or now-self.desde<120:return None
        nome=datetime.now().strftime('%y-%m-%d')+'_Entrada-'+uuid4().hex[:8]
        temp=root/('.pm-inbox-'+uuid4().hex);temp.mkdir();dest=root/nome
        modelo=root/'1_ProjetoBase'
        if modelo.is_dir():
            if any(p.is_symlink() or p.is_junction() or not p.resolve().is_relative_to(modelo.resolve()) for p in modelo.rglob('*')):raise ValueError('Modelo contém links externos.')
            shutil.copytree(modelo,temp,dirs_exist_ok=True,ignore=shutil.ignore_patterns('.pm','*.tmp'))
        for f in ('Midia','CorteAuto','Inserts','ClaudeMotion','MelhoresCortes','Exports','Thumbs'):(temp/f).mkdir(exist_ok=True)
        copiados=[]
        for source,size,mtime in assinatura:
            p=Path(source);rel=p.relative_to(inbox);out=temp/'Midia'/rel;out.parent.mkdir(parents=True,exist_ok=True)
            if out.exists():raise ValueError('Arquivo da entrada colide com o modelo.')
            shutil.copy2(p,out)
            if (p.stat().st_size,p.stat().st_mtime_ns)!=(size,mtime) or out.stat().st_size!=size:raise ValueError('Arquivo mudou durante a cópia; aguarde estabilizar a entrada.')
            copiados.append({'origem':str(p),'arquivo':rel.as_posix(),'assinatura':f'{size}:{mtime}'})
        gravar_json(temp/'.pm/entrada.json',{'originais_preservados':True,'arquivos':copiados})
        temp.rename(dest)
        for i in copiados:historico[i['arquivo']]=i['assinatura']
        gravar_json(root/'_central/entrada_processada.json',historico)
        self.assinatura=None;return nome
