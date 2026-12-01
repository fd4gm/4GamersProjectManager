# 4Gamers Project Manager

Antes de qualquer tarefa, leia `ESPECIFICACAO.md` (a especificação completa). Trabalhe uma fase por vez (seção 12) e confira os critérios de aceite antes de avançar.

Regras rápidas:
- Antes de mexer no código, leia `MUDANCAS_CLAUDE_DESKTOP.md`: o Claude Desktop também altera este repositório e registra lá o que fez e por quê.
- Responda e escreva a interface em português.
- Tudo local: backend FastAPI só em 127.0.0.1, nada de serviço na nuvem.
- venv fica em `%LOCALAPPDATA%\4GamersPM\venv`, nunca dentro desta pasta (ela sincroniza no Nextcloud). Frontend sem build (HTMX + Alpine vendorizados).
- Reaproveite os scripts de `..\` (`_ferramentas`) em vez de reescrever.
- Toda chamada ao Claude passa por `app/claude_bridge.py`; prompts ficam em `app/prompts/`.
- Nunca sobrescreva render (versione `_vN`), nunca renomeie mídia sem log de desfazer, nunca poste no mLabs sem aprovação na tela.
- Renders e whisper na GPU (NVENC, `-hwaccel cuda`, CUDA), processos em `BELOW_NORMAL`, no máximo 2 renders pesados ao mesmo tempo.
- Python sempre com `PYTHONIOENCODING=utf-8`.
- Para testar, use o projeto `Projetos\26-11-26_Teste`, nunca um projeto de produção.
- Skill de cortes padrão: `edição-cortes-fellipe3`. Perfil mLabs: só 4Gamers. Ads e CTAs nunca vão para a fila de postagem.
- Títulos/descrições/tags de longos: skill `youtube-4gamers:publicacao-4gamers`. Thumbs: sempre 3 variações, a partir do modelo `..\..\1_ProjetoBase\Thumbs\Projeto.psd` (copiar, nunca editar o modelo), estrutura na seção 6.4.
- Curtos: skill `motion-curtos-fellipe` com referência de `Biblioteca\Videos\Referencias_ClaudeMotion` (sorteada se ninguém escolher); X1 da Sorte usa os arquivos de `ClaudeMotion` do X1 anterior.
- Formato Viral: o app não edita, só organiza.
- Nomes de pasta/arquivo sem acento, ç nem espaço (Leilão das Peças = `LDP`).
- Legenda de post dos curtos: sem emojis, curta. Thumbs vão pelo mLabs (A/B se der; senão só a escolhida + `Thumbs/Titulos-Alternativos.txt`).
- Cronograma de postagem editável nas Configurações (`regras/calendario.yaml`), sem regras condicionais.
- ChatGPT: só o projeto "Claude" (link na seção 8.4), aba Work para criações pesadas — só para imagens. Pesquisa de licença/tags da Biblioteca é pela pesquisa web do próprio Claude (`web=True` na ponte), não pelo navegador.
- Renomear mídias sempre passa pela tela de confirmação; nada do pipeline roda antes disso.
- Sons da interface (`sfx` em `app/static/app.js`): tudo que é clicável toca som, e nunca dois ao mesmo tempo. O som do clique vem do elemento (`data-sound="open|remove|select|none"`; padrão `click`, `.danger` = `remove`) e é tocado pelo listener global — handlers NÃO chamam `sound()` para o clique, só para resultado (`success`/`error`), que corta o clique. Botão novo que abre diálogo: `data-sound="open"`.
- Formatos de vídeo vêm de `app/formatos.py` (`<Projetos>/_formatos.json`, editável nas Configurações) — nunca listar formatos fixos no código ou nos templates. Links do menu usam `hx-boost` (sem recarregar a página).
- Ao terminar uma fase, atualize o README (estado atual) e as "Anotações" da fase na especificação.
- Antes de uma fase, confira a seção 14 ("Ainda falta") — se a pendência daquela fase não foi respondida, pergunte em vez de inventar.
