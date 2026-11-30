// Atua exclusivamente na cópia criada pelo teste Python.
(function () {
    function find(parent, name) {
        for (var i = 0; i < parent.layers.length; i++) {
            var layer = parent.layers[i];
            if (layer.name === name) return layer;
            if (layer.typename === 'LayerSet') {
                var found = find(layer, name);
                if (found) return found;
            }
        }
        return null;
    }
    function required(parent, name) {
        var layer = find(parent, name);
        if (!layer) throw new Error('Camada ausente: ' + name);
        return layer;
    }
    app.open(new File(__PSD__));
    var doc = app.activeDocument;
    try {
        var thumb = required(doc, 'Thumb 1');
        thumb.visible = true;
        required(doc, 'Thumb 2').visible = false;
        required(doc, 'Thumb 3').visible = false;
        var pessoa = required(required(thumb, 'Eles - Pessoas'), 'Rodrigo_002');
        doc.activeLayer = pessoa;
        var replace = new ActionDescriptor();
        replace.putPath(charIDToTypeID('null'), new File(__RECORTE__));
        executeAction(stringIDToTypeID('placedLayerReplaceContents'), replace, DialogModes.NO);
        doc.activeLayer.name = 'Rodrigo_002'; // Mantém o identificador durante a prova de conceito.
        // Exporta a pessoa nas coordenadas finais, sem a máscara antiga.
        var isolated = doc.duplicate('Pessoa_Teste');
        var isolatedThumb = required(isolated, 'Thumb 1');
        for (var a = 0; a < isolated.layers.length; a++)
            isolated.layers[a].visible = isolated.layers[a].name === 'Thumb 1';
        for (var b = 0; b < isolatedThumb.layers.length; b++)
            isolatedThumb.layers[b].visible = isolatedThumb.layers[b].name === 'Eles - Pessoas';
        var people = required(isolatedThumb, 'Eles - Pessoas');
        for (var c = 0; c < people.layers.length; c++)
            people.layers[c].visible = people.layers[c].name === 'Rodrigo_002';
        isolated.activeLayer = required(people, 'Rodrigo_002');
        var setMask = new ActionDescriptor();
        var layerRef = new ActionReference();
        layerRef.putEnumerated(charIDToTypeID('Lyr '), charIDToTypeID('Ordn'), charIDToTypeID('Trgt'));
        setMask.putReference(charIDToTypeID('null'), layerRef);
        var state = new ActionDescriptor();
        state.putBoolean(stringIDToTypeID('userMaskEnabled'), false);
        setMask.putObject(charIDToTypeID('T   '), charIDToTypeID('Lyr '), state);
        executeAction(charIDToTypeID('setd'), setMask, DialogModes.NO);
        isolated.saveAs(new File(__PERSON__), new PNGSaveOptions(), true, Extension.LOWERCASE);
        isolated.close(SaveOptions.DONOTSAVECHANGES);
        app.activeDocument = doc;
        required(thumb, 'Linha de Cima').textItem.contents = 'TESTE LOCAL';
        required(thumb, 'Linha de Baixo').textItem.contents = '\r4GAMERS';
        var fundo = required(required(thumb, 'Cenario'), 'Fundo');
        for (var i = 0; i < fundo.layers.length; i++) {
            if (fundo.layers[i].name.indexOf('Fundo ') === 0)
                fundo.layers[i].visible = fundo.layers[i].name === 'Fundo Roxo Basico';
        }
        required(fundo, 'Fundo Roxo Basico').visible = true;
        var categoria = required(thumb, 'Categoria se for Desafio');
        categoria.visible = true;
        for (var j = 0; j < categoria.layers.length; j++)
            categoria.layers[j].visible = categoria.layers[j].name === 'X1 da Sorte';
        required(categoria, 'X1 da Sorte').visible = true;
        required(thumb, 'Papéis na testa para o quem sou eu apenas').visible = false;
        doc.save();
        doc.saveAs(new File(__PNG__), new PNGSaveOptions(), true, Extension.LOWERCASE);
        return 'Recorte substituido; PNG intermediario exportado para gerar a mascara.';
    } finally {
        try { if (doc) doc.close(SaveOptions.DONOTSAVECHANGES); } catch (closeError) {}
    }
})();
