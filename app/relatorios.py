import calendar
from datetime import date
import json
from pathlib import Path
import re
import sys
from uuid import uuid4

from app.estado import gravar_json
from app.processos import executar

REDES = {'youtube': 'YouTube', 'instagram': 'Instagram', 'tiktok': 'TikTok'}


def periodo(mes):
    if not re.fullmatch(r'\d{4}-\d{2}', mes):
        raise ValueError('Informe o mês no formato AAAA-MM.')
    inicio = date.fromisoformat(mes + '-01')
    return inicio.isoformat(), inicio.replace(day=calendar.monthrange(inicio.year, inicio.month)[1]).isoformat()


def diagnostico(rede, erro):
    text = erro.lower()
    # Antes de olhar "token": um erro de gravação no meio da renovação também cita o token,
    # mas não é token vencido — não mandar refazer login à toa.
    if 'permissionerror' in text or 'permission denied' in text or 'acesso negado' in text:
        return 'O exportador não conseguiu gravar um arquivo (permissão negada). Confira se a pasta não está bloqueada pelo Nextcloud ou aberta em outro programa.'
    if any(x in text for x in ('token', 'oauth', 'invalid_grant', '190', 'unauthorized', 'credentials')):
        if rede == 'instagram':
            return 'Token previsto para expirar em 29/01/2027. Refazer no Graph API Explorer → Depurador → Estender e salvar em instagram/token.txt.'
        return f'Autorização ausente ou expirada. Rode python _ferramentas/{rede}/login.py.'
    return 'Confira o erro completo abaixo e a instalação das dependências do exportador.'


class Relatorios:
    def __init__(self, config, data):
        self.config, self.data = config, data / 'relatorios'

    def criar(self, mes):
        periodo(mes)
        value = {'id': uuid4().hex, 'mes': mes, 'redes': {r: {'status': 'pendente'} for r in REDES}}
        gravar_json(self.data / (value['id'] + '.json'), value)
        return value

    def ler(self, ident):
        if not re.fullmatch('[a-f0-9]{32}', ident):
            raise ValueError('Relatório inválido.')
        return json.loads((self.data / (ident + '.json')).read_text(encoding='utf-8'))

    async def resumo(self, payload, log):
        from openpyxl import load_workbook
        from app.claude_bridge import rodar_job_claude
        from pydantic import BaseModel
        class Resumo(BaseModel):
            markdown: str
        value = self.ler(payload['id'])
        dados = {}
        for rede, result in value['redes'].items():
            if result['status'] != 'feito' or not result.get('arquivo'):
                raise ValueError('Gere as três planilhas com sucesso antes do resumo.')
            workbook = load_workbook(result['arquivo'], read_only=True, data_only=True)
            try:
                dados[rede] = {sheet.title: list(sheet.values)[:250] for sheet in workbook.worksheets}
            finally:
                workbook.close()
        root = Path(self.config.ler().relatorios)
        prompt = (Path(__file__).parent / 'prompts/resumo.md').read_text(encoding='utf-8')
        result = await rodar_job_claude(root, prompt + '\n' + json.dumps(dados, ensure_ascii=False, default=str), [])
        log(f'Sessão Claude: {result.session_id}; log: {result.log}')
        if result.status != 'feito':
            raise ValueError(result.resposta)
        text = Resumo.model_validate_json(result.resposta).markdown
        output = root / ('Resumo_' + value['mes'] + '.md')
        with output.open('x', encoding='utf-8') as stream:
            stream.write(text)
        log(str(output))

    async def gerar(self, payload, log):
        value = self.ler(payload['id'])
        cfg = self.config.ler()
        inicio, fim = periodo(value['mes'])
        falhas = []
        for rede, nome in REDES.items():
            value['redes'][rede] = {'status': 'rodando'}
            gravar_json(self.data / (value['id'] + '.json'), value)
            script = Path(cfg.ferramentas) / rede / 'exportar.py'
            # Wrapper adapta apenas SAIDA, sem modificar o exportador nem suas credenciais.
            cmd = [sys.executable, '-m', 'app.exportador', str(script), str(Path(cfg.relatorios) / nome), inicio, fim]
            log(f'{nome}: {inicio} a {fim}')
            try:
                result = await executar(cmd, cwd=Path(__file__).resolve().parents[1], timeout=1800)
            except (OSError, TimeoutError) as exc:
                result = {'comando': ' '.join(map(str, cmd)), 'codigo': -1, 'stdout': '', 'stderr': str(exc)}
            result['status'] = 'feito' if result['codigo'] == 0 else 'erro'
            result['diagnostico'] = diagnostico(rede, result['stderr']) if result['codigo'] else ''
            result['arquivo'] = ''
            for line in result['stdout'].splitlines():
                if line.startswith('Planilha: '):
                    path = Path(line[10:]).resolve()
                    if path.is_relative_to(Path(cfg.relatorios).resolve()) and path.is_file():
                        result['arquivo'] = str(path)
            if not result['arquivo'] and result['codigo'] == 0:
                result.update(status='erro', diagnostico='Exportador não retornou uma planilha existente.')
            value['redes'][rede] = result
            gravar_json(self.data / (value['id'] + '.json'), value)
            log(nome + ': ' + result['status'] + '\n' + result['stdout'] + result['stderr'])
            if result['status'] == 'erro':
                falhas.append(nome)
        if falhas:
            raise ValueError('Falha em ' + ', '.join(falhas) + '. Consulte os cartões de relatório.')
