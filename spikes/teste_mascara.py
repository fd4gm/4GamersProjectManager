"""Gera máscara em coordenadas do documento usando pose e alfa do recorte."""
import argparse
import json
from pathlib import Path

import mediapipe as mp
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter


def gerar_mascara(imagem: Path, modelo: Path, saida: Path, mesa: int = 884, mesa_alfa: Path | None = None):
    rgba = Image.open(imagem).convert("RGBA")
    width, height = rgba.size
    if not 0 < mesa < height:
        raise ValueError("Linha da mesa deve estar dentro da imagem.")
    background = Image.new("RGBA", rgba.size, (128, 128, 128, 255))
    rgb = Image.alpha_composite(background, rgba).convert("RGB")
    options = mp.tasks.vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(modelo)),
        running_mode=mp.tasks.vision.RunningMode.IMAGE,
        num_poses=1,
    )
    with mp.tasks.vision.PoseLandmarker.create_from_options(options) as detector:
        result = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.asarray(rgb)))
    if not result.pose_landmarks:
        raise RuntimeError("Pose não encontrada. Revisar recorte; nenhuma máscara foi aprovada.")
    landmarks = result.pose_landmarks[0]
    mask = Image.new("L", rgba.size)
    if mesa_alfa:
        table = Image.open(mesa_alfa).convert("L")
        if table.size != rgba.size:
            raise ValueError("Mesa e pessoa devem ter as mesmas dimensões.")
        mask = ImageChops.invert(table)
    draw = ImageDraw.Draw(mask)
    if not mesa_alfa:
        draw.rectangle((0, 0, width, mesa - 1), fill=255)
    arms = []
    for indices in ((11, 13, 15), (12, 14, 16)):
        points = [landmarks[i] for i in indices]
        if min(p.visibility for p in points) < 0.5:
            continue
        xy = [(round(p.x * width), round(p.y * height)) for p in points]
        thickness = max(12, round(width * 0.10))
        draw.line(xy, fill=255, width=thickness, joint="curve")
        radius = thickness // 2
        for x, y in xy:
            draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=255)
        arms.append(xy)
    if not arms:
        raise RuntimeError("Braços sem confiança suficiente. Revisão manual necessária.")
    mask = ImageChops.multiply(mask.filter(ImageFilter.GaussianBlur(2)), rgba.getchannel("A"))
    saida.parent.mkdir(parents=True, exist_ok=True)
    if saida.exists():
        raise FileExistsError(saida)
    mask.save(saida)
    preview = rgba.copy()
    preview.putalpha(mask)
    preview.save(saida.with_name(saida.stem + "_previa.png"))
    return {"mascara": str(saida), "bracos": arms, "mesa": mesa,
            "revisao_visual_obrigatoria": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("imagem", type=Path)
    parser.add_argument("--modelo", type=Path, default=Path(__file__).parent / "modelos/pose_landmarker_full.task")
    parser.add_argument("--saida", type=Path, required=True)
    parser.add_argument("--mesa", type=int, default=884)
    args = parser.parse_args()
    print(json.dumps(gerar_mascara(args.imagem, args.modelo, args.saida, args.mesa), ensure_ascii=False))
