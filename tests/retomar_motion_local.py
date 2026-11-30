import asyncio
from pathlib import Path
from app import producao,render
from app.config import detectar

async def main():
    cfg=detectar()
    p=Path(cfg.projetos)/'26-11-26_Teste/.pm/validacoes/fase6_piemor04/26-11-26_Ads'
    await producao.editar(p,cfg,'motion',print,{'retomar':'c2111b23-2efa-4907-9b6b-adf89626feb2','limite_teste':60,'nota':'Continue o trabalho existente; a leitura da folha de contato excedeu o buffer do SDK, agora corrigido. Não refaça trabalho concluído. Use só esta cópia de 60 s.'})
    print(await render.renderizar(p,print),flush=True)

if __name__=='__main__':asyncio.run(main())
