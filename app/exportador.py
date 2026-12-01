"""Executa o exportador existente em subprocesso, adaptando seu diretório de saída.

O exportador cuida das próprias credenciais: quando o acesso vence, ele mesmo renova com o
refresh token e regrava `token.json` (é o funcionamento normal do OAuth). O app não lê,
não edita e não apaga tokens — mas também não pode impedir essa renovação, senão o
relatório falha como "token expirado" sem estar.
"""
import importlib.util
from pathlib import Path
import sys


def main():
    script, saida, inicio, fim = sys.argv[1:]
    spec = importlib.util.spec_from_file_location('pm_exportador', script)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    modulo.SAIDA = Path(saida)
    modulo.gerar(inicio, fim)


if __name__ == '__main__':
    main()
