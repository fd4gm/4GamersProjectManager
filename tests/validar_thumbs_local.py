"""Gera três thumbs somente em cópia de teste com textos identificados como teste."""
import json
from pathlib import Path
import tempfile
from app import midias,producao,thumbs
from app.config import detectar
from app.estado import gravar_json

def main():
    cfg=detectar();p=Path(tempfile.mkdtemp(prefix='fase7_',dir=Path(cfg.projetos)/'26-11-26_Teste/.pm/validacoes'))/'26-11-26_X1Sorte';p.mkdir()
    midias.estado(p,'renomear','feito');producao.confirmar_formato(p,cfg,'X1Sorte')
    gravar_json(p/'.pm/textos.json',{'aprovado':True,'frases_thumb':['SORTE OU\nESTRATEGIA?','QUEM MONTA\nO MELHOR PC?','ESSA CARTA\nMUDA TUDO']})
    print('PROJETO',p,flush=True)
    print(json.dumps(thumbs.gerar(p,cfg),ensure_ascii=False),flush=True)

if __name__=='__main__':main()
