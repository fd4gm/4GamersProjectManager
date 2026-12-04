"""Peças estáticas exportáveis em PNG e PSD em camadas raster, com manifesto editorial."""
from pathlib import Path
from uuid import uuid4
from PIL import Image, ImageDraw, ImageFont,ImageOps
from app.estado import gravar_json


def psd(camadas,path):
    from psd_tools import PSDImage
    documento=PSDImage.new('RGB',camadas[0][1].size)
    for nome,imagem in camadas:documento.create_pixel_layer(imagem,name=nome)
    with path.open('xb') as f:documento.save(f)


def gerar(root,brief):
    slides=brief.get('slides',[])
    if not isinstance(slides,list) or not 1<=len(slides)<=10:raise ValueError('Informe entre 1 e 10 slides.')
    for slide in slides:
        if not isinstance(slide,dict) or not str(slide.get('titulo','')).strip():raise ValueError('Cada slide precisa de título.')
        if len(str(slide.get('texto','')))>650 or len(str(slide['titulo']))>140:raise ValueError('Slide excede 140 caracteres de título ou 650 de texto.')
    pasta=Path(root)/('Post_'+uuid4().hex[:12]);pasta.mkdir(parents=True)
    def font(size):
        for name in ('C:/Windows/Fonts/segoeui.ttf','DejaVuSans.ttf'):
            try:return ImageFont.truetype(name,size)
            except OSError:pass
        return ImageFont.load_default(size=size)
    arquivos=[]
    altura=1920 if brief.get('tipo')=='story' else 1080 if brief.get('tipo')=='comunidade' else 1350
    for n,slide in enumerate(slides,1):
        im=Image.new('RGBA',(1080,altura),'#0b0e17');camadas=[('Fundo',im.copy())]
        identidade=Image.new('RGBA',im.size);d=ImageDraw.Draw(identidade)
        d.rectangle((0,0,1080,18),fill='#9980ff');d.text((72,66),'4GAMERS',font=font(30),fill='#9980ff')
        camadas.append(('Identidade',identidade));y=180
        foto=slide.get('imagem') or brief.get('imagem')
        if foto:
            with Image.open(foto) as source:imagem=ImageOps.fit(source.convert('RGBA'),(936,420))
            layer=Image.new('RGBA',im.size);layer.paste(imagem,(72,150));camadas.append(('Foto',layer));y=620
        for nome,value,size,color in [('Título',slide['titulo'],58,'white'),('Corpo',slide.get('texto',''),34,'#c4cbe0')]:
            layer=Image.new('RGBA',im.size);d=ImageDraw.Draw(layer)
            line=''
            for word in str(value).split():
                candidate=(line+' '+word).strip()
                if d.textlength(candidate,font=font(size))>936 and line:
                    d.text((72,y),line,font=font(size),fill=color);y+=size+16;line=word
                else:line=candidate
            if line:d.text((72,y),line,font=font(size),fill=color);y+=size+16
            y+=36
            camadas.append((nome,layer))
        if y>altura-130:raise ValueError('Texto não cabe no slide; reduza o conteúdo.')
        layer=Image.new('RGBA',im.size);ImageDraw.Draw(layer).text((72,altura-90),f'{n:02} / {len(slides):02}',font=font(25),fill='#9980ff');camadas.append(('Numeração',layer))
        for _,layer in camadas[1:]:im=Image.alpha_composite(im,layer)
        png=pasta/f'{n:02}.png';im.convert('RGB').save(png);psd(camadas,pasta/f'{n:02}.psd');arquivos.append(png.name)
    manifest={'id':pasta.name,'tipo':brief.get('tipo') or ('carrossel' if len(slides)>1 else 'imagem'),'arquivos':arquivos,'legenda':str(brief.get('legenda','')),'hashtags':brief.get('hashtags',[]),'fontes':brief.get('fontes',[]),'slides':slides,'status':'pronto','psd':'Camadas raster separadas; conteúdo textual editável no briefing.json'}
    gravar_json(pasta/'briefing.json',manifest)
    return manifest


async def criar_pauta(root,item,log):
    from pydantic import BaseModel,Field
    from app.codex_bridge import chamar
    class Slide(BaseModel):
        titulo:str=Field(min_length=1,max_length=100)
        texto:str=Field(default='',max_length=400)
    class Brief(BaseModel):
        slides:list[Slide]=Field(min_length=1,max_length=10)
        legenda:str
        hashtags:list[str]=[]
        fontes:list[str]=[]
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    value=await chamar(root,'carrossel',{'pauta':item},Brief,log)
    brief=value.model_dump();brief['fontes']=[item['url']]
    result=gerar(root,brief)
    from app.despachante import ler
    result['origem']={'gerente':'artifice','pasta':str(root),'session_id':ler(root/'.pm/codex_ultima_carrossel.json',{}).get('session_id')}
    gravar_json(root/result['id']/'briefing.json',result)
    return result
