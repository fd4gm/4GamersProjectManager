import win32com.client
from spikes.teste_photoshop import executar_js

app = win32com.client.Dispatch("Photoshop.Application")
anterior = app.DisplayDialogs
assert executar_js(app, "'teste-ok';") == "teste-ok"
assert app.DisplayDialogs == anterior
try:
    executar_js(app, "throw new Error('erro-simulado');")
except RuntimeError as exc:
    assert "erro-simulado" in str(exc)
else:
    raise AssertionError("O erro do Photoshop não foi propagado.")
assert app.DisplayDialogs == anterior
print("Diálogos restaurados após sucesso e erro.")
print("Versão COM:", app.Version)
for expression in ["typeof app", "typeof File", "typeof SaveOptions", "typeof PNGSaveOptions",
                   "app.documents.length", "typeof app.activeDocument", "typeof app.activeDocument.close"]:
    try:
        print(expression, "=>", app.DoJavaScript(expression))
    except Exception as exc:
        print(expression, "=>", str(exc))
