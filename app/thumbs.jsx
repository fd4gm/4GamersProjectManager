(function(){
 var cfg=__CONFIG__;
 function find(p,n){for(var i=0;i<p.layers.length;i++){var l=p.layers[i];if(l.name===n)return l;if(l.typename==='LayerSet'){var r=find(l,n);if(r)return r;}}return null;}
 function need(p,n){var r=find(p,n);if(!r)throw new Error('Camada ausente: '+n);return r;}
 function only(p,n){for(var i=0;i<p.layers.length;i++)p.layers[i].visible=p.layers[i].name===n;}
 function replace(l,path){doc.activeLayer=l;var d=new ActionDescriptor();d.putPath(charIDToTypeID('null'),new File(path));executeAction(stringIDToTypeID('placedLayerReplaceContents'),d,DialogModes.NO);}
 var doc=app.open(new File(cfg.psd));
 try{
  for(var n=1;n<=3;n++){
   var name='Thumb '+n, t=need(doc,name), v=cfg.variacoes[n-1];only(doc,name);
   if(cfg.fase==='preparar'){
    var frase=v.frase.split('\n');need(t,'Linha de Cima').textItem.contents=frase[0].toUpperCase();need(t,'Linha de Baixo').textItem.contents='\r'+frase.slice(1).join(' ').toUpperCase();
    var bg=need(need(t,'Cenario'),'Fundo');for(var b=0;b<bg.layers.length;b++)if(bg.layers[b].name.indexOf('Fundo ')===0)bg.layers[b].visible=bg.layers[b].name===v.fundo;
    var cat=need(t,'Categoria se for Desafio');cat.visible=!!cfg.categoria;if(cfg.categoria)only(cat,cfg.categoria);
    need(t,'Papéis na testa para o quem sou eu apenas').visible=cfg.formato==='QuemSouEu';
    if(cfg.elemento){var el=need(t,'Elemento Principal');for(var z=0;z<el.artLayers.length;z++)if(el.artLayers[z].kind===LayerKind.SMARTOBJECT){replace(el.artLayers[z],cfg.elemento);break;}}
    var people=need(t,'Eles - Pessoas');
    for(var p=0;p<v.pessoas.length;p++){
     var person=v.pessoas[p],l=null;for(var a=0;a<people.artLayers.length;a++)if(people.artLayers[a].name.indexOf(person.nome+'_')===0){l=people.artLayers[a];break;}
     if(!l)throw new Error('Pessoa ausente: '+person.nome);doc.activeLayer=l;executeAction(stringIDToTypeID('placedLayerMakeCopy'),undefined,DialogModes.NO);var unique=doc.activeLayer;l.remove();replace(unique,person.recorte);doc.activeLayer.name=person.camada;
     var iso=doc.duplicate('Recorte_PM');only(iso,name);var it=need(iso,name);only(it,'Eles - Pessoas');only(need(it,'Eles - Pessoas'),person.camada);iso.activeLayer=need(it,person.camada);
     var set=new ActionDescriptor(),ref=new ActionReference();ref.putEnumerated(charIDToTypeID('Lyr '),charIDToTypeID('Ordn'),charIDToTypeID('Trgt'));set.putReference(charIDToTypeID('null'),ref);var st=new ActionDescriptor();st.putBoolean(stringIDToTypeID('userMaskEnabled'),false);set.putObject(charIDToTypeID('T   '),charIDToTypeID('Lyr '),st);executeAction(charIDToTypeID('setd'),set,DialogModes.NO);
     iso.saveAs(new File(person.isolado),new PNGSaveOptions(),true,Extension.LOWERCASE);iso.close(SaveOptions.DONOTSAVECHANGES);app.activeDocument=doc;
    }
   }else{
    for(var p=0;p<v.pessoas.length;p++){
     var person=v.pessoas[p],l=need(t,person.camada),md=app.open(new File(person.mascara));md.channels[0].duplicate(doc);md.close(SaveOptions.DONOTSAVECHANGES);app.activeDocument=doc;doc.activeLayer=l;
     var ch=doc.channels[doc.channels.length-1];doc.selection.load(ch);ch.remove();
     var del=new ActionDescriptor(),old=new ActionReference();old.putEnumerated(charIDToTypeID('Chnl'),charIDToTypeID('Chnl'),charIDToTypeID('Msk '));del.putReference(charIDToTypeID('null'),old);executeAction(charIDToTypeID('Dlt '),del,DialogModes.NO);
     var mk=new ActionDescriptor(),mr=new ActionReference();mk.putClass(charIDToTypeID('Nw  '),charIDToTypeID('Chnl'));mr.putEnumerated(charIDToTypeID('Chnl'),charIDToTypeID('Chnl'),charIDToTypeID('Msk '));mk.putReference(charIDToTypeID('At  '),mr);mk.putEnumerated(charIDToTypeID('Usng'),charIDToTypeID('UsrM'),charIDToTypeID('RvlS'));executeAction(charIDToTypeID('Mk  '),mk,DialogModes.NO);doc.selection.deselect();
    }
    doc.saveAs(new File(v.png),new PNGSaveOptions(),true,Extension.LOWERCASE);
   }
  }
  only(doc,'Thumb 1');doc.save();return 'OK';
 }finally{doc.close(SaveOptions.DONOTSAVECHANGES);}
})();
