"""Executa o exportador existente em subprocesso, adaptando seu diretório de saída."""
import importlib.util
from pathlib import Path
import sys
import os


def proteger_credenciais(script):
    root = Path(script).resolve().parent
    def audit(event, args):
        if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.fsdecode(args[0])).resolve()
            mode, flags = args[1:3]
            writing = (isinstance(mode, str) and any(c in mode for c in 'wax+')) or (isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC))
            if writing and path.parent == root and path.name.lower().startswith(('token', 'oauth', 'client_secret')):
                raise PermissionError('Renovação de token bloqueada nesta rodada. Execute o login manualmente fora do aplicativo.')
    sys.addaudithook(audit)


def main():
    script, saida, inicio, fim = sys.argv[1:]
    proteger_credenciais(script)
    spec = importlib.util.spec_from_file_location('pm_exportador', script)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    modulo.SAIDA = Path(saida)
    modulo.gerar(inicio, fim)


if __name__ == '__main__':
    main()
