document.addEventListener('alpine:init',()=>Alpine.data('producaoDemanda',()=>({
 gerente:'central',destino:'artifice',ocupado:false,erro:'',aviso:'',projetos:[],entregas:[],projeto:'',etapa:'cortes',informacoes:'',entrega:'',operacao:'coletar',produzir:false,pauta:{titulo:'',url:'',resumo:'',nota:6,tags:[]},arte:{pedido:'',tipo:'carrossel',quantidade:1,destino:'agendar',pasta:''},
 nomes:{vigilante:'Vigilante',tecelao:'Tecelão',artifice:'Artífice',despachante:'Despachante'},
 titulos:{vigilante:'Uma pauta, uma nova possibilidade.',tecelao:'Direcione a próxima edição.',artifice:'Transforme sua ideia em uma peça.',despachante:'Prepare a próxima entrega.'},
 descricoes:{vigilante:'Colete suas fontes ou registre uma pauta específica para a produção.',tecelao:'Escolha o projeto, a etapa e as orientações para o editor.',artifice:'Criação com IA, variações e exportação em PNG e PSD.',despachante:'Revisão de qualidade e distribuição dentro do cronograma.'},
 botoes:{vigilante:'Executar pesquisa / pauta',tecelao:'Executar etapa no projeto',artifice:'Gerar peças na fila',despachante:'Revisar e preparar entrega'},
 async init(){this.gerente=this.$root.dataset.gerente;this.destino=this.nomes[this.gerente]?this.gerente:'artifice';try{const draft=JSON.parse(localStorage.getItem('pm-demanda-'+this.gerente)||'null');if(draft)Object.assign(this,draft)}catch{}this.$watch('arte',()=>this.salvar());this.$watch('informacoes',()=>this.salvar());this.$watch('pauta',()=>this.salvar());try{const [p,e]=await Promise.all([api('/api/projetos'),api('/api/central/entregas')]);this.projetos=p;this.entregas=e}catch(e){this.erro=e.message}},
 salvar(){localStorage.setItem('pm-demanda-'+this.gerente,JSON.stringify({arte:this.arte,informacoes:this.informacoes,pauta:this.pauta,projeto:this.projeto,etapa:this.etapa}));},
 async executar(){if(this.ocupado)return;this.ocupado=true;this.erro='';this.salvar();try{let j;
 if(this.destino==='artifice')j=await api('/api/avulsos',{method:'POST',body:JSON.stringify(this.arte)});
 if(this.destino==='tecelao'){if(!this.projeto)throw new Error('Selecione um projeto.');const base='/api/projeto/'+encodeURIComponent(this.projeto);j=await api(base+(this.etapa==='transcrever'?'/transcrever':'/etapa/'+this.etapa),{method:'POST',body:JSON.stringify({informacoes_adicionais:this.etapa==='render'?'':this.informacoes})});}
 if(this.destino==='vigilante'){if(this.operacao==='coletar')j=await api('/api/central/coletar',{method:'POST'});else{const p=await api('/api/central/catalogo',{method:'POST',body:JSON.stringify(this.pauta)});if(this.produzir)j=await api('/api/central/pauta/'+p.id,{method:'POST'});else this.aviso='Pauta salva no catálogo do Vigilante.';}}
 if(this.destino==='despachante'){if(!this.entrega)throw new Error('Selecione uma entrega.');j=await api('/api/despachante/'+encodeURIComponent(this.entrega)+'/revisar',{method:'POST'});}
 if(j)this.aviso='Solicitação na fila. Acompanhe a execução e a conversa em Fila de jobs.';
 }catch(e){this.erro=e.message}finally{this.ocupado=false}}
})));
