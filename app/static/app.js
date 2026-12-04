const statusLabel = s => ({pendente:'Na fila',rodando:'Em andamento',feito:'Concluído',erro:'Erro',cancelado:'Cancelado',aguardando_resposta:'Aguardando resposta',aguardando_confirmacao:'Aguardando confirmação'}[s] || s);
const formatDate = s => new Date(s).toLocaleString('pt-BR', {day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'});
async function api(url, options={}) {
  const response = await fetch(url, {...options, headers:{'Content-Type':'application/json','X-PM-Request':'1',...options.headers}});
  const body = await response.json();
  if (!response.ok) {
    const detail = Array.isArray(body.detail) ? body.detail.map(e=>e.msg).join('; ') : body.detail;
    throw new Error(detail || 'Não foi possível concluir a operação.');
  }
  return body;
}
// ── Sons ────────────────────────────────────────────────────────────────
// Regras: tudo que é clicável toca um som; nunca dois sons ao mesmo tempo
// (um som novo corta o anterior com um fade curto); o som do clique vem do
// elemento (data-sound="open|remove|select|none…", ou o padrão pelo tipo);
// handlers só tocam sons de RESULTADO (success/error), que substituem o clique.
const SFX_NOMES = ['click','open','remove','select','error','success','notify'];
const SFX_VOLUME = {click:.55, open:.5, remove:.4, select:.35, error:.45, success:.45, notify:.6};
const VOLUME_PADRAO = 40; // % — volume geral inicial (slider nas Configurações)
const sfx = {
  enabled:true, volume:VOLUME_PADRAO/100, ctx:null, buffers:{}, html:{}, atual:null, ultimoClique:0,
  carregar(){
    try { const v=localStorage.getItem('pm-volume'); if (v!==null && !isNaN(+v)) this.volume=Math.min(1,Math.max(0,+v/100)); } catch {}
    try { this.ctx = new (window.AudioContext||window.webkitAudioContext)(); } catch { this.ctx = null; }
    for (const nome of SFX_NOMES) {
      const url = '/assets/sfx/'+nome+'.wav';
      const el = new Audio(url); el.preload='auto'; this.html[nome]=el;
      if (this.ctx) fetch(url).then(r=>r.arrayBuffer()).then(b=>this.ctx.decodeAudioData(b)).then(buf=>{this.buffers[nome]=buf;}).catch(()=>{});
    }
  },
  definirVolume(pct){ this.volume=Math.min(1,Math.max(0,pct/100)); try { localStorage.setItem('pm-volume', String(Math.round(pct))); } catch {} },
  acordar(){ if (this.ctx && this.ctx.state==='suspended') this.ctx.resume().catch(()=>{}); },
  parar(){
    const a = this.atual; this.atual = null; if (!a) return;
    try {
      if (a.gain) { const t=this.ctx.currentTime; a.gain.gain.cancelScheduledValues(t); a.gain.gain.setValueAtTime(a.gain.gain.value,t); a.gain.gain.linearRampToValueAtTime(0,t+.03); a.src.stop(t+.035); }
      else { a.el.pause(); a.el.currentTime=0; }
    } catch {}
  },
  tocar(nome='click'){
    if (!this.enabled || !SFX_NOMES.includes(nome) || this.volume<=0) return;
    const ganho = SFX_VOLUME[nome]*this.volume;
    this.parar();
    const buf = this.buffers[nome];
    if (this.ctx && buf) {
      const iniciar = ()=>{ const src=this.ctx.createBufferSource(); const gain=this.ctx.createGain(); gain.gain.value=ganho; src.buffer=buf; src.connect(gain).connect(this.ctx.destination); src.start(); const item={src,gain}; this.atual=item; src.onended=()=>{ if(this.atual===item) this.atual=null; }; };
      if (this.ctx.state==='running') iniciar(); else this.ctx.resume().then(iniciar).catch(()=>{});
    } else {
      const el = this.html[nome]; if (!el) return;
      try { el.currentTime=0; el.volume=Math.min(1,ganho); } catch {}
      el.play().catch(()=>{}); this.atual={el};
    }
  },
  // Som do clique: no máximo um por gesto. Clicar num <label> gera um segundo clique no
  // campo dele; esse segundo evento (mesmo controle, logo em seguida) não toca de novo.
  ultimoEl:null,
  clique(nome, el){
    const agora=performance.now(), u=this.ultimoEl;
    const mesmoControle = u && el && (u===el || u.contains(el) || el.contains(u) || u.control===el || el.control===u);
    if (mesmoControle && agora-this.ultimoClique<150) return;
    this.ultimoClique=agora; this.ultimoEl=el; this.tocar(nome);
  }
};
function sound(name='click') { sfx.tocar(name); }
sfx.carregar();

const CLICAVEL = 'button, a[href], [role="button"], summary, label, input, select, textarea, dialog, [data-sound], [x-on\\:click], [\\@click]';
function somDoElemento(el) {
  if (el.dataset && el.dataset.sound) return el.dataset.sound;
  if (el.matches('dialog')) return 'click';                       // clique no fundo fecha o diálogo
  if (el.matches('.danger, .button.danger')) return 'remove';
  return 'click';
}
document.addEventListener('pointerdown', ()=>sfx.acordar(), true);
document.addEventListener('keydown', ()=>sfx.acordar(), true);
document.addEventListener('click', e=>{
  const el = e.target.closest(CLICAVEL);
  if (!el || el.matches(':disabled')) return;
  if (el.matches('dialog') && e.target!==el) return;              // só o fundo do diálogo, não o conteúdo
  const nome = somDoElemento(el);
  if (nome==='none') return;
  sfx.clique(nome, el);
});
document.addEventListener('change', e=>{ if (e.target.matches('select, input[type="checkbox"], input[type="radio"], input[type="date"]')) sfx.tocar('select'); });
document.addEventListener('htmx:responseError', ()=>window.dispatchEvent(new CustomEvent('pm-notify',{detail:{text:'Falha ao atualizar os projetos. Tente novamente.',type:'error'}})));
document.addEventListener('htmx:sendError', ()=>window.dispatchEvent(new CustomEvent('pm-notify',{detail:{text:'Sem conexão com o aplicativo. Abra novamente pelo Iniciar.bat.',type:'error'}})));
document.addEventListener('alpine:init', ()=>{
  Alpine.data('shell', ()=>({
    avisos:true,avisoTimer:null,avisoCursor:null,consultandoAvisos:false,
    async alternarAvisos(){if(window.pywebview?.api){this.avisos=!this.avisos}else if('Notification' in window&&Notification.permission!=='granted'){this.avisos=(await Notification.requestPermission())==='granted'}else{this.avisos=!this.avisos}localStorage.setItem('pm-avisos',String(this.avisos));this.notify(this.avisos?'Notificações ativadas.':'Notificações desativadas.')},
    async buscarAvisos(){if(this.consultandoAvisos)return;this.consultandoAvisos=true;try{const r=await api('/api/notificacoes'+(this.avisoCursor===null?'':'?desde='+this.avisoCursor));this.avisoCursor=r.cursor;localStorage.setItem('pm-avisos-cursor',String(r.cursor));if(this.avisos)for(const n of r.itens){this.notify(n.titulo+' · '+n.texto,n.titulo.includes('falhou')?'error':'success');if(window.pywebview?.api)await window.pywebview.api.notificar(n.titulo,n.texto);else if('Notification' in window&&Notification.permission==='granted'){const notice=new Notification(n.titulo,{body:n.texto,icon:'/assets/logo-4gamers.png',tag:'pm-'+n.id});notice.onclick=()=>{window.focus();navigatePM('/jobs')}}}}catch{}finally{this.consultandoAvisos=false}},
    destroy(){clearInterval(this.avisoTimer);clearTimeout(this.toastTimer)},
    muted:false, toast:{text:'',type:''}, toastTimer:null,
    init(){try{this.muted=localStorage.getItem('pm-muted')==='true';}catch{} sfx.enabled=!this.muted;
      window.addEventListener('pm-notify', e=>this.notify(e.detail.text,e.detail.type));try{this.avisos=localStorage.getItem('pm-avisos')!=='false';const c=localStorage.getItem('pm-avisos-cursor');if(c!==null)this.avisoCursor=Number(c)}catch{}this.buscarAvisos();this.avisoTimer=setInterval(()=>this.buscarAvisos(),5000);},
    toggleSound(){this.muted=!this.muted;if(this.muted)sfx.parar();sfx.enabled=!this.muted;try{localStorage.setItem('pm-muted',String(this.muted));}catch{} if(!this.muted)sound('click');},
    notify(text,type='success'){this.toast={text,type};sound(type==='error'?'error':'success');clearTimeout(this.toastTimer);this.toastTimer=setTimeout(()=>this.toast.text='',6500);}
  }));
  Alpine.data('painel', ()=>({
    data:'',formato:'Ads',ocupado:false,erro:'',projeto:{},tamanho:'m',modo:'grade',
    init(){try{const t=localStorage.getItem('pm-cards-tamanho');if(['p','m','g'].includes(t))this.tamanho=t;const m=localStorage.getItem('pm-cards-modo');if(['grade','lista'].includes(m))this.modo=m;}catch{}
      const sel=this.$root.querySelector('dialog select');if(sel&&sel.options.length&&![...sel.options].some(o=>o.value===this.formato))this.formato=sel.options[0].value;
      const d=new Date();this.data=[d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');},
    get nomePreview(){return this.data ? this.data.slice(2)+'_'+this.formato : 'Escolha a data';},
    guardarVisao(){try{localStorage.setItem('pm-cards-tamanho',this.tamanho);localStorage.setItem('pm-cards-modo',this.modo);}catch{}},
    menor(){this.tamanho=({g:'m',m:'p',p:'p'})[this.tamanho];this.guardarVisao();},
    maior(){this.tamanho=({p:'m',m:'g',g:'g'})[this.tamanho];this.guardarVisao();},
    alternarModo(){this.modo=this.modo==='lista'?'grade':'lista';this.guardarVisao();},
    novo(){this.erro='';this.$refs.novoDialog.showModal();},
    atualizar(){htmx.trigger(document.body,'atualizar');},
    async criar(){this.ocupado=true;this.erro='';try{const p=await api('/api/projetos',{method:'POST',body:JSON.stringify({data:this.data,formato:this.formato})});this.$refs.novoDialog.close();this.atualizar();this.notify('Projeto '+p.nome+' criado.');}catch(e){this.erro=e.message;sound('error');}finally{this.ocupado=false;}},
    async detalhes(nome){try{this.projeto=await api('/api/projetos/'+encodeURIComponent(nome));this.$refs.detalheDialog.showModal();}catch(e){this.notify(e.message,'error');}},
    async abrirPasta(nome){try{await api('/api/projetos/'+encodeURIComponent(nome)+'/abrir',{method:'POST'});}catch(e){this.notify(e.message,'error');}}
  }));
  Alpine.data('configuracoes', ()=>({
    config:{projetos:'',ferramentas:'',biblioteca:'',relatorios:'',entrada_mlabs:''},checks:null,carregando:true,ocupado:false,checando:false,sujo:false,aviso:'',
    campos:[{key:'projetos',label:'Projetos',help:'Pasta que contém seus projetos e o 1_ProjetoBase.'},{key:'ferramentas',label:'Ferramentas',help:'Scripts locais de edição, transcrição e relatórios.'},{key:'biblioteca',label:'Biblioteca',help:'Trilhas, imagens, vídeos e outros assets de produção.'},{key:'relatorios',label:'Relatórios',help:'Destino das planilhas e resumos mensais.'},{key:'entrada_mlabs',label:'Entrada mLabs · opcional',help:'Pasta de entrada usada no seu fluxo de publicação.'}],
    ferramentas:[{key:'python',label:'Python',symbol:'Py'},{key:'ffmpeg',label:'FFmpeg',symbol:'▶'},{key:'ffprobe',label:'FFprobe',symbol:'⌕'},{key:'claude',label:'Claude Code',symbol:'✳'},{key:'gpu',label:'GPU NVIDIA',symbol:'▣'},{key:'photoshop',label:'Photoshop',symbol:'Ps'}],
    volume:Math.round(sfx.volume*100),
    formatos:[],formatosAviso:'',formatosEditavel:false,excluindo:'',adicionando:false,novoFormato:{nome:'',chave:'',sigla:''},chaveEditada:false,siglaEditada:false,
    definirVolume(v,previa){sfx.definirVolume(v);if(previa)sfx.tocar('click');},
    async carregarFormatos(){try{const r=await api('/api/formatos');this.formatos=r.formatos;this.formatosAviso=r.aviso;this.formatosEditavel=r.editavel;}catch(e){this.formatosAviso=e.message;}},
    async sugerirFormato(){const nome=this.novoFormato.nome.trim();if(!nome){if(!this.chaveEditada)this.novoFormato.chave='';if(!this.siglaEditada)this.novoFormato.sigla='';return;}try{const r=await api('/api/formatos/sugestao?nome='+encodeURIComponent(nome));if(!this.chaveEditada)this.novoFormato.chave=r.chave;if(!this.siglaEditada)this.novoFormato.sigla=r.sigla;}catch{}},
    async adicionarFormato(){this.adicionando=true;try{const r=await api('/api/formatos',{method:'POST',body:JSON.stringify(this.novoFormato)});this.formatos=r.formatos;this.formatosEditavel=r.editavel;this.notify('Formato '+this.novoFormato.nome+' adicionado.');this.novoFormato={nome:'',chave:'',sigla:''};this.chaveEditada=false;this.siglaEditada=false;}catch(e){this.notify(e.message,'error');}finally{this.adicionando=false;}},
    async excluirFormato(chave){try{const nome=(this.formatos.find(f=>f.chave===chave)||{}).nome||chave;const r=await api('/api/formatos/'+encodeURIComponent(chave),{method:'DELETE'});this.formatos=r.formatos;this.excluindo='';this.notify('Formato '+nome+' excluído.');}catch(e){this.notify(e.message,'error');}},
    async init(){this.carregarFormatos();try{const v=await api('/api/config');this.config=v.config;this.aviso=v.aviso;}catch(e){this.aviso=e.message;}finally{this.carregando=false;}},
    async detectar(){try{this.config=await api('/api/config/detectar');this.sujo=true;this.checks=null;this.notify('Caminhos sugeridos. Confira e salve as alterações.');await this.verificar();}catch(e){this.notify(e.message,'error');}},
    async salvar(){this.ocupado=true;try{await api('/api/config',{method:'PUT',body:JSON.stringify(this.config)});this.sujo=false;this.aviso='';this.carregarFormatos();this.notify('Configurações salvas neste computador.');}catch(e){this.notify(e.message,'error');}finally{this.ocupado=false;}},
    async verificar(){this.checando=true;const snapshot=JSON.stringify(this.config);try{const result=await api('/api/sistema',{method:'POST',body:snapshot});if(snapshot===JSON.stringify(this.config))this.checks=result;}catch(e){this.notify(e.message,'error');}finally{this.checando=false;}}
  }));
  Alpine.data('jobsPanel', ()=>({
    orientacaoTexto:'',orientando:false,
    get resumoExecucao(){for(const line of [...this.logs].reverse()){try{const m=JSON.parse(line.mensagem);if(m.tipo==='ResultMessage'&&m.conteudo){try{const r=JSON.parse(m.conteudo);return r.observacoes||r.pergunta||m.conteudo}catch{return m.conteudo}}if(m.tipo==='AssistantMessage'&&Array.isArray(m.conteudo)){const t=m.conteudo.filter(b=>b.text).map(b=>b.text).join('\n');if(t)return t}}catch{}}return this.selecionado?.status==='rodando'?'A execução continua ativa. A porcentagem avança por etapas; aguarde o resultado validado.':''},
    get projetoSelecionado(){try{return JSON.parse(this.selecionado?.payload||'{}').nome||''}catch{return ''}},
    async enviarOrientacao(){this.orientando=true;try{this.selecionado=await api('/api/jobs/'+this.selecionado.id+'/orientacao',{method:'POST',body:JSON.stringify({texto:this.orientacaoTexto})});this.$refs.orientacao.close();this.orientacaoTexto='';this.notify('Orientação pendente para a próxima interação de ferramenta.')}catch(e){this.notify(e.message,'error')}finally{this.orientando=false}},
    respostaTexto:'',respostaAnterior:'',respondendo:false,respostaJob:'',
    duracao(s){return Math.floor(s/60)+' min'},
    estimativa(job){if(job.status!=='rodando')return '';return job.restante_segundos===null?'Estimativa: sem histórico suficiente ou prazo excedido':'Restante ≈ '+Math.max(1,Math.ceil(job.restante_segundos/60))+' min (histórico)'},
    salvarResposta(){try{localStorage.setItem('pm-resposta-'+this.respostaJob,this.respostaTexto)}catch{}},
    async abrirResposta(){try{const d=await api('/api/jobs/'+this.selecionado.id+'/resposta');this.respostaJob=this.selecionado.id;this.respostaAnterior=d.resposta;this.respostaTexto=localStorage.getItem('pm-resposta-'+this.respostaJob)||'';this.$refs.responder.showModal()}catch(e){this.notify(e.message,'error')}},
    async enviarResposta(){this.respondendo=true;try{this.salvarResposta();const j=await api('/api/jobs/'+this.respostaJob+'/resposta',{method:'POST',body:JSON.stringify({informacoes_adicionais:this.respostaTexto})});this.$refs.responder.close();this.selecionar(j);await this.carregar()}catch(e){this.notify(e.message,'error')}finally{this.respondendo=false}},
    items:[],selecionado:null,logs:[],copiando:false,logCompleto:'',ocupado:false,conectado:false,es:null,timer:null,
    async init(){await this.carregar();this.timer=setInterval(()=>this.carregar(),2500);},
    destroy(){clearInterval(this.timer);this.es?.close();},
    ativo(){return this.selecionado && ['pendente','rodando'].includes(this.selecionado.status);},
    async carregar(){try{this.items=await api('/api/jobs');if(!this.selecionado&&this.items.length)this.selecionar(this.items.find(j=>j.id===new URLSearchParams(location.search).get('job'))||this.items[0]);else if(this.selecionado){const atual=this.items.find(j=>j.id===this.selecionado.id);if(atual)this.selecionado=atual}}catch(e){this.notify(e.message,'error');}},
    selecionar(job){this.es?.close();this.logs=[];this.selecionado=job;this.conectado=false;
      const source=new EventSource('/api/jobs/'+job.id+'/eventos');this.es=source;
      source.onopen=()=>this.conectado=true;
      source.addEventListener('log',event=>{const line=JSON.parse(event.data);if(!this.logs.some(x=>x.id===line.id))this.logs.push(line);this.$nextTick(()=>{this.$refs.console.scrollTop=this.$refs.console.scrollHeight;});});
      source.addEventListener('status',event=>{const current=JSON.parse(event.data);const previous=this.selecionado.status;this.selecionado=current;this.items=this.items.map(x=>x.id===current.id?current:x);if(previous==='rodando'&&current.status==='feito')sound('success');});
      source.addEventListener('fim',()=>{source.close();this.conectado=false;});source.onerror=()=>this.conectado=false;
    },
    async criar(){this.ocupado=true;try{const job=await api('/api/jobs/teste',{method:'POST'});this.selecionar(job);await this.carregar();}catch(e){this.notify(e.message,'error');}finally{this.ocupado=false;}},
    async copiarLog(){if(!this.selecionado)return;this.copiando=true;const id=this.selecionado.id;try{const r=await api('/api/jobs/'+id+'/log');this.logCompleto=r.texto;try{await navigator.clipboard.writeText(r.texto);this.notify('Log completo copiado.')}catch{this.$refs.logCopia.showModal();await this.$nextTick();this.$refs.textoLog.select()}}catch(e){this.notify(e.message,'error')}finally{this.copiando=false}},
    async cancelar(){try{this.selecionado=await api('/api/jobs/'+this.selecionado.id+'/cancelar',{method:'POST'});await this.carregar();}catch(e){this.notify(e.message,'error');}},
    async reenviar(){try{const job=await api('/api/jobs/'+this.selecionado.id+'/reenviar',{method:'POST'});this.selecionar(job);await this.carregar();}catch(e){this.notify(e.message,'error');}}
  }));
});
document.addEventListener('alpine:init',()=>{
 Alpine.data('relatoriosPanel',()=>({mes:new Date().toISOString().slice(0,7),dados:{},erro:'',ocupado:false,timer:null,
 async init(){const id=localStorage.getItem('pm-relatorio'); if(id){try{this.dados=await api('/api/relatorios/'+id);this.poll()}catch{}}},
 async gerar(){this.erro='';try{this.dados=await api('/api/relatorios',{method:'POST',body:JSON.stringify({mes:this.mes})});localStorage.setItem('pm-relatorio',this.dados.id);this.poll()}catch(e){this.erro=e.message;sound('error')}},
 poll(){clearTimeout(this.timer);this.ocupado=Object.values(this.dados.redes||{}).some(r=>['pendente','rodando'].includes(r.status));if(this.ocupado)this.timer=setTimeout(async()=>{try{this.dados=await api('/api/relatorios/'+this.dados.id);this.poll()}catch(e){this.erro=e.message;this.ocupado=false}},1500)},
 destroy(){clearTimeout(this.timer)}
 }));
});
document.addEventListener('alpine:init',()=>Alpine.data('projetoPanel',()=>({aba:'midias',base:'',dados:{itens:[]},plano:{},erro:'',ocupado:false,pessoas:['Rodrigo','Marcos','Fellipe','Geral'],
 statusProjeto:{},etapaExecucao:'',informacoes:'',etapaManual:'renomear',arquivosManuais:'',feitoManual:false,
 async init(){this.base='/api/projeto/'+encodeURIComponent(this.$el.dataset.nome);await this.carregar();await this.atualizarEstado()},
 async atualizarEstado(){await this.acao(async()=>{this.statusProjeto=await api(this.base+'/estado')})},
 salvarRascunho(){try{localStorage.setItem('pm-instrucoes-'+this.base+'-'+this.etapaExecucao,this.informacoes)}catch{}},
 async prepararExecucao(etapa){this.etapaExecucao=etapa;let salvo=null;try{salvo=localStorage.getItem('pm-instrucoes-'+this.base+'-'+etapa)}catch{};this.informacoes=salvo??'';if(salvo===null){try{this.informacoes=(await api(this.base+'/rascunhos'))[etapa]||''}catch{}}this.$refs.execucao.showModal()},
 async executarPrompt(){this.salvarRascunho();await this.acao(async()=>{await api(this.base+(this.etapaExecucao==='transcrever'?'/transcrever':'/etapa/'+this.etapaExecucao),{method:'POST',body:JSON.stringify({informacoes_adicionais:this.informacoes})});this.$refs.execucao.close();navigatePM('/jobs')})},
 selecionarManual(){const e=this.statusProjeto.estado?.etapas?.[this.etapaManual];this.feitoManual=e?.status==='feito';this.arquivosManuais=(this.statusProjeto.resultados?.[this.etapaManual]?.arquivos||[]).join('\n')},
 async salvarManual(){await this.acao(async()=>{this.statusProjeto=await api(this.base+'/etapa-manual/'+this.etapaManual,{method:'PUT',body:JSON.stringify({feito:this.feitoManual,arquivos:this.arquivosManuais.split('\n').map(s=>s.trim()).filter(Boolean)})});})},
 async carregar(){try{this.dados=await api(this.base+'/inventario');this.plano=this.dados.plano||{}}catch(e){this.erro=e.message}},
 async acao(fn){this.erro='';this.ocupado=true;try{await fn();sound('success')}catch(e){this.erro=e.message;sound('error')}finally{this.ocupado=false}},
 async inventariar(){await this.acao(async()=>{this.dados=await api(this.base+'/inventario',{method:'POST'})})},
 pessoaNova(){const p=prompt('Nome sem acentos ou espaços');if(p&&/^[A-Za-z0-9]+$/.test(p)&&!this.pessoas.includes(p))this.pessoas.push(p)},
 nomeFinal(i){const original=i.original.normalize('NFKD').replace(/[\u0300-\u036f]/g,'').replace(/[^A-Za-z0-9_.-]/g,'');if(i.ignorar)return i.original;if(i.audio_ruim)return 'AudioRuim-NaoUsar_'+original;return 'Take'+i.take+'_'+(i.video?'Camera'+i.camera+'-'+i.foco_camera+'_':'')+(i.tem_audio?'Audio'+i.audio+'-'+i.focos_audio.join('-')+'_':'')+original},
 valido(){return this.dados.itens.length && this.dados.itens.every(i=>i.ignorar||i.audio_ruim||(i.take>0&&(!i.video||(i.camera&&i.foco_camera))&&(!i.tem_audio||(i.audio&&i.focos_audio.length))))},
 async prever(){await this.acao(async()=>{this.plano=await api(this.base+'/renomear/previa',{method:'POST',body:JSON.stringify({itens:this.dados.itens})});this.$refs.confirmacao.showModal()})},
 async aplicar(){await this.acao(async()=>{this.plano=await api(this.base+'/renomear/aplicar',{method:'POST',body:JSON.stringify({id:this.plano.id,confirmado:true})});this.$refs.confirmacao.close();await this.carregar()})},
 async desfazer(){await this.acao(async()=>{await api(this.base+'/renomear/desfazer',{method:'POST',body:JSON.stringify({id:this.plano.id})});await this.inventariar();this.plano={}})}
})));

document.addEventListener('alpine:init',()=>Alpine.data('publicacaoPanel',()=>({dados:{textos:{episodio:{}},thumbs:{}},tags:'',erro:'',principal:0,segundos:0,frame:'',convidado:'',importado:'',opcoes:{1:{Rodrigo:'',Marcos:''},2:{Rodrigo:'',Marcos:''},3:{Rodrigo:'',Marcos:''}},
 async executar(fn){this.erro='';try{await fn();sound('success')}catch(e){this.erro=e.message;sound('error')}},
 async carregar(){await this.executar(async()=>{this.dados=await api(this.base+'/publicacao');this.dados.textos.episodio??={};this.tags=(this.dados.textos.tags||[]).join(', ');this.principal=this.dados.thumbs.principal||0})},
 async rodar(e,extra={}){await this.executar(async()=>{await api(this.base+'/publicacao/'+e,{method:'POST',body:JSON.stringify(extra)});navigatePM('/jobs')})},
 async salvar(aprovado){await this.executar(async()=>{this.dados.textos.tags=this.tags.split(',').map(t=>t.trim()).filter(Boolean);this.dados.textos=await api(this.base+'/textos',{method:'PUT',body:JSON.stringify({...this.dados.textos,aprovado})})})},
 async aprovarThumb(){await this.executar(async()=>{this.dados.thumbs=await api(this.base+'/thumbs/aprovar',{method:'POST',body:JSON.stringify({principal:this.principal})})})},
 async salvarOpcoes(){await this.executar(async()=>{let v={};for(const [i,p] of Object.entries(this.opcoes))v[i]=Object.fromEntries(Object.entries(p).filter(([k,n])=>n));await api(this.base+'/thumbs/opcoes',{method:'PUT',body:JSON.stringify(v)})})},
 async extrair(){await this.executar(async()=>{this.frame=(await api(this.base+'/imagem/frame',{method:'POST',body:JSON.stringify({segundos:this.segundos})})).arquivo})},
 async importar(file){if(!file)return;await this.executar(async()=>{if(file.size>28000000)throw Error('PNG excede 28 MB');const data=await new Promise((resolve,reject)=>{let r=new FileReader();r.onload=()=>resolve(r.result.split(',')[1]);r.onerror=reject;r.readAsDataURL(file)});this.importado=(await api(this.base+'/imagem/importar',{method:'POST',body:JSON.stringify({png:data,convidado:this.convidado})})).arquivo})}
})));

document.addEventListener('alpine:init',()=>Alpine.data('agendaPanel',()=>({mes:new Date().toISOString().slice(0,7),dados:{itens:[],slots:[]},erro:'',
 async executar(fn){this.erro='';try{await fn()}catch(e){this.erro=e.message;sound('error')}},
 async carregar(){await this.executar(async()=>{this.dados=await api('/api/agenda?mes='+this.mes)})},
 dias(){if(!/^\d{4}-\d{2}$/.test(this.mes))return [];const [y,m]=this.mes.split('-').map(Number),primeiro=new Date(y,m-1,1),inicio=new Date(y,m-1,1-primeiro.getDay());return Array.from({length:42},(_,i)=>{const d=new Date(inicio);d.setDate(inicio.getDate()+i);return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')})},
 hoje(){const d=new Date();return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')},
 mover(delta){const [y,m]=this.mes.split('-').map(Number),d=new Date(y,m-1+delta,1);this.mes=d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0');this.carregar()},

 async consultar(){await this.executar(async()=>{await api('/api/agenda/consultar',{method:'POST'});navigatePM('/jobs')})},
 async salvar(item,pular=false){await this.executar(async()=>{await api('/api/agenda/'+item.id,{method:'PUT',body:JSON.stringify({...item,pular})});await this.carregar();sound('success')})},
 async aprovar(item){await this.executar(async()=>{await api('/api/agenda/'+item.id,{method:'PUT',body:JSON.stringify(item)});await api('/api/agenda/'+item.id+'/aprovar',{method:'POST'});await this.carregar();sound('success')})}
})));

document.addEventListener('alpine:init',()=>Alpine.data('bibliotecaPanel',()=>({
 tamanho:'m',modo:'grade',itens:[],busca:'',tipo:'musica',pasta:'',genero:[],vibe:[],licenca:[],pagina:1,erro:'',situacao:'',ocupado:false,
 tipos:{musica:'Músicas',sfx:'Efeitos sonoros',imagem:'Imagens',video:'Vídeos','3d':'Modelos 3D'},licencas:{livre:'Uso permitido · ver condições',protegido:'Protegida',desconhecido:'Licença não identificada'},
 init(){const tipo=new URLSearchParams(location.search).get('tipo');if(['musica','sfx','imagem','video','3d'].includes(tipo))this.tipo=tipo;try{const v=JSON.parse(localStorage.getItem('pm-biblioteca-visao')||'{}');if(['p','m','g'].includes(v.tamanho))this.tamanho=v.tamanho;if(['grade','lista'].includes(v.modo))this.modo=v.modo}catch{}},
 visao(tamanho,modo='grade'){this.tamanho=tamanho;this.modo=modo;try{localStorage.setItem('pm-biblioteca-visao',JSON.stringify({tamanho,modo}))}catch{}},
 get visual(){return ['imagem','video','personagem','3d'].includes(this.tipo)},
 primeiro(i){return ['musica','sfx'].includes(i.tipo)?(i.generos||[]):(i.temas||[])},
 segundo(i){return ['musica','sfx'].includes(i.tipo)?(i.vibes||[]):(i.usos||[])},
 evidencia(i){if(!i.pesquisado_em)return 'Tags inferidas do nome e da pasta.';return (i.fontes?.length?'Classificação com fontes citadas; consulte as condições.':'Tags inferidas pelo Claude; licença não identificada.')+' Classificado em '+i.pesquisado_em.slice(0,10)},
 normal(v){return String(v).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()},
 get categoria(){return this.itens.filter(i=>!this.tipo||i.tipo===this.tipo)},
 get pastas(){return [...new Set(this.categoria.map(i=>i.pasta||i.arquivo.split('/').slice(0,-1).join('/')))].sort()},
 get generos(){return [...new Set(this.categoria.flatMap(i=>this.primeiro(i)))].sort()},get vibes(){return [...new Set(this.categoria.flatMap(i=>this.segundo(i)))].sort()},
 get filtrados(){const termos=this.normal(this.busca).split(/\s+/).filter(Boolean);return this.categoria.filter(i=>(!this.pasta||(i.pasta||i.arquivo.split('/').slice(0,-1).join('/'))===this.pasta)&&(!this.genero.length||this.genero.some(g=>this.primeiro(i).includes(g)))&&(!this.vibe.length||this.vibe.some(v=>this.segundo(i).includes(v)))&&(!this.licenca.length||this.licenca.includes(i.copyright))&&termos.every(t=>this.normal([i.arquivo,...(i.tags||[]),...(i.generos||[]),...(i.vibes||[]),...(i.temas||[]),...(i.usos||[])].join(' ')).includes(t)))},
 get paginas(){return Math.max(1,Math.ceil(this.filtrados.length/24))},get paginaAtual(){return Math.min(this.pagina,this.paginas)},get visiveis(){return this.filtrados.slice((this.paginaAtual-1)*24,this.paginaAtual*24)},
 limpar(){this.busca=this.pasta='';this.genero=[];this.vibe=[];this.licenca=[];this.pagina=1},
 midia(i){return '/api/biblioteca/midia?arquivo='+encodeURIComponent(i.arquivo)},
 pararOutros(e){sfx.parar();this.$root.querySelectorAll('audio,video').forEach(m=>{if(m!==e.target)m.pause()})},
 async carregar(){try{const d=await api('/api/biblioteca');this.itens=d.itens;this.situacao=d.pesquisa?.mensagem||'Atualize o índice para catalogar a organização atual das pastas.'}catch(e){this.erro=e.message}},
 async indexar(){this.ocupado=true;try{await api('/api/biblioteca/indexar',{method:'POST'});navigatePM('/jobs')}catch(e){this.erro=e.message;this.ocupado=false}}
})));

document.addEventListener('alpine:init',()=>{
 Alpine.data('regrasFormato',()=>({regra:null,nova:'',aviso:'',nomes:{transcrever:'Transcrição',formato:'Identificar formato',cortes:'Edição de cortes',biblioteca:'Selecionar assets',motion:'Motion',render:'Render final',textos:'Textos',thumbs:'Thumbnails',melhores_cortes:'Melhores cortes',agendar:'Agenda'},
 selecionar(chave,formatos){const f=formatos.find(f=>f.chave===chave);this.regra=f?JSON.parse(JSON.stringify(f)):null;this.aviso=''},
 mover(i,delta){const e=this.regra.etapas.splice(i,1)[0];this.regra.etapas.splice(i+delta,0,e)},
 adicionar(){if(this.nova&&!this.regra.etapas.includes(this.nova))this.regra.etapas.push(this.nova);this.nova=''},
 async salvar(){try{await api('/api/formatos',{method:'PUT',body:JSON.stringify(this.regra)});await this.carregarFormatos();this.aviso='Regras salvas.';sound('success')}catch(e){this.aviso=e.message}}
 }));
 Alpine.data('calendarioConfig',()=>({dados:{longos:{},curtos:{}},msg:'',dias:{seg:'Seg',ter:'Ter',qua:'Qua',qui:'Qui',sex:'Sex',sab:'Sáb',dom:'Dom'},
 async carregar(){try{this.dados=(await api('/api/calendario')).dados;for(const grupo of ['longos','curtos'])for(const horarios of Object.values(this.dados[grupo]))for(const slot of horarios){slot.dias??=[slot.dia];delete slot.dia;slot.ativo??=true}}catch(e){this.msg=e.message}},
 async salvar(){try{await api('/api/calendario',{method:'PUT',body:JSON.stringify({dados:this.dados})});this.msg='Calendário salvo.';sound('success')}catch(e){this.msg=e.message}}
 }));
});
document.addEventListener('alpine:init',()=>Alpine.data('conversaProjeto',()=>({nome:'',jobs:[],id:'',mensagens:[],texto:'',erro:'',enviando:false,timer:null,async init(){this.nome=this.$el.dataset.nome;this.texto=localStorage.getItem('conversa-'+this.nome)||'';await this.carregar();this.timer=setInterval(()=>this.carregar(),5000)},destroy(){clearInterval(this.timer)},async carregar(){try{const h=await api('/api/projeto/'+encodeURIComponent(this.nome)+'/conversa');this.jobs=h.jobs;this.mensagens=h.mensagens;if(!this.id&&this.jobs.length)this.id=this.jobs[this.jobs.length-1].id}catch(e){this.erro=e.message}},async carregarMensagens(){try{this.mensagens=(await api('/api/projeto/'+encodeURIComponent(this.nome)+'/conversa')).mensagens}catch(e){this.erro=e.message}},async enviar(){this.enviando=true;this.erro='';try{const j=this.jobs.find(j=>j.id===this.id);const ativo=j.status==='rodando';const r=await api('/api/jobs/'+this.id+(ativo?'/orientacao':'/resposta'),{method:'POST',body:JSON.stringify(ativo?{texto:this.texto}:{informacoes_adicionais:this.texto})});this.texto='';localStorage.removeItem('conversa-'+this.nome);if(!ativo)this.id=r.id;await this.carregar()}catch(e){this.erro=e.message}finally{this.enviando=false}}})));
document.addEventListener('alpine:init',()=>Alpine.data('gerenteCentral',()=>({config:{ativo:false,fontes:[]},itens:[],pecas:[],busca:'',erro:'',aviso:'',brief:{slides:[{titulo:'',texto:''}],legenda:'',hashtags:[],fontes:[]},async init(){try{this.config=await api('/api/central/config');this.itens=await api('/api/central/catalogo');this.pecas=await api('/api/central/pecas');const draft=localStorage.getItem('artifice-brief');if(draft)this.brief=JSON.parse(draft)}catch(e){this.erro=e.message}},async acao(fn){this.erro='';try{await fn()}catch(e){this.erro=e.message}},async salvar(){await this.acao(async()=>{this.config=await api('/api/central/config',{method:'PUT',body:JSON.stringify(this.config)});this.aviso='Fontes salvas.'})},async coletar(){await this.acao(async()=>{await api('/api/central/coletar',{method:'POST'});this.aviso='Coleta na fila de jobs.'})},usar(i){localStorage.setItem('artifice-brief',JSON.stringify({slides:[{titulo:i.titulo,texto:i.resumo.slice(0,650)}],legenda:i.titulo,hashtags:i.tags,fontes:[i.url]}));navigatePM('/artifice')},async criar(){await this.acao(async()=>{localStorage.setItem('artifice-brief',JSON.stringify(this.brief));await api('/api/central/criar',{method:'POST',body:JSON.stringify(this.brief)});this.aviso='Produção na fila. Reabra esta página após a conclusão para ver as peças.'})},async entregar(id){await this.acao(async()=>{await api('/api/central/entregar/'+id,{method:'POST'});this.aviso='Entrega salva. A publicação aguarda conexão do Despachante.'})}})));
document.addEventListener('alpine:init',()=>Alpine.data('caixaComentarios',()=>({itens:[],config:{},estado:'',rede:'',tipo:'',desde:'',busca:'',erro:'',aviso:'',async init(){await this.carregar()},async acao(fn){this.erro='';try{await fn()}catch(e){this.erro=e.message}},async carregar(){await this.acao(async()=>{const r=await api('/api/comentarios');this.itens=r.itens;this.config=r.config})},async salvar(){await this.acao(async()=>{await api('/api/comentarios/config',{method:'PUT',body:JSON.stringify(this.config)});this.aviso='Regras salvas.'})},async atualizar(){await this.acao(async()=>{await api('/api/comentarios/atualizar',{method:'POST'});this.aviso='Atualização na fila. Reabra a página após concluir.'})},async sugerir(i){await this.acao(async()=>{await api('/api/comentarios/'+i.rede+'/'+encodeURIComponent(i.id)+'/sugerir',{method:'POST'});this.aviso='Sugestão na fila. Reabra a página após concluir.'})},async enviar(i){await this.acao(async()=>{await api('/api/comentarios/'+i.rede+'/'+encodeURIComponent(i.id)+'/enviar',{method:'POST',body:JSON.stringify({texto:i.resposta})});await this.carregar();this.aviso='Resposta registrada.'})}})));
document.addEventListener('alpine:init',()=>Alpine.data('statusCentral',()=>({itens:[],contadores:{rodando:0,erros:0,aguardando:0},gerente:'',estado:'',desde:'',erro:'',timer:null,async init(){await this.carregar();this.timer=setInterval(()=>this.carregar(),5000)},destroy(){clearInterval(this.timer)},async carregar(){try{const r=await api('/api/central/status');this.itens=r.itens;this.contadores=r.contadores}catch(e){this.erro=e.message}}})));
document.addEventListener('alpine:init',()=>Alpine.data('despachante',()=>({itens:[],cfg:{regras:[],pausado:false,ensaio:true,limite_diario:5},dias:['Segunda','Terça','Quarta','Quinta','Sexta','Sábado','Domingo'],erro:'',aviso:'',async init(){await this.carregar();this.cfg=await api('/api/despachante/config')},async carregar(){try{this.itens=await api('/api/central/entregas')}catch(e){this.erro=e.message}},async salvar(){try{if(this.cfg.regras.some(r=>!r.dias?.length||!r.redes?.length))throw new Error('Escolha pelo menos um dia e uma rede em cada regra.');this.cfg=await api('/api/despachante/config',{method:'PUT',body:JSON.stringify(this.cfg)});this.aviso='Regras salvas.'}catch(e){this.erro=e.message}},async conectar(){try{const r=await api('/api/despachante/conectar',{method:'POST'});this.cfg=r.config;this.aviso='Perfil 4Gamers conectado.'}catch(e){this.erro=e.message}},async revisar(id){try{await api('/api/despachante/'+encodeURIComponent(id)+'/revisar',{method:'POST'});this.aviso='Revisão na fila de jobs.'}catch(e){this.erro=e.message}}})));
document.addEventListener('alpine:init',()=>Alpine.data('bancosImagens',()=>({
 fonte:'pixabay',tipo:'imagem',fonteResultados:'',tipoResultados:'',consulta:'',itens:[],recentes:[],baixados:[],pesquisou:false,erro:'',aviso:'',ocupado:false,
 capacidades:{pixabay:['imagem','video'],unsplash:['imagem'],freesound:['sfx','musica'],sketchfab:['3d']},nomes:{imagem:'Imagens',video:'Vídeos',sfx:'Efeitos sonoros',musica:'Músicas', '3d':'Modelos 3D'},notas:{pixabay:'A API oferece imagens e vídeos. Outros formatos do site não estão disponíveis por esta integração.',unsplash:'Fotos sob demanda, com crédito ao fotógrafo. Limite local de 50 buscas por hora.',freesound:'Sons com licença comercial CC0 ou CC-BY. Música usa o filtro music. Alguns downloads retornam prévia HQ quando o original está indisponível.',sketchfab:'Modelos fornecidos pelo Sketchfab. Download depende da conta local conectada; confira a licença e os créditos.'},
 init(){try{this.recentes=JSON.parse(localStorage.getItem('pm-bancos-recentes')||'[]')}catch{}},
 async buscar(){if(this.ocupado)return;this.ocupado=true;this.erro='';this.pesquisou=true;try{const fonte=this.fonte,tipo=this.tipo;const r=await api('/api/bancos/buscar',{method:'POST',body:JSON.stringify({fonte,tipo,consulta:this.consulta})});this.itens=r.itens;this.fonteResultados=fonte;this.tipoResultados=tipo;this.baixados=[];this.recentes=[this.consulta,...this.recentes.filter(t=>t!==this.consulta)].slice(0,8);localStorage.setItem('pm-bancos-recentes',JSON.stringify(this.recentes));this.aviso=r.total+' resultados encontrados.'}catch(e){this.erro=e.message}finally{this.ocupado=false}},
 async baixar(i){if(this.ocupado)return;this.ocupado=true;this.erro='';try{const r=await api('/api/bancos/baixar',{method:'POST',body:JSON.stringify({fonte:this.fonteResultados,tipo:this.tipoResultados,id:String(i.id)})});this.baixados.push(String(i.id));this.aviso='Salvo e catalogado com os créditos do banco. '+(r.aviso||'')}catch(e){this.erro=e.message}finally{this.ocupado=false}}
})));


document.addEventListener('alpine:init',()=>Alpine.data('calendarioEntregas',()=>({ano:new Date().getFullYear(),mes:new Date().getMonth(),selecionado:new Date().toLocaleDateString('sv-SE'),itens:[],erro:'',get titulo(){return new Date(this.ano,this.mes,1).toLocaleDateString('pt-BR',{month:'long',year:'numeric'})},get dias(){const start=new Date(this.ano,this.mes,1);start.setDate(start.getDate()-(start.getDay()+6)%7);return Array.from({length:42},(_,i)=>{const d=new Date(start);d.setDate(d.getDate()+i);return {iso:d.toLocaleDateString('sv-SE'),numero:d.getDate(),atual:d.getMonth()===this.mes}})},noDia(iso){return this.itens.filter(p=>p.agendamento?.data.startsWith(iso))},mudar(n){const d=new Date(this.ano,this.mes+n,1);this.ano=d.getFullYear();this.mes=d.getMonth()},async init(){await this.carregar()},async carregar(){try{this.itens=await api('/api/central/entregas')}catch(e){this.erro=e.message}}})));
document.addEventListener('alpine:init',()=>Alpine.data('avulsos',()=>({dados:{pedido:'',tipo:'carrossel',quantidade:1,destino:'pasta',pasta:''},erro:'',aviso:'',ocupado:false,async gerar(){this.ocupado=true;this.erro='';try{const j=await api('/api/avulsos',{method:'POST',body:JSON.stringify(this.dados)});this.aviso='Pedido na fila: '+j.id}catch(e){this.erro=e.message}finally{this.ocupado=false}}})));


document.addEventListener('alpine:init',()=>Alpine.data('conversaAvulso',()=>({id:'',atual:'',mensagens:[],texto:'',erro:'',ocupado:false,ativo:false,timer:null,async init(){this.id=this.$el.dataset.id;this.texto=localStorage.getItem('avulso-chat-'+this.id)||'';await this.carregar();this.timer=setInterval(()=>this.carregar(),4000)},destroy(){clearInterval(this.timer)},async carregar(){try{const r=await api('/api/conversa/execucao/'+this.id);this.mensagens=r.mensagens;const j=r.jobs.at(-1);this.atual=j?.id;this.ativo=r.jobs.some(j=>['rodando','pendente'].includes(j.status))}catch(e){this.erro=e.message}},async enviar(){this.ocupado=true;try{await api('/api/jobs/'+this.atual+'/resposta-avulso',{method:'POST',body:JSON.stringify({texto:this.texto})});this.texto='';localStorage.removeItem('avulso-chat-'+this.id);await this.carregar()}catch(e){this.erro=e.message}finally{this.ocupado=false}}})));
