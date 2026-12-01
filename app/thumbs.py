"""Três variações em cópia do modelo; Photoshop nunca mostra diálogo de perfil."""
import json
import shutil
from pathlib import Path
import unicodedata
import re
from app import midias,producao
from app.estado import gravar_json

def slug(text):
    return re.sub('[^a-z0-9]+','-',unicodedata.normalize('NFKD',text).encode('ascii','ignore').decode().lower()).strip('-')[:100]

def recortes(root):
    base=Path(root)/'Imagens/ParaThumb'
    candidatos=[base/'Fotos_Rodrigo-Marcos_SemFundo',base/'GPT/PNG']
    root=next((p for p in candidatos if p.is_dir() and any(p.glob('*.png'))),None)
    if root is None: raise ValueError('Pasta de recortes sem fundo não encontrada na Biblioteca.')
    old=midias.ler(root/'_indice.json',{}).get('itens',[])
    mapa={i['arquivo']:i for i in old}
    itens=[mapa.get(p.name,{'arquivo':p.name,'pessoa':p.stem.split('_')[0],'expressao':'revisar','olhar':'revisar','bracos':'revisar','enquadramento':'revisar'}) for p in sorted(root.glob('*.png'))]
    gravar_json(root/'_indice.json',{'itens':itens})
    return root,itens

def gerar(projeto,cfg,fallback=False):
    from PIL import Image,ImageDraw,ImageFont
    from psd_tools import PSDImage
    dados=producao.contexto_producao(projeto,cfg)
    if not dados['regra']['thumbs']:raise ValueError('Formato sem thumbnails.')
    textos=midias.ler(projeto/'.pm/textos.json',{})
    if not textos.get('aprovado'):raise ValueError('Aprove os textos antes de gerar as thumbs.')
    modelo=Path(cfg.projetos)/'1_ProjetoBase/Thumbs/Projeto.psd'
    if not modelo.is_file():raise ValueError('PSD modelo não encontrado.')
    raiz=projeto/'Thumbs';raiz.mkdir(exist_ok=True)
    n=1
    while (raiz/f'v{n}').exists():n+=1
    run=raiz/f'v{n}';run.mkdir()
    psd=run/(projeto.name+'_PSD.psd');shutil.copy2(modelo,psd)
    base=PSDImage.open(modelo)
    root,itens=recortes(cfg.biblioteca)
    escolhido=midias.ler(projeto/'.pm/thumbs_opcoes.json',{})
    grupos={'X1Sorte':'X1 da Sorte','QuemSouEu':'Quem sou Eu','RespostaRapida':'Resposta Rapida','LDP':'Leilão das Peças'}
    formato=dados['regra']['chave']
    logos={'X1Sorte':'Jogo_X1DaSorte','QuemSouEu':'Jogo_QuemSouEu_Logo','RespostaRapida':'Jogo_RespostaRapida','LDP':'Jogo_Leilao'}
    matches=sorted((Path(cfg.biblioteca)/'Imagens').glob(logos.get(formato,'__ausente')+'*.png'))
    params={'psd':psd.as_posix(),'formato':formato,'categoria':grupos.get(formato,''),'elemento':matches[0].as_posix() if matches else '', 'variacoes':[]}
    for i,frase in enumerate(textos['frases_thumb'],1):
        pessoas=[]
        for nome in ('Rodrigo','Marcos'):
            opts=[a['arquivo'] for a in itens if a['pessoa']==nome]
            if not opts:raise ValueError('Recortes não encontrados: '+nome)
            arquivo=escolhido.get(str(i),{}).get(nome,opts[(i+1)%len(opts)])
            if arquivo not in opts:raise ValueError('Recorte não indexado: '+arquivo)
            pessoas.append({'nome':nome,'recorte':(root/arquivo).as_posix(),'camada':Path(arquivo).stem,
                'isolado':(run/f'Pessoa_{i}_{nome}.png').as_posix(),'mascara':(run/f'Mascara_{i}_{nome}.png').as_posix()})
        params['variacoes'].append({'frase':frase,'fundo':['Fundo Roxo Basico','Fundo Azul','Fundo Verde'][i-1],
            'png':(run/f'Thumb-{i}_{slug(formato+" "+frase)}.png').as_posix(),'pessoas':pessoas})
    if not fallback:
        import win32com.client
        from spikes.teste_photoshop import executar_js
        from spikes.teste_mascara import gerar_mascara
        model=Path(__file__).resolve().parents[1]/'spikes/modelos/pose_landmarker_full.task'
        if not model.is_file():raise ValueError('Modelo MediaPipe ausente: instale as dependências de thumbs.')
        photoshop=win32com.client.Dispatch('Photoshop.Application')
        script=Path(__file__).with_suffix('.jsx').read_text(encoding='utf-8')
        params['fase']='preparar';executar_js(photoshop,script.replace('__CONFIG__',json.dumps(params,ensure_ascii=False)))
        for i,v in enumerate(params['variacoes'],1):
            thumb=next(l for l in base if l.name==f'Thumb {i}')
            mesa=next(l for l in thumb.descendants() if l.name=='Camada 9')
            alpha=Image.new('L',base.size);alpha.paste(mesa.topil().convert('RGBA').getchannel('A'),(mesa.left,mesa.top))
            table=run/f'Mesa_{i}.png';alpha.save(table)
            for p in v['pessoas']:gerar_mascara(Path(p['isolado']),model,Path(p['mascara']),mesa_alfa=table)
        params['fase']='exportar';executar_js(photoshop,script.replace('__CONFIG__',json.dumps(params,ensure_ascii=False)))
    else:
        from psd_tools.api.layers import Group,PixelLayer
        result=PSDImage.new('RGB',(1920,1080))
        fontfile=Path('C:/Windows/Fonts/MyriadPro-Bold.otf')
        font=ImageFont.truetype(str(fontfile),84) if fontfile.exists() else ImageFont.truetype('arialbd.ttf',84)
        for i,v in enumerate(params['variacoes'],1):
            thumb=next(l for l in base if l.name==f'Thumb {i}')
            pic=thumb.composite(force=True).convert('RGBA')
            canvas=Image.new('RGBA',(1920,1080));canvas.alpha_composite(pic,(max(0,thumb.left),max(0,thumb.top)))
            d=ImageDraw.Draw(canvas);d.rectangle((0,870,1920,1080),fill='#111827');d.multiline_text((960,965),v['frase'].upper(),font=font,anchor='mm',align='center',fill='#ffe943',stroke_width=5,stroke_fill='black')
            canvas.save(v['png']);g=Group.new(result,f'Thumb {i}');PixelLayer.frompil(canvas,g,'Composição rasterizada');g.visible=i==1
        result.save(psd)
    arquivos=[Path(v['png']).relative_to(projeto).as_posix() for v in params['variacoes']]+[psd.relative_to(projeto).as_posix()]
    for arq in arquivos[:3]:
        with Image.open(projeto/arq) as img:
            if img.size!=(1920,1080):raise ValueError('Thumbnail fora de 1920x1080.')
    value={'arquivos':arquivos,'editavel':not fallback,'aprovado':False,'principal':0,
           'aviso':'Reserva rasterizada: recortes do modelo, texto rasterizado e revisão visual obrigatória.' if fallback else 'Revisar máscaras, expressões e elemento antes de aprovar.', 'opcoes':params}
    gravar_json(projeto/'.pm/thumbs.json',value);midias.estado(projeto,'thumbs','aguardando_confirmacao')
    return value

if __name__=='__main__':
    import sys
    from app.config import Configuracao
    p=Path(sys.argv[1]);cfg=Configuracao.model_validate_json(Path(sys.argv[2]).read_text(encoding='utf-8'))
    print(json.dumps(gerar(p,cfg,'--raster' in sys.argv),ensure_ascii=False))
