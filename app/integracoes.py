import json
import sys
from pathlib import Path
from app.processos import executar

async def chamar(ferramentas,acao,dados):
    result=await executar([sys.executable,Path(__file__).with_name('integracoes_worker.py'),ferramentas,acao],stdin=json.dumps(dados,ensure_ascii=False),timeout=300)
    if result['codigo']:
        # Não retransmitir stderr de SDKs externos que podem incluir URLs autenticadas.
        raise ValueError('Integração '+acao+' falhou. Confira login, permissões e disponibilidade do serviço.')
    try:return json.loads(result['stdout'])
    except ValueError as exc:raise ValueError('Resposta inválida da integração '+acao) from exc
