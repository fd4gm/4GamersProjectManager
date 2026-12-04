"""Watchdog: novas mídias estáveis por 30s; só inventário, nunca renomeação."""
import asyncio
from pathlib import Path
import re
import time
from watchdog.observers.polling import PollingObserver
from watchdog.events import FileSystemEventHandler
from app import midias,projetos,pipeline
from app.estado import gravar_json

EXT={'.mp4','.mov','.mkv','.m4a','.wav','.mp3','.avi','.mts','.mxf'}

class Monitor:
    def __init__(self,config,jobs,data_dir):
        self.config=config;self.jobs=jobs;self.arquivo=Path(data_dir)/'notificacoes.json';self.pendentes={};self.root=None;self.observer=None;self.task=None;self.loop=None
    def avisos(self):return midias.ler(self.arquivo,{'itens':[]})
    def observar(self,path,now=None):
        if not self.root:return
        p=Path(path)
        try:rel=p.resolve().relative_to(self.root)
        except (ValueError,OSError):return
        if len(rel.parts)<3 or rel.parts[1]!='Midia' or any(s.lower() in ('proxies','.pm') or s.startswith('.') for s in rel.parts):return
        if not re.match(r'^\d{2}-\d{2}-\d{2}_',rel.parts[0]) or p.suffix.lower() not in EXT or re.match(r'^(Take\d+_|AudioRuim-)',p.name):return
        if not p.is_file():return
        stat=p.stat();signature=(stat.st_size,stat.st_mtime_ns)
        old=self.pendentes.get(str(p))
        if not old or old['assinatura']!=signature:self.pendentes[str(p)]={'assinatura':signature,'desde':time.monotonic() if now is None else now,'nome':rel.parts[0]}
    def prontos(self,now=None):
        now=time.monotonic() if now is None else now
        for path in list(self.pendentes):
            if not Path(path).is_file():self.pendentes.pop(path,None)
            else:self.observar(path,now)
        grupos={i['nome'] for i in self.pendentes.values()}
        automatico=midias.ler(self.root/'_central/automacao.json',{}).get('ativo',False) if self.root else False
        espera=120 if automatico else 30
        prontos={nome for nome in grupos if all(now-i['desde']>=espera for i in self.pendentes.values() if i['nome']==nome)}
        for path in list(self.pendentes):
            if self.pendentes[path]['nome'] in prontos:self.pendentes.pop(path)
        return prontos
    async def inventario(self,payload,log):
        root=Path(self.config.ler().projetos).resolve()
        if str(root)!=payload['raiz']:raise ValueError('Pasta de projetos mudou.')
        p=projetos.resolver(root,payload['nome'])
        result=await midias.inventariar(p)
        if not result['itens']:return
        pipeline.invalidar(p)
        data=self.avisos();data['itens']=[a for a in data['itens'] if a['projeto']!=p.name]
        data['itens'].insert(0,{'projeto':p.name,'mensagem':'Mídia nova estável: pronto para renomear.'})
        data['itens']=data['itens'][:100];gravar_json(self.arquivo,data);log(data['itens'][0]['mensagem'])
    async def executar(self):
        from app.entrada import Entrada
        entrada=Entrada()
        while True:
            try:
                root=Path(self.config.ler().projetos).resolve()
                if root!=self.root:
                    if self.observer:self.observer.stop();await asyncio.to_thread(self.observer.join,3)
                    self.root=root;self.pendentes.clear()
                    if root.is_dir():
                        monitor=self
                        class Eventos(FileSystemEventHandler):
                            def on_any_event(self,event):
                                if not event.is_directory:
                                    monitor.loop.call_soon_threadsafe(monitor.observar,getattr(event,'dest_path','') or event.src_path)
                        self.observer=PollingObserver(timeout=2);self.observer.schedule(Eventos(),str(root),recursive=True);self.observer.start()
                for nome in self.prontos():
                    automatico=midias.ler(root/'_central/automacao.json',{}).get('ativo',False)
                    if automatico:pipeline.invalidar(projetos.resolver(root,nome))
                    self.jobs.criar('tecelao' if automatico else 'inventario',{'nome':nome,'raiz':str(root)},'Mídia nova · '+nome)
                if midias.ler(root/'_central/automacao.json',{}).get('ativo',False):
                    novo=await asyncio.to_thread(entrada.verificar,root)
                    if novo:self.jobs.criar('tecelao',{'nome':novo,'raiz':str(root)},'Entrada automática · '+novo)
            except (OSError,ValueError) as exc:
                # Uma pasta Nextcloud temporariamente indisponível não derruba o servidor.
                self.erro=str(exc)
            await asyncio.sleep(2)
    async def iniciar(self):
        self.loop=asyncio.get_running_loop();self.jobs.handlers['inventario']=self.inventario;self.task=asyncio.create_task(self.executar())
    async def parar(self):
        if self.task:
            self.task.cancel()
            try:await self.task
            except asyncio.CancelledError:pass
        if self.observer:self.observer.stop();await asyncio.to_thread(self.observer.join,3)
