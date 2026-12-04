# Mudanças feitas pelo Claude Desktop

Registro para o Claude do VS Code (e para o Rodrigo) saber o que o Claude Desktop mexeu neste repositório. **Leia antes de mexer nos arquivos citados.** As entradas mais novas ficam em cima. Quem mudar algo daqui em diante pelo Desktop acrescenta uma entrada nova.

---

## 04/12/2026 — MCPs novos fora do repositório (para o app usar)

Nada mudou no código deste repositório. Mudou em `_ferramentas` (Nextcloud):
- **MCP `imagens-livres`** (escopo user do Claude Code): `_ferramentas/imagens_livres/il_core.py` + `mcp_imagens_livres.py`. Tools `buscar_imagens` (filtro `transparente` para PNG), `buscar_videos`, `baixar_imagem`, `baixar_video`. Fonte: Pixabay (chave em `pixabay_key.txt`, licença comercial livre). Salva em `Biblioteca/Imagens/livres/pixabay` e `Biblioteca/Videos/livres/pixabay` como `<descricao>_pxb<id>.<ext>`, com `_fontes.json/_fontes.csv` (fonte, autor, tags, licença). **Para o catálogo da Biblioteca:** ler o `_fontes.json` ao indexar e usar essas tags/licença (licença = livre comprovada, `origem_tags='pixabay'`), sem gastar pesquisa web nesses arquivos.
- **YouTube comentários** no MCP `youtube-4gamers`: `listar_comentarios(video_id, so_sem_resposta)` e `responder_comentario(comentario_id, texto)` em `yt_comentarios.py`, com login **separado** (`login_comentarios.py` → `token_comentarios.json`, escopo `youtube.force-ssl`). O `token.json` dos relatórios não foi tocado. Antes do login, as tools devolvem um erro claro pedindo para rodar o login.
- **Unsplash** (mesmo MCP): `buscar_fotos_unsplash`, `baixar_foto_unsplash` → `Biblioteca/Imagens/livres/unsplash/<desc>_uns<id>.jpg`. App "4Gamers Biblioteca" (demo, 50 req/h), chave em `unsplash_access_key.txt`. Ao baixar, chama o `download_location` (exigido) e grava o crédito "Foto de X no Unsplash" com utm em `_fontes.json`. As diretrizes deles proíbem uso automatizado em massa: no app, só busca pedida por pessoa ou peça específica; a produção automática usa o Pixabay. Testado: busca e download real (4000×3000).
- Testado: busca e download reais no Pixabay (para pasta temporária); import do MCP do YouTube e mensagem de falta de login. Nenhum comentário foi respondido e nada foi postado.
- Decisões e tabela "onde cada coisa é postada": ver a seção "Decisões do Rodrigo e capacidades confirmadas (04/12, tarde)" no RETORNO_CODEX_PARA_CLAUDE.md.

---

## 01/12/2026 (tarde) — Resposta ao RETORNO_CODEX_PARA_CLAUDE.md: stderr + nova tentativa

Das 6 recomendações do Codex, fiz as 2 que destravam os 46 SFX restantes (itens 1, 2 e parte do 5):
- `app/claude_bridge.py`: callback `stderr` do SDK (`ClaudeAgentOptions.stderr`, existe na versão instalada). Guarda as últimas 40 linhas; numa exceção, as últimas 15 vão junto com o erro, em `resultado.resposta` (e, por isso, no JSONL e no log do job). Nada de token passa por ali.
- `app/catalogo_ia.py`: `TENTATIVAS=3` / `ESPERA=20s`. Só repete **queda de processo** (`falha_de_processo`: `ProcessError`, `CLIConnectionError`, `CLIJSONDecodeError` ou "exit code"). Timeout, resposta inválida, `indisponivel` e erros de login **não** repetem. A mensagem de erro final diz o lote e quantos já estavam salvos.
- Testes: `test_queda_de_processo_tenta_de_novo_e_retoma` (falha no 2º lote, repete, termina, e a 2ª execução não chama o Claude) e `test_erro_que_nao_e_queda_nao_repete`. 61 passando.
- **Não rodei** a retomada real dos 46 SFX: fica para o Rodrigo clicar em "Atualizar índice". Os 140 resultados salvos estão preservados (só pendentes vão para a pesquisa).

**Ficam para o Codex** (itens 3, 4 e 6 do retorno): progresso real por lote na Fila de jobs, diagnóstico na interface sem citar navegador, e separar "fonte encontrada" de "tags inferidas" no índice/tela.

---

## 01/12/2026 — Pesquisa da Biblioteca: do ChatGPT para a pesquisa web do próprio Claude

**Problema:** "Atualizar índice" falhava na etapa "Pesquisa GPT". O job pedia ao Claude (pelo SDK) para abrir o ChatGPT no navegador, mas:
- o navegador embutido do Claude Desktop **não existe** para o Claude chamado pelo SDK (é exclusivo das sessões do app Desktop);
- o Claude in Chrome só funciona com o Chrome aberto e a extensão conectada àquela sessão. No teste, deu `Browser extension is not connected`. Não serve para um job automático.

**Decisão do Rodrigo:** se não der pelo navegador, o próprio Claude pesquisa na internet e decide.

**O que mudou:**
- `app/claude_bridge.py`: novo parâmetro `web=True` em `rodar_job_claude`. Ele libera **só** `WebSearch` e `WebFetch` (além de ToolSearch/Skill/Read) e aumenta `max_turns` para 80. Nada mais muda na ponte.
- `app/catalogo_ia.py`: reescrito. Pesquisa com `['WebSearch','WebFetch']`, `web=True`, sem `chrome`. Lotes de 10, salvando o índice a cada lote (se parar, a próxima atualização continua de onde parou). Sem a exigência de URL de conversa do chatgpt.com. `origem_tags='pesquisa_web'`.
- **Só `musica` e `sfx` vão para a web** (`TIPOS_PESQUISADOS`). Imagens, vídeos, personagens e 3D continuam com as tags tiradas do nome e da pasta. O índice tem 3.768 itens, 3.429 deles imagens: pesquisar tudo custaria horas e cota, e a licença de imagem não se descobre pelo nome.
- `app/prompts/catalogo.md`: prompt novo, em pt-BR, para pesquisar a fonte oficial e decidir `livre`/`protegido`/`desconhecido` com fontes e condições. Continua valendo a regra: nunca marcar `livre` sem fonte verificável. `aplicar()` ainda força `desconhecido` quando não há fonte https ou condições.
- `app/templates/biblioteca.html`: o rótulo "Pesquisa GPT: …" virou "Pesquisado na internet em AAAA-MM-DD".
- `tests/test_catalogo.py`: novo teste (só música/sfx vão para a web; o resultado é aplicado).

**Validado:** 59 testes passando. Um lote real com 2 músicas da Biblioteca, numa pasta temporária, deu certo: "Kevin MacLeod – Carefree" → `livre` (CC BY 4.0, crédito obrigatório, fonte incompetech); "Bag Raiders – Shooting Stars" → `protegido` (gravadora Modular, sem licença aberta). O índice real da Biblioteca **não** foi pesquisado ainda: isso roda quando o Rodrigo clicar em "Atualizar índice" (~19 lotes, 186 músicas/efeitos).

**Para o VS Code:** a seção 8.4 da especificação (ChatGPT) continua valendo para **imagens** (convidados, PNGs). Para pesquisa de licença e tags, use esta pesquisa web, não o navegador.

---

## 01/12/2026 — Relatório do YouTube falhava como "token expirado"

**Problema:** o cartão do YouTube mostrava "Autorização ausente ou expirada", mas o login estava bom. Duas causas:
1. `app/exportador.py` tinha um *audit hook* (`proteger_credenciais`), criado na rodada automática, que proibia gravar qualquer `token*`. O `yt_core.py` precisa regravar o `token.json` toda vez que renova o acesso (o acesso dura ~1 h; é o OAuth normal). A renovação era bloqueada.
2. O próprio `token.json` estava como somente leitura, com uma regra que negava gravação para os usuários do PC, aplicada em 30/11 às 16:38 (provável bloqueio de arquivo do Nextcloud). O Rodrigo desbloqueou pelo Nextcloud.

**O que mudou:**
- `app/exportador.py`: removido o `proteger_credenciais`. O app continua sem ler, editar ou apagar tokens; só deixa o script do exportador renovar o próprio acesso.
- `app/relatorios.py` (`diagnostico`): "permissão negada ao gravar" é verificado **antes** de "token" e gera uma mensagem própria (pasta bloqueada pelo Nextcloud ou arquivo aberto em outro programa), em vez de mandar refazer o login à toa.
- `tests/test_relatorios_diagnostico.py`: 2 testes novos.

**Validado:** exportador do YouTube de novembro/2026 gerou a planilha com 22 vídeos e renovou o token normalmente.

**Para o VS Code:** não recoloque bloqueio de escrita em tokens. A regra "nunca mexer em tokens" vale para o app e para o Claude (não abrir, editar nem apagar), não para os scripts de `_ferramentas`, que precisam renovar o próprio acesso.

---

## Lembrete operacional
Mudou código Python → o servidor precisa ser reiniciado (fechar a janela não reinicia, de propósito, para não matar jobs). Reinicie só sem job rodando.
