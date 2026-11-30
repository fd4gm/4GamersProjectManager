(function () {
    var doc = app.open(new File(__PSD__));
    try {
        var pessoa = doc.layerSets.getByName('Thumb 1').layerSets.getByName('Eles - Pessoas').artLayers.getByName('Rodrigo_002');
        var maskDoc = app.open(new File(__MASK__));
        maskDoc.channels[0].duplicate(doc);
        maskDoc.close(SaveOptions.DONOTSAVECHANGES);
        app.activeDocument = doc;
        doc.activeLayer = pessoa;
        var channel = doc.channels[doc.channels.length - 1];
        doc.selection.load(channel);
        channel.remove();
        var del = new ActionDescriptor();
        var old = new ActionReference();
        old.putEnumerated(charIDToTypeID('Chnl'), charIDToTypeID('Chnl'), charIDToTypeID('Msk '));
        del.putReference(charIDToTypeID('null'), old);
        executeAction(charIDToTypeID('Dlt '), del, DialogModes.NO);
        var make = new ActionDescriptor();
        make.putClass(charIDToTypeID('Nw  '), charIDToTypeID('Chnl'));
        var ref = new ActionReference();
        ref.putEnumerated(charIDToTypeID('Chnl'), charIDToTypeID('Chnl'), charIDToTypeID('Msk '));
        make.putReference(charIDToTypeID('At  '), ref);
        make.putEnumerated(charIDToTypeID('Usng'), charIDToTypeID('UsrM'), charIDToTypeID('RvlS'));
        executeAction(charIDToTypeID('Mk  '), make, DialogModes.NO);
        doc.selection.deselect();
        doc.save();
        doc.saveAs(new File(__PNG__), new PNGSaveOptions(), true, Extension.LOWERCASE);
        return 'Mascara aplicada e PNG exportado.';
    } finally {
        doc.close(SaveOptions.DONOTSAVECHANGES);
    }
})();
