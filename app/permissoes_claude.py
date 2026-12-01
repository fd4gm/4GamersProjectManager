"""Limites dos jobs locais: gravação no projeto e comandos simples auditáveis."""
from pathlib import Path
import re
import shlex


def restricao(projeto, ferramenta, entrada):
    root = projeto.resolve()
    if ferramenta in ('Write','Edit','MultiEdit'):
        path = Path(entrada.get('file_path',''))
        path = (path if path.is_absolute() else root/path).resolve()
        if not path.is_relative_to(root) or path.is_relative_to(root/'Midia'):
            return 'Grave somente saídas dentro do projeto; Midia é somente leitura.'
    if ferramenta == 'Bash':
        cmd = entrada.get('command','')
        if re.search(r'[;&|<>$\n\r`]', cmd):
            return 'Execute um comando simples por chamada, sem shell, variáveis ou redirecionamentos.'
        try:
            args = shlex.split(cmd)
        except ValueError:
            return 'Comando inválido.'
        if not args:
            return 'Comando vazio.'
        exe = Path(args[0]).name.lower()
        if exe not in ('python','python.exe','ffmpeg','ffmpeg.exe','ffprobe','ffprobe.exe'):
            return 'Use somente Python, ffmpeg ou ffprobe, com caminhos absolutos.'
        if exe.startswith('python'):
            if len(args)<2 or args[1].startswith('-'):
                return 'Execute um arquivo Python; -c, -m e instalação não são permitidos neste job.'
            script = Path(args[1])
            script = (script if script.is_absolute() else root / script).resolve()
            if not script.is_file() or (not script.is_relative_to(root) and '_ferramentas' not in script.parts):
                return 'Script deve estar no projeto ou nas ferramentas existentes.'
            if any(s in script.name.lower() for s in ('login','oauth','token','exportar','agendar','publicar')):
                return 'Login, credenciais e publicação não pertencem a este job.'
            if any(a in ('-h','--help') for a in args[2:]):
                return 'Leia o script com Read para conhecer argumentos; não use ajuda em scripts posicionais.'
            if '_ferramentas' in script.parts and not any(str(root).replace('\\','/').casefold() in a.replace('\\','/').casefold() for a in args[2:]):
                return 'A execução deve indicar explicitamente a pasta de saída/projeto atual.'
        elif exe.startswith('ffmpeg'):
            if '-y' in args:
                return 'Não sobrescreva saídas. Use -n e uma versão nova.'
            if len(args)>1 and args[-1] not in ('-', 'NUL', '/dev/null'):
                output = Path(args[-1])
                output = (output if output.is_absolute() else root / output).resolve()
                if not output.is_relative_to(root) or output.is_relative_to(root/'Midia'):
                    return 'Saída ffmpeg deve ficar dentro do projeto e fora de Midia.'
    return ''


def criar_hook(projeto, receber=None):
    async def validar(entrada, tool_use_id, context):
        erro = restricao(projeto, entrada.get('tool_name',''), entrada.get('tool_input',{}))
        if erro:
            return {'hookSpecificOutput': {'hookEventName':'PreToolUse','permissionDecision':'deny','permissionDecisionReason':erro}}
        texto=receber() if receber else ''
        return {'hookSpecificOutput':{'hookEventName':'PreToolUse','additionalContext':texto}} if texto else {}
    return validar
