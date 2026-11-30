from pathlib import Path
import sys
from uuid import uuid4
from app import midias
from app.estado import gravar_json
from app.processos import executar


def exigir_renomeado(projeto):
    status = midias.ler(projeto / '.pm/estado.json', {}).get('etapas', {}).get('renomear', {}).get('status')
    if status != 'feito':
        raise ValueError('Confirme a renomeação antes de iniciar o pipeline.')


def melhores(itens):
    takes = {}
    for item in itens:
        if item.get('ignorar') or item.get('audio_ruim') or not item['tem_audio']:
            continue
        take = item['take']
        rank = {'Microfone': 0, 'Camera': 1, 'Celular': 2}.get(item['audio'], 3)
        if take not in takes or rank < takes[take][0]:
            takes[take] = (rank, item)
    return [v[1] for _, v in sorted(takes.items())]


def juntar(segmentos, vozes):
    for seg in segmentos:
        overlaps = [(max(0, min(seg['fim'], v['fim'])-max(seg['inicio'], v['inicio'])), v['falante']) for v in vozes]
        overlap, nome = max(overlaps, default=(0, 'Fellipe/Outro'))
        if overlap <= 0:
            nome = 'Fellipe/Outro'
        seg['falante'] = nome if nome in ('Rodrigo', 'Marcos') else 'Fellipe/Outro'
    return segmentos


async def transcrever(projeto, ferramentas, log, limite=None):
    exigir_renomeado(projeto)
    plano = midias.ler(projeto / '.pm/renomear_previa.json', {})
    if plano.get('status') != 'feito':
        raise ValueError('Registro da renomeação não está concluído.')
    itens = melhores(plano['itens'])
    if not itens:
        raise ValueError('Nenhum áudio utilizável após a renomeação.')
    run = projeto / 'CorteAuto/transcricao' / ('exec_' + uuid4().hex[:12])
    run.mkdir(parents=True)
    audios = []
    midias.estado(projeto, 'transcrever', 'rodando')
    async def rodar(cmd, **kwargs):
        result = await executar(cmd, **kwargs)
        log(result['comando'] + '\n' + result['stdout'] + result['stderr'])
        if result['codigo']:
            raise ValueError(f"Código {result['codigo']}: {result['stderr']}")
    try:
        for item in itens:
            source = midias.seguro(projeto, item['novo'])
            wav = run / (source.stem + '.wav')
            cmd = ['ffmpeg', '-v', 'error', '-n', '-i', source]
            if limite:
                cmd += ['-t', str(limite)]
            await rodar(cmd + ['-vn', '-ac', '1', '-ar', '16000', '-c:a', 'pcm_s16le', wav])
            audios.append(wav)
        await rodar([sys.executable, Path(ferramentas) / 'transcrever.py', run, *audios], env={'WHISPER_DEVICE': 'cuda'})
        await rodar([sys.executable, '-m', 'app.diarizar_gpu', str(Path(ferramentas) / 'diarizar_takes.py'), run, *audios])
        saida = []
        for wav in audios:
            voz = run / (wav.stem + '_vozes.json')
            await rodar([sys.executable, Path(ferramentas) / 'quem_fala.py', 'analisar', wav, voz])
            segmentos = midias.ler(run / (wav.stem + '_transcricao.json'), [])
            vozes = midias.ler(voz, {}).get('segmentos', [])
            saida.append({'audio': wav.name, 'segmentos': juntar(segmentos, vozes)})
        gravar_json(projeto / '.pm/transcricao.json', {'takes': saida, 'pasta': str(run), 'limite_teste': limite})
        midias.estado(projeto, 'transcrever', 'feito', pasta=str(run))
        return saida
    except BaseException as exc:
        midias.estado(projeto, 'transcrever', 'erro', erro=str(exc) or 'Cancelado')
        raise
