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
    var doc = app.open(new File(__PSD__));
    try {
        var thumb = required(doc, 'Thumb 1');
        thumb.visible = true;
        required(doc, 'Thumb 2').visible = false;
        required(doc, 'Thumb 3').visible = false;
        required(thumb, 'Linha de Cima').textItem.contents = 'TESTE DE INTEGRACAO';
        required(thumb, 'Linha de Baixo').textItem.contents = '\r4GAMERS';
        var fundo = required(thumb, 'Fundo');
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
        doc.save();
        doc.saveAs(new File(__PNG__), new PNGSaveOptions(), true, Extension.LOWERCASE);
        return 'PNG exportado; substituicao de recorte e mascara ainda nao validadas.';
    } finally {
        doc.close(SaveOptions.DONOTSAVECHANGES);
    }
})();
