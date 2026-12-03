"""Peças estáticas exportáveis em PNG e PSD RGB composto, com manifesto editorial."""
from pathlib import Path
from uuid import uuid4
import struct
from PIL import Image, ImageDraw, ImageFont
from app.estado import gravar_json


def psd(im,path):
    im=im.convert('RGB');w,h=im.size
    with path.open('xb') as f:
        f.write(b'8BPS'+struct.pack('>H',1)+b'\0'*6+struct.pack('>HIIHH',3,h,w,8,3))
        f.write(struct.pack('>IIIH',0,0,0,0))
        for channel in im.split():f.write(channel.tobytes())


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
    for n,slide in enumerate(slides,1):
        im=Image.new('RGB',(1080,1350),'#0b0e17');d=ImageDraw.Draw(im)
        d.rectangle((0,0,1080,18),fill='#9980ff');d.text((72,66),'4GAMERS',font=font(30),fill='#9980ff')
        y=180
        for value,size,color in [(slide['titulo'],58,'white'),(slide.get('texto',''),34,'#c4cbe0')]:
            line=''
            for word in str(value).split():
                candidate=(line+' '+word).strip()
                if d.textlength(candidate,font=font(size))>936 and line:
                    d.text((72,y),line,font=font(size),fill=color);y+=size+16;line=word
                else:line=candidate
            if line:d.text((72,y),line,font=font(size),fill=color);y+=size+16
            y+=36
        if y>1220:raise ValueError('Texto não cabe no slide; reduza o conteúdo.')
        d.text((72,1260),f'{n:02} / {len(slides):02}',font=font(25),fill='#9980ff')
        png=pasta/f'{n:02}.png';im.save(png);psd(im,pasta/f'{n:02}.psd');arquivos.append(png.name)
    manifest={'id':pasta.name,'tipo':'carrossel' if len(slides)>1 else 'imagem','arquivos':arquivos,'legenda':str(brief.get('legenda','')),'hashtags':brief.get('hashtags',[]),'fontes':brief.get('fontes',[]),'slides':slides,'status':'pronto','psd':'RGB composto; textos editáveis no briefing.json'}
    gravar_json(pasta/'briefing.json',manifest)
    return manifest


async def criar_pauta(root,item,log):
    from pydantic import BaseModel,Field
    from app.producao import chamar
    class Slide(BaseModel):
        titulo:str=Field(min_length=1,max_length=100)
        texto:str=Field(default='',max_length=400)
    class Brief(BaseModel):
        slides:list[Slide]=Field(min_length=1,max_length=10)
        legenda:str
        hashtags:list[str]=[]
        fontes:list[str]=[]
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    value=await chamar(root,'artifice',{'pauta':item},Brief,log)
    brief=value.model_dump();brief['fontes']=[item['url']]
    return gerar(root,brief)
