"""Inventário e renomeação confirmada com journal recuperável."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import threading
import sys
import unicodedata
from uuid import uuid4
from zoneinfo import ZoneInfo
import yaml

from app.estado import gravar_json
from app.processos import executar

EXTENSOES = {'.mp4', '.mov', '.mkv', '.m4a', '.wav', '.mp3', '.aac', '.avi'}
FUSO = ZoneInfo('America/Sao_Paulo')
LOCK = threading.RLock()


def ler(path, padrao=None):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else padrao


def estado(projeto, etapa, status, **extra):
    path = projeto / '.pm/estado.json'
    value = ler(path, {'versao': 1, 'projeto': projeto.name, 'etapas': {}})
    value.setdefault('etapas', {})[etapa] = {'status': status, **extra}
    gravar_json(path, value)


def seguro(projeto, relativo):
    path = (projeto / relativo).resolve()
    if not path.is_relative_to((projeto / 'Midia').resolve()) or 'proxies' in [p.lower() for p in path.parts]:
        raise ValueError('Arquivo fora de Midia ou em Proxies.')
    return path


def assinatura(path):
    stat = path.stat()
    return f'{stat.st_size}:{stat.st_mtime_ns}'


def slug(text):
    value = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode()
    return re.sub(r'[^A-Za-z0-9_.-]', '', value)


def agrupar(itens, tolerancia=20):
    fim, take = float('-inf'), 0
    for item in sorted(itens, key=lambda i: i['inicio']):
        if item['inicio'] > fim + tolerancia:
            take += 1
        item['take'] = take
        fim = max(fim, item['inicio'] + item['duracao'])
    return itens


def horario(path, tags):
    raw = tags.get('creation_time')
    if raw:
        try:
            value = datetime.fromisoformat(raw.replace('Z', '+00:00'))
            return (value if value.tzinfo else value.replace(tzinfo=FUSO)).timestamp()
        except ValueError:
            pass
    for pattern, fmt in [(r'VID_(\d{8}_\d{6})', '%Y%m%d_%H%M%S'), (r'(\d{2}-\d{2}-\d{4} \d{2}\.\d{2})', '%d-%m-%Y %H.%M')]:
        found = re.search(pattern, path.name)
        if found:
            return datetime.strptime(found[1], fmt).replace(tzinfo=FUSO).timestamp()
    return path.stat().st_mtime


async def inventariar(projeto, tolerancia=20):
    regras = yaml.safe_load((Path(__file__).resolve().parents[1] / 'regras/dispositivos.yaml').read_text(encoding='utf-8'))
    escolhas = ler(projeto.parent / '_preferencias_dispositivos.json', {})
    itens = []
    for path in sorted((projeto / 'Midia').rglob('*')):
        if not path.is_file() or path.suffix.lower() not in EXTENSOES or path.is_symlink():
            continue
        if 'proxies' in [p.lower() for p in path.parts] or re.match(r'^(Take\d+_|AudioRuim-NaoUsar_)', path.name):
            continue
        if not path.resolve().is_relative_to((projeto / 'Midia').resolve()):
            continue
        result = await executar(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', path], timeout=60)
        if result['codigo']:
            raise ValueError(result['stderr'])
        info = json.loads(result['stdout'])
        streams = info.get('streams', [])
        tags = {**info.get('format', {}).get('tags', {})}
        for stream in streams:
            tags.update(stream.get('tags', {}))
        video = any(s.get('codec_type') == 'video' for s in streams)
        audio = any(s.get('codec_type') == 'audio' for s in streams)
        regra = next((r for r in regras if re.match(r['padrao'], path.name, re.I)), {})
        camera = regra.get('camera', slug(tags.get('model', tags.get('com.apple.quicktime.model', '')))) if video else ''
        origem = regra.get('audio', 'Microfone' if not video else 'Camera')
        item = {'id': hashlib.sha256(str(path.relative_to(projeto)).encode()).hexdigest()[:20],
            'arquivo': path.relative_to(projeto).as_posix(), 'original': path.name, 'assinatura': assinatura(path),
            'duracao': float(info.get('format', {}).get('duration', 0)), 'inicio': horario(path, tags),
            'video': video, 'tem_audio': audio, 'camera': camera, 'audio': origem,
            'foco_camera': '', 'focos_audio': [], 'ignorar': False, 'audio_ruim': False}
        item.update(escolhas.get(camera or origem, {}))
        item['horario'] = datetime.fromtimestamp(item['inicio'], FUSO).isoformat()
        itens.append(item)
    value = {'itens': agrupar(itens, tolerancia), 'premiere': any(projeto.rglob('*.prproj'))}
    gravar_json(projeto / '.pm/inventario.json', value)
    estado(projeto, 'inventario', 'feito')
    estado(projeto, 'renomear', 'aguardando_confirmacao')
    return value


def nome_final(item):
    if item.get('ignorar'):
        return item['original']
    if item.get('audio_ruim'):
        return 'AudioRuim-NaoUsar_' + slug(item['original'])
    take = item.get('take')
    if not isinstance(take, int) or not 1 <= take <= 999:
        raise ValueError('Escolha o take de todos os arquivos.')
    partes = [f'Take{take}']
    for key in ('camera', 'audio', 'foco_camera'):
        if item.get(key) and not re.fullmatch('[A-Za-z0-9]+', item[key]):
            raise ValueError('Dispositivo e foco devem usar letras e números sem acento.')
    if item['video']:
        if not item.get('camera') or not item.get('foco_camera'):
            raise ValueError('Escolha câmera e foco.')
        partes.append('Camera' + item['camera'] + '-' + item['foco_camera'])
    if item['tem_audio']:
        focos = item.get('focos_audio', [])
        if not item.get('audio') or not focos or any(not re.fullmatch('[A-Za-z0-9]+', f) for f in focos):
            raise ValueError('Escolha origem e focos de áudio.')
        partes.append('Audio' + item['audio'] + '-' + '-'.join(dict.fromkeys(focos)))
    return '_'.join(partes + [slug(item['original'])])


def planejar(projeto, escolhas):
    with LOCK:
        base = ler(projeto / '.pm/inventario.json', {'itens': []})
        ids = {i['id']: i for i in base['itens']}
        if not ids or len(escolhas) != len(ids) or {e['id'] for e in escolhas} != set(ids):
            raise ValueError('Atualize o inventário e revise todas as linhas.')
        movimentos, destinos, itens = [], set(), []
        for escolha in escolhas:
            item = dict(ids[escolha['id']])
            item.update({k: escolha[k] for k in ('take', 'camera', 'audio', 'foco_camera', 'focos_audio', 'ignorar', 'audio_ruim') if k in escolha})
            antes = seguro(projeto, item['arquivo'])
            if assinatura(antes) != item['assinatura']:
                raise ValueError('A mídia mudou desde o inventário. Atualize antes de aplicar.')
            nome = nome_final(item)
            depois = antes.with_name(nome)
            if str(depois).casefold() in destinos or (antes != depois and depois.exists()):
                raise ValueError('Nomes de destino repetidos ou já existentes.')
            destinos.add(str(depois).casefold())
            item['novo'] = depois.relative_to(projeto).as_posix()
            itens.append(item)
            if antes != depois:
                movimentos.append({'antes': item['arquivo'], 'depois': item['novo'], 'assinatura': item['assinatura'], 'feito': False})
        plano = {'id': uuid4().hex, 'status': 'previa', 'movimentos': movimentos, 'itens': itens, 'premiere': base['premiere']}
        gravar_json(projeto / '.pm/renomear_previa.json', plano)
        return plano


def aplicar(projeto, ident):
    with LOCK:
        plano = ler(projeto / '.pm/renomear_previa.json', {})
        if plano.get('id') != ident or plano.get('status') != 'previa':
            raise ValueError('Prévia expirada. Revise novamente.')
        for item in plano['itens']:
            if assinatura(seguro(projeto, item['arquivo'])) != item['assinatura']:
                raise ValueError('Mídia alterada. Gere uma nova prévia.')
        for mov in plano['movimentos']:
            if seguro(projeto, mov['depois']).exists():
                raise FileExistsError('Destino já existe; nenhuma alteração aplicada.')
        journal = projeto / f'.pm/renomear_{ident}.json'
        plano['status'] = 'aplicando'
        gravar_json(journal, plano)
        try:
            for mov in plano['movimentos']:
                seguro(projeto, mov['antes']).rename(seguro(projeto, mov['depois']))
                mov['feito'] = True
                gravar_json(journal, plano)
        except Exception:
            plano['status'] = 'erro_parcial'
            gravar_json(journal, plano)
            gravar_json(projeto / '.pm/renomear_previa.json', plano)
            raise
        plano['status'] = 'feito'
        gravar_json(journal, plano)
        gravar_json(projeto / '.pm/renomear_previa.json', plano)
        prefs = ler(projeto.parent / '_preferencias_dispositivos.json', {})
        for i in plano['itens']:
            if not i['ignorar'] and not i['audio_ruim']:
                prefs[i['camera'] or i['audio']] = {k: i[k] for k in ('foco_camera', 'focos_audio')}
        gravar_json(projeto.parent / '_preferencias_dispositivos.json', prefs)
        from app.pipeline import invalidar
        invalidar(projeto)
        estado(projeto, 'renomear', 'feito', journal=journal.name)
        return plano


def desfazer(projeto, ident):
    with LOCK:
        if not re.fullmatch('[a-f0-9]{32}', ident):
            raise ValueError('Identificador inválido.')
        path = projeto / f'.pm/renomear_{ident}.json'
        plano = ler(path, {})
        if plano.get('status') not in ('feito', 'erro_parcial'):
            raise ValueError('Não há operação para desfazer.')
        movs = [m for m in plano['movimentos'] if m['feito']]
        for m in movs:
            if seguro(projeto, m['antes']).exists() or assinatura(seguro(projeto, m['depois'])) != m['assinatura']:
                raise ValueError('Arquivos mudaram; desfazer recusado para preservar seus dados.')
        for m in reversed(movs):
            seguro(projeto, m['depois']).rename(seguro(projeto, m['antes']))
            m['feito'] = False
            gravar_json(path, plano)
        plano['status'] = 'desfeito'
        gravar_json(path, plano)
        gravar_json(projeto / '.pm/renomear_previa.json', plano)
        from app.pipeline import invalidar
        invalidar(projeto)
        estado(projeto, 'renomear', 'aguardando_confirmacao')
        return plano


async def preview(projeto, ident, audio=False):
    item = next((i for i in ler(projeto / '.pm/inventario.json', {'itens': []})['itens'] if i['id'] == ident), None)
    if item is None:
        raise ValueError('Mídia não encontrada.')
    source = seguro(projeto, item['arquivo'])
    out = projeto / '.pm/previews' / (ident + ('.mp3' if audio else '.jpg'))
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists():
        cmd = ['ffmpeg', '-v', 'error', '-n', '-ss', str(max(0, item['duracao']/2 - (5 if audio else 0))), '-i', source]
        cmd += ['-t', '10', '-vn', '-c:a', 'libmp3lame', out] if audio else ['-frames:v', '1', '-vf', 'scale=320:-1', out]
        result = await executar(cmd, timeout=60)
        if result['codigo']:
            raise ValueError(result['stderr'])
    return out


async def sincronizar(projeto, ferramentas):
    inventario = ler(projeto / '.pm/inventario.json', {'itens': []})
    run = Path('.pm') / ('sync_' + uuid4().hex)
    pasta = projeto / run / 'audio'
    pasta.mkdir(parents=True)
    por_take = {}
    for i in inventario['itens']:
        if i['tem_audio']:
            por_take.setdefault(i['take'], []).append(i)
    nomes = {}
    for take, itens in por_take.items():
        itens.sort(key=lambda i: i['audio'] != 'Microfone')
        for n, item in enumerate(itens):
            nome = f'Take{take}_' + ('PMREF_' if n == 0 else '') + item['id']
            nomes[nome] = item
            result = await executar(['ffmpeg', '-v', 'error', '-n', '-i', seguro(projeto, item['arquivo']), '-t', '120', '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'pcm_s16le', pasta / (nome + '.wav')])
            if result['codigo']:
                raise ValueError(result['stderr'])
    result = await executar([sys.executable, Path(ferramentas) / 'sincronizar.py', projeto, run, 'PMREF'], timeout=600)
    if result['codigo']:
        for item in inventario['itens']:
            item['sync_aviso'] = 'Sincronismo não confirmado; revisar. ' + result['stderr'][-400:]
    else:
        data = ler(projeto / run / 'sincronismo.json', {})
        for take in data.values():
            for nome, valores in take['fontes'].items():
                item = nomes[nome]
                item['offset'] = valores['offset']
                item['sync_aviso'] = 'Revisar correlação baixa' if (valores.get('confianca') or 100) < 5 else ''
        inventario['sync_trecho_segundos'] = 120
    gravar_json(projeto / '.pm/inventario.json', inventario)
    return inventario
