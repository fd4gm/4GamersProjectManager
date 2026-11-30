"""Inspeciona o PSD original e testa exportação em uma cópia versionada.

Este teste cobre texto, fundo, categoria e exportação. A substituição de
recorte e a máscara continuam pendentes até a validação de pose/transformação.
"""
import argparse
import json
from pathlib import Path
import shutil
import time
from uuid import uuid4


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
    print(photoshop.DoJavaScript(script))
    print(json.dumps({"pasta": str(destino), "total_segundos": time.monotonic() - inicio,
                      "aceite_completo": False}, ensure_ascii=False))


if __name__ == "__main__":
    main()
