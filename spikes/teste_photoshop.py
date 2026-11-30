"""Inspeciona PSD e testa texto, fundo, recorte, máscara e PNG em cópia versionada."""
import argparse
import json
from pathlib import Path
import shutil
import time
from uuid import uuid4


def executar_js(photoshop, script):
    # Não muda as preferências de cores: silencia os diálogos só nesta chamada.
    # O Photoshop usa sua política de cor vigente para abrir a cópia.
    wrapper = (
        "(function() { var anteriores = app.displayDialogs;\n"
        "try { app.displayDialogs = DialogModes.NO; return eval(" + json.dumps(script) + ");\n"
        "} catch(e) { return 'ERRO: ' + e.message + ' LINHA: ' + e.line; }\n"
        "finally { app.displayDialogs = anteriores; } })();"
    )
    retorno = photoshop.DoJavaScript(wrapper)
    if str(retorno).startswith("ERRO:"):
        raise RuntimeError(retorno)
    return retorno


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projetos", type=Path, default=Path.home() / "Nextcloud/4Gamers/Midias/Projetos")
    parser.add_argument("--exportar", action="store_true", help="Abre somente a cópia no Photoshop e exporta PNG.")
    args = parser.parse_args()
    from psd_tools import PSDImage
    modelo = args.projetos / "1_ProjetoBase/Thumbs/Projeto.psd"
    inicio = time.monotonic()
    psd = PSDImage.open(modelo)
    layers = [{"nome": layer.name, "tipo": layer.kind, "caixa": layer.bbox,
               "mascara": layer.has_mask()} for layer in psd.descendants()]
    print(json.dumps({"tamanho": psd.size, "leitura_segundos": time.monotonic() - inicio,
                      "camadas": layers}, ensure_ascii=False, indent=2))
    if not args.exportar:
        return
    import win32com.client
    destino = args.projetos / "26-11-26_Teste/.pm/spikes" / uuid4().hex
    destino.mkdir(parents=True, exist_ok=False)
    copia = destino / "Teste_PSD.psd"
    shutil.copy2(modelo, copia)
    photoshop = win32com.client.Dispatch("Photoshop.Application")
    script = (Path(__file__).parent / "photoshop_fase0.jsx").read_text(encoding="utf-8")
    script = script.replace("__PSD__", json.dumps(copia.as_posix()))
    script = script.replace("__PNG__", json.dumps((destino / "Thumb-1_teste.png").as_posix()))
    recorte = args.projetos.parent / "Biblioteca/Imagens/ParaThumb/GPT/PNG/Rodrigo_003.png"
    if not recorte.is_file():
        raise FileNotFoundError(recorte)
    pessoa = destino / "Pessoa.png"
    script = script.replace("__RECORTE__", json.dumps(recorte.as_posix()))
    script = script.replace("__PERSON__", json.dumps(pessoa.as_posix()))
    retorno = executar_js(photoshop, script)
    print(retorno)
    from spikes.teste_mascara import gerar_mascara
    mask = destino / "Mascara.png"
    from PIL import Image
    thumb = next(layer for layer in psd if layer.name == "Thumb 1")
    table_layer = next(layer for layer in thumb.descendants() if layer.name == "Camada 9")
    table_image = table_layer.topil().convert("RGBA")
    table_alpha = Image.new("L", psd.size)
    table_alpha.paste(table_image.getchannel("A"), (table_layer.left, table_layer.top))
    table_path = destino / "Mesa_alfa.png"
    table_alpha.save(table_path)
    print(gerar_mascara(pessoa, Path(__file__).parent / "modelos/pose_landmarker_full.task", mask, mesa_alfa=table_path))
    aplicar = (Path(__file__).parent / "aplicar_mascara.jsx").read_text(encoding="utf-8")
    aplicar = aplicar.replace("__PSD__", json.dumps(copia.as_posix()))
    aplicar = aplicar.replace("__MASK__", json.dumps(mask.as_posix()))
    aplicar = aplicar.replace("__PNG__", json.dumps((destino / "Thumb-1_mascara.png").as_posix()))
    print(executar_js(photoshop, aplicar))
    print(json.dumps({"pasta": str(destino), "total_segundos": time.monotonic() - inicio,
                      "revisao_visual_obrigatoria": True}, ensure_ascii=False))


if __name__ == "__main__":
    main()
