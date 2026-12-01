# 4Gamers Project Manager — Especificação para vibe code

> Documento-guia para construir o app no VS Code com o Claude Code, fase por fase.
> Fonte original das ideias: `Obsidian/Trabalho/4GamersProjectManager.md`. Escrito em 30/11/2026; decisões da seção 14 respondidas no mesmo dia.
> **Para o Claude:** leia este arquivo inteiro antes de qualquer tarefa. Trabalhe UMA fase por vez (seção 12) e só avance quando os critérios de aceite da fase passarem.

---

## 1. O que o app faz (em uma frase)

Um painel local que pega uma pasta de projeto com as mídias brutas e, com poucos cliques, **renomeia (com a gente escolhendo take/câmera/áudio) → transcreve → identifica o formato → corta → escolhe trilhas/inserts → faz motion → renderiza → faz thumbs, título e descrição → gera cortes → agenda no mLabs (só 4Gamers)**, e tem um botão de **relatório mensal** de YouTube, Instagram e TikTok.

## 2. Princípios (não negociáveis)

1. **Tudo local.** Nada vai para servidor próprio ou nuvem. A única coisa que sai do PC é o vídeo enviado ao mLabs no agendamento (e as consultas de métricas às APIs das redes).
2. **O "cérebro" é o Claude Code instalado no PC.** O app não tem chave de API própria: ele chama o Claude Code local (mesmo login, mesmos plugins/skills e MCPs já configurados).
3. **Código determinístico primeiro, Claude só para decisão.** Renomear, ler metadados, transcrever, sincronizar e renderizar são scripts Python. O Claude entra onde precisa de julgamento: identificar o formato, quem é o foco, o que cortar, que trilha usar, motion, legendas de post.
4. **Reaproveitar o que já existe** em `_ferramentas` (transcrever.py, sincronizar.py, diarizar_takes.py, autocorte_v4.py, render_completo.py, exportadores de youtube/instagram/tiktok) e as skills/plugins já instalados. Não reescrever o que funciona.
5. **Funciona em qualquer PC** que tenha a estrutura de pastas do Nextcloud + Python + ffmpeg + Claude Code. Os caminhos ficam em Configurações.
6. **Nada destrutivo sem volta.** Renomear gera log de desfazer. Render sempre versionado (`_v1`, `_v2`…), nunca sobrescreve. Postar no mLabs **sempre** pede confirmação na tela.
7. **GPU sempre que der** (RTX 3060): NVENC no encode, `-hwaccel cuda` no decode, whisper em CUDA, processos em prioridade `BELOW_NORMAL`, no máximo 2 renders pesados em paralelo.

## 3. Por que não dá para ser só um site/PWA (decisão de arquitetura)

Um site puro no navegador **não consegue** rodar ffmpeg, Python, nem chamar o Claude Code, e só acessa pastas que o usuário escolhe a cada vez. Então:

- **Backend local em Python** (FastAPI) rodando em `http://127.0.0.1:8765` — só escuta no próprio PC, não é "servidor" na internet.
- **Frontend web** servido por esse backend, aberto como janela de app (`msedge --app=http://127.0.0.1:8765`) e instalável como PWA (manifest + ícone) para ficar com cara de aplicativo.
- **Ponte com o Claude** via `claude-agent-sdk` (Python), que dirige o Claude Code instalado. Alternativa de reserva: `claude -p ... --output-format stream-json` via subprocess.

Por que Python e não Node/Electron: todas as ferramentas atuais já são Python, então o backend importa/chama elas direto, sem ponte.

```
[Janela do app (Edge --app / PWA)]
        │  HTTP + SSE (logs ao vivo)
        ▼
[Backend FastAPI 127.0.0.1:8765] ──► scripts de _ferramentas (python, ffmpeg, whisper, pyannote)
        │                          ──► watchdog nas pastas de projeto
        ▼
[claude-agent-sdk] ──► Claude Code local ──► skills/plugins (cortes, motion, melhores cortes)
                                         ──► MCPs (mLabs, youtube-4gamers, instagram-4gamers, tiktok-social)
```

## 4. Stack

| Camada | Escolha | Motivo |
|---|---|---|
| Backend | Python 3.12 + FastAPI + uvicorn | já é o ambiente da máquina |
| Tarefas longas | fila própria em thread/asyncio + SQLite (`jobs.db`) | sem Redis/Celery, simples |
| Logs ao vivo | Server-Sent Events (SSE) | mais simples que WebSocket |
| Frontend | HTML + **HTMX** + **Alpine.js** + CSS próprio (arquivos vendorizados em `static/vendor/`) | **sem build**, sem `node_modules` sincronizando no Nextcloud |
| Vigiar pastas | `watchdog` | detectar mídia nova / sync do Nextcloud terminado |
| Mídia | ffmpeg/ffprobe (já instalados), scripts de `_ferramentas` | |
| Claude | `claude-agent-sdk` (Python) → Claude Code 2.x instalado | usa login e plugins do usuário |
| Config | `%APPDATA%\4GamersPM\config.json` (por PC) | caminhos mudam de PC pra PC |

**Onde fica cada coisa:**
- Código do app: `C:\Users\4Gamers\Documents\Projetos\4GamersProjectManager` (fora do Nextcloud), versionado no GitHub (`fd4gm/4GamersProjectManager`). Em outro PC: `git clone` + `instalar.bat`. As pastas de mídia continuam no Nextcloud e são apontadas nas Configurações.
- Ambiente Python (venv): **fora do Nextcloud**, em `%LOCALAPPDATA%\4GamersPM\venv` (criado pelo `instalar.bat`). Nunca colocar venv/node_modules dentro da pasta sincronizada.
- Banco de jobs e logs gerais: `%LOCALAPPDATA%\4GamersPM\`.
- Estado de cada projeto: dentro do próprio projeto, em `<projeto>/.pm/` (assim outro PC vê o mesmo progresso).

## 5. Estrutura de pastas

### 5.1 Pastas configuráveis (Configurações)

| Nome | Padrão |
|---|---|
| Projetos | `C:\Users\4Gamers\Nextcloud\4Gamers\Midias\Projetos` |
| Ferramentas | `...\Projetos\_ferramentas` |
| Biblioteca | `C:\Users\4Gamers\Nextcloud\4Gamers\Midias\Biblioteca` |
| Relatórios | `...\Projetos\_relatorios` |
| Entrada mLabs (opcional) | `H:\Meu Drive\__4Gamers - PC Upgrade 2026\Drive_Claude-MLabs` |

Na tela de Configurações: botão "Detectar" que tenta achar a pasta `Nextcloud\4Gamers\Midias` no perfil do usuário atual, e um check verde/vermelho por pasta (existe? tem permissão de escrita?). Também checar: `python`, `ffmpeg`, `claude --version`, GPU (`nvidia-smi`).

### 5.2 Dentro de cada projeto (fixas, só contexto)

Nome da pasta: **só data e formato**, `AA-MM-DD_Formato` (ex.: `26-11-25_Ads`, `26-10-29_QuemSouEu`). Modelo para criar: `Projetos/1_ProjetoBase`.

- Exceção: se gravarmos **o mesmo formato longo duas vezes no mesmo dia**, cada um vira um projeto com sufixo `-Video1` / `-Video2` (ex.: `26-12-03_PodCast-Video1`, `26-12-03_PodCast-Video2`). O app sugere isso sozinho quando já existe pasta com a mesma data e formato.
- Projetos antigos com `-Ep1` (`26-11-12_TierList-Ep1`, `26-11-12_LDP-Ep1`) continuam válidos: o app lê, mas não cria nomes assim.
- Os nomes dos **arquivos** de mídia **não** levam `Video1/Video2` (ver 6.1).

```
<projeto>/
  Midia/            ← mídias brutas (atenção: no disco é "Midia", singular). Ignorar Midia/Proxies/
  CorteAuto/        ← corte de silêncio, transcrição (CorteAuto/transcricao/), XMLs
  Inserts/          ← arquivos gerados para o projeto (sempre numa subpasta)
  ClaudeMotion/     ← saídas do motion-curtos-fellipe (ClaudeMotion/<Take>/)
  MelhoresCortes/   ← saídas do melhores-cortes-fellipe
  Exports/          ← renders finais versionados
  Thumbs/           ← thumbs + PSD padrão dos vídeos longos
  .pm/              ← NOVO: estado do app (ver seção 9)
```

## 6. O fluxo (pipeline) passo a passo

Cada projeto tem uma sequência de **etapas**. Cada etapa tem status: `pendente → rodando → aguardando_confirmacao → feito | erro`. O botão principal do projeto é **"Rodar próximo passo"** e existe um **"Rodar tudo até o próximo ponto de confirmação"** (o "um clique").

| # | Etapa | Quem faz | Confirmação humana? |
|---|---|---|---|
| 0 | Criar projeto (copia `1_ProjetoBase`, nome `AA-MM-DD_Formato`) | Python | não |
| 1 | Detectar mídias prontas (watchdog: tamanho estável ≥ 30 s, sem arquivo temporário do Nextcloud) | Python | não |
| 2 | Inventário (ffprobe: data de criação, duração, dispositivo, faixas de áudio) | Python | não |
| 3 | Agrupar em takes (horário de início/fim + duração; confirma com `sincronizar.py`) | Python | não |
| 4 | **Tela "Renomear mídias"**: take automático, câmera-foco e áudio-foco escolhidos por nós | Python + nós | **sim, sempre** |
| 5 | Renomear (com log de desfazer) | Python | — |
| 6 | Transcrever + diarizar (melhor áudio de cada take) | Python (`transcrever.py`, `diarizar_takes.py`) | não |
| 7 | Identificar formato do projeto | Claude (lê o começo da transcrição) | **sim** (pode desligar) |
| 8 | Edição de cortes (silêncio, erros, leitura de roteiro, cenas inúteis) | Claude + skill `edição-cortes-fellipe3` | não |
| 9 | Escolher trilhas, SFX, inserts, imagens, 3D da Biblioteca | Claude + índice da Biblioteca | opcional |
| 10 | Motion (quando o formato pede) | Claude + skill `motion-curtos-fellipe` | não |
| 11 | Render final (versionado) | Python/ffmpeg (NVENC) | não |
| 12 | **Thumbs** (só vídeos longos, 3 variações) | Claude + Photoshop (ou reserva) | **sim** (escolher a melhor) |
| 13 | **Título, descrição, tags e frase da thumb** (modelo fixo por formato) | Claude | **sim** (pode editar) |
| 14 | Melhores cortes (só vídeos longos) | Claude + skill `melhores-cortes-fellipe` | não |
| 15 | Fila de postagem → agendar no mLabs (perfil 4Gamers) | Claude + MCP mLabs | **sim, sempre** |

> Ordem: **renomear primeiro, com a gente escolhendo**, e só depois transcrever e o resto. A renomeação é o portão de entrada do projeto: nada roda antes dela. (A frase da thumb da etapa 13 sai antes das imagens da 12 quando a thumb depende dela — o app pode rodar 13 → 12.)

### 6.1 Regras de nomeação (etapas 2–5)

Padrão:
```
Take<N>_Camera<Dispositivo>-<Foco>_Audio<Origem>-<Foco>_<NomeOriginal>.<ext>
Take<N>_Audio<Origem>-<Foco>_<NomeOriginal>.<ext>          (arquivo só de áudio)
```
Exemplos:
```
Take1_CameraCanonEosR3-Rodrigo_AudioCamera-Rodrigo_MVI_2793.MP4
Take1_CameraCelular-Marcos_AudioMicrofone-Rodrigo-Marcos_IMG_7523.MOV
Take1_CameraCelular-Geral_AudioCelular-Geral_VID_20261112_110217.mp4
Take1_AudioMicrofone-Fellipe_Nova Gravação 533.m4a
```
- **TakeN** = faixa que sincroniza com as outras, na ordem do vídeo.
- **Camera<Dispositivo>-<Foco>** = tipo de câmera e em quem ela aponta (`Geral` = plano aberto).
- **Audio<Origem>-<Foco>** = tipo de microfone e de quem é o foco (vários: `Rodrigo-Marcos`).
- **NomeOriginal** = mantido no final, sempre.
- Qualidade: microfone > câmera para áudio; Canon > celular para vídeo.

Detecção de dispositivo — regras num arquivo editável `regras/dispositivos.yaml` (não no código):
```yaml
- padrao: '^MVI_\d+\.(MP4|MOV)$'         ; tipo: CameraCanonEosR3 ; audio: AudioCamera
- padrao: '^IMG_\d+\.MOV$'                ; tipo: CameraCelular    ; audio: AudioCelular
- padrao: '^VID_\d{8}_\d{6}\.mp4$'        ; tipo: CameraCelular    ; audio: AudioCelular
- padrao: '^Nova Gravação \d+\.m4a$'      ; tipo: AudioMicrofone
- padrao: '^\d{2}-\d{2}-\d{4} \d{2}\.\d{2}\.wav$' ; tipo: AudioMicrofone
```
(Se nenhum padrão bater: usar tags do ffprobe — `make`/`model`/`com.android.*`/`com.apple.*` — e por fim perguntar na tabela.)

**Tela "Renomear mídias" (sempre pergunta)** — é aqui que o projeto começa:
- Uma linha por arquivo, agrupada por take, com: miniatura (frame do meio, via ffmpeg), botão de ouvir 10 s, duração, horário de início/fim, nome original.
- **Take**: preenchido automático (ver abaixo), editável (dropdown Take1…TakeN + "sem take / não usar").
- **Câmera**: dispositivo detectado (editável) + **foco** em dropdown: Rodrigo, Marcos, Fellipe, Geral, "+ pessoa".
- **Áudio**: origem detectada (AudioCamera / AudioCelular / AudioMicrofone, editável) + **foco** com múltipla escolha (ex.: Rodrigo + Marcos → `AudioMicrofone-Rodrigo-Marcos`). Assim um mic para dois e dois mics separados ficam decididos por nós, sem adivinhação.
- Opção "AudioRuim-NaoUsar" por arquivo.
- Pré-visualização do nome final ao vivo em cada linha; botão **Aplicar** só libera quando toda linha tem take e focos.
- O app lembra as últimas escolhas por dispositivo (ex.: Canon → Rodrigo) e já deixa pré-selecionado — sugestão, nunca decisão.

**Take automático:** pelos horários de gravação. Cada arquivo vira um intervalo `[início, início + duração]`; intervalos que se sobrepõem (com tolerância configurável, padrão 20 s, porque os relógios dos aparelhos não batem) formam um take; os takes são numerados pela ordem de início. Depois, `sincronizar.py` confirma o offset por áudio e, se um arquivo não sincronizar com os outros do take, a linha fica amarela para revisar.

Horário de criação: `creation_time` do ffprobe (atenção: vem em UTC em alguns aparelhos → converter para `America/Sao_Paulo`), senão data no nome do arquivo (`VID_20261112_110217`, `05-11-2026 11.47`), senão data de modificação.

Cuidados:
- Pular arquivos que já seguem o padrão (`^Take\d+_`) e os marcados `AudioRuim-NaoUsar_*`.
- Nunca mexer em `Midia/Proxies/`.
- Se já existir `.prproj` no projeto, avisar que renomear quebra os links do Premiere.
- Log em `<projeto>/.pm/renomear_<data>.json` com `{antes, depois}` + botão **Desfazer**.
- Sem índice `Video1/Video2` no nome dos arquivos (o `Take1_Video1_...` do TierList foi exceção).

### 6.2 Identificar o formato (etapa 7)

O Claude lê os ~3 primeiros minutos da transcrição de cada take (é ali que a gente fala que tipo de vídeo é) + o sufixo da pasta, e responde **só JSON**:
```json
{"formato": "PodCast", "confianca": 0.92, "evidencia": "trecho da fala…", "variacoes": [], "observacoes": ""}
```
Os formatos vêm de `regras/formatos.yaml` (seção 7), então formato novo = editar o YAML, sem código.

### 6.3 Cortes, Biblioteca, motion, render (etapas 8–11)

Cada etapa dessas é um **job do Claude** (seção 8) que chama a skill certa, com o `cwd` na pasta do projeto. A skill de cortes é configurável; **padrão: `edição-cortes-fellipe3`** (a v4 foi testada e não ficou tão boa — fica só como opção nas Configurações).

**Índice da Biblioteca** (`Biblioteca/_indice.json`, gerado pelo app e compartilhado entre PCs):
- Varre `Audios/`, `Audios/Musicas/`, `Imagens/`, `Videos/`, `Modelos/`, `Personagens/`.
- Por item: caminho, tipo (musica/sfx/imagem/video/3d/personagem), tags (tiradas do nome — os arquivos já vêm como `musica_eletronica_alegre_...`), duração, e **`copyright`: `livre` | `protegido` | `desconhecido`**.
- Heurística inicial: nome com `NCS`, `Copyright Free`, `Kevin MacLeod`, `Monstercat`… → `livre`; `OST`, `Official Video`, `Lyrics`, trilha de filme/jogo → `protegido`; resto → `desconhecido`.
- Tela "Biblioteca" para marcar à mão o copyright das músicas `desconhecido` (é isso que garante que vídeo longo do YouTube só use música livre).
- Lista de bloqueadas nos cortes: The Witcher, Toguro.

**Render:** sempre `Exports/<Projeto>_<descricao>_vN.mp4` (próximo N livre), NVENC, `BELOW_NORMAL`, com atalho em `Exports - Atalhos` quando a skill de motion pedir.

### 6.4 Thumbs (etapa 12, só vídeos longos)

**Padrão de saída** (igual aos projetos `26-11-05_X1Sorte`, `26-10-23_QuemSouEu`, `26-11-12_LDP-Ep1`):
- PNG **1920×1080**, **sempre 3 variações** (teste A/B).
- Em `<projeto>/Thumbs/`: `<Projeto>_PSD.psd` (editável) + `Thumb-1_<slug>.png`, `Thumb-2_<slug>.png`, `Thumb-3_<slug>.png`.
- `<slug>` = formato + palavras-chave de SEO em minúsculas com hífen, ex.: `X1-sorte-4gamers-pc-gamer-upgrade-rtx-amd-intel-nvidia-processador-placa-video-jogo-desafio`. Sempre `Thumb-N_` (não `Thumb_N-`).
- Visual: Rodrigo e Marcos recortados nas laterais com expressão forte, atrás da mesa com braço na frente; logo do jogo no centro/topo quando é desafio; frase em 2 linhas embaixo, caixa alta e grande (linha de cima branca, linha de baixo amarela em degradê com contorno escuro); moldura da categoria nos desafios.
- Fonte dos textos: **Myriad Pro Bold** (vem com o Photoshop).
- Referências visuais: `Biblioteca/Imagens/ParaThumb/Referencias-Thumbs/` (prontas) e `ParaThumb/Thumbs-Feitas-Por-IA/`.

**PSD modelo = `Projetos/1_ProjetoBase/Thumbs/Projeto.psd`** — é a estrutura certa, com tudo nomeado. Para cada projeto o app **copia** esse arquivo para `<projeto>/Thumbs/<Projeto>_PSD.psd` e edita a cópia (o modelo nunca é tocado). Estrutura (lida com `psd-tools` em 30/11):
```
Plano de Fundo                                   (desligado)
Thumb 1 / Thumb 2 / Thumb 3                      ← 1 grupo por variação; exporta ligando um de cada vez
  Cenario
    Fundo                                        ← escolher UM fundo visível:
      Fundo Laranja | Fundo Verde | Fundo Vermelho | Fundo Roxo Basico | Fundo Azul | Fundo Amarelo  (objetos inteligentes)
      Exposição 1, Curvas 1                      (ajustes do fundo)
    Elemento Principal
      Sombras e Brilhos Atrás do elemento        ← Brilho 1, Sombra 1, Sombra 2, Sombra 3 (ligar conforme o elemento)
      <objeto inteligente do elemento>           ← logo do jogo (Jogo_QuemSouEu_Logo…) ou peça/imagem do tema
  Mesa
    Mesas → Camada 9                             ← a mesa (topo em y≈884)
    Exposição 2, Camada 10                       (sombra/degradê em clipping)
  Eles - Pessoas
    Rodrigo_0NN  (objeto inteligente COM MÁSCARA)
    Marcos_0NN   (objeto inteligente COM MÁSCARA)
  Papéis na testa para o quem sou eu apenas      ← ligar só no QuemSouEu
  Texto
    Linha de Cima                                ← texto (branco)
    Linha de Baixo                               ← texto (amarelo; o conteúdo começa com uma quebra de linha "\r")
  Efeitos Posteriores, sempre ativo              ← sempre ligado
  Categoria se for Desafio                       ← ligar SÓ o grupo do formato (ou nenhum, se não for desafio):
    X1 da Sorte | Quem sou Eu | Resposta Rapida | Leilão das Peças
```
Regras de preenchimento por variação:
- **Fundo:** uma cor por variação (o Claude escolhe pela paleta do jogo/tema; variações podem ter cores diferentes para o teste A/B).
- **Elemento Principal:** desafios = logo do jogo (`Biblioteca/Imagens/Jogo_*_Logo.png`, `Jogo_X1DaSorte.png`); outros formatos = peça ou imagem do tema do vídeo (Biblioteca, ou criada pelo ChatGPT se não existir).
- **Pessoas:** "Substituir conteúdo" de `Rodrigo_0NN` / `Marcos_0NN` pelos recortes escolhidos e renomear a camada com o nome novo do arquivo. Posição/escala: as do modelo naquela variação (Thumb 1/2/3 já têm enquadramentos diferentes).
- **Máscara "corpo atrás da mesa, braço na frente":** fica **em cada objeto inteligente de pessoa** (não no grupo). Esconde o corpo abaixo da linha da mesa e deixa à mostra o(s) braço(s) que passa(m) na frente.
- **Texto:** `Linha de Cima` e `Linha de Baixo` recebem a frase N da skill de publicação (manter o `\r` no começo da linha de baixo).
- **Categoria:** liga só o subgrupo do formato; `Papéis na testa…` só no QuemSouEu.

**Recortes das pessoas:** `Biblioteca/Imagens/ParaThumb/GPT/PNG/` (`Rodrigo_001…020`, `Marcos_001…`, ~45 PNGs transparentes). Fotos de origem em `ParaThumb/GPT/` e `ParaThumb/GPT/Fotos 2/`.
**Índice dos recortes** (`ParaThumb/GPT/PNG/_indice.json`, feito uma vez pelo Claude olhando as imagens e atualizado quando entram recortes novos): pessoa, expressão (surpreso, rindo, bravo, pensativo, desconfiado…), para onde olha, pose dos braços (esquerdo/direito/ambos na mesa, nenhum), enquadramento. Cada variação usa expressões diferentes.

**Convidados** (alguém além do Rodrigo e do Marcos):
1. O Claude escolhe um bom momento do vídeo com o convidado (expressão forte, rosto nítido, de frente) e exporta o frame em resolução máxima com ffmpeg.
2. Manda a print para o ChatGPT (projeto "Claude", aba **Work**, ver 8.4) pedindo: *tirar o fundo, PNG com fundo transparente, aumentar para alta qualidade, sem deformar rosto, expressão, feições nem formato do rosto — manter o mais igual possível*.
3. Confere o resultado (rosto igual ao frame; se deformou, pede de novo ou usa o recorte sem upscale) e salva em `<projeto>/Inserts/Thumbs/` **e** em `Biblioteca/Imagens/ParaThumb/Convidados/<Nome>_NNN.png` para reaproveitar.
4. No PSD, entra como mais um objeto inteligente em `Eles - Pessoas`, com a mesma máscara de mesa/braço.

**Como o PSD é editado (Python + Photoshop):**
- **Python faz a parte "inteligente"** (`psd-tools` lê o modelo: grupos, posições, transformações, máscaras, linha da mesa):
  1. escolhe recortes, fundo, elemento e frase de cada variação;
  2. calcula a **máscara de cada pessoa**: alfa do recorte acima da linha da mesa **+** região do braço abaixo da linha. O braço sai de detecção de pose (MediaPipe Pose: ombro → cotovelo → pulso vira um polígono, alargado e intersectado com o alfa do recorte), com borda suavizada (feather de poucos px) para ficar como a feita à mão;
- **Quem grava no PSD é o Photoshop 2020, comandado pelo Python** (`pywin32` → COM, ou `.jsx` via `DoJavaScript`; os PSDs abrem no 2020 sem aviso — confirmado): substituir conteúdo dos objetos inteligentes, trocar textos, aplicar as máscaras, ligar/desligar fundos e categorias, exportar os 3 PNGs (um `Thumb N` visível por vez) e salvar o `<Projeto>_PSD.psd`. Só assim texto e objetos inteligentes continuam editáveis — o `psd-tools` lê tudo, mas ao gravar não redesenha texto nem objeto inteligente.
- **Reserva 100% Python (PC sem Photoshop):** recompõe os PNGs com a mesma estrutura (Pillow + texto em Myriad Pro Bold com contorno/degradê) e grava um PSD com os mesmos grupos, mas com camadas rasterizadas.
- **ChatGPT** só para o que não existe na Biblioteca (convidado, peça, objeto, fundo novo). Ver 8.4.

As 3 variações aparecem lado a lado na tela para aprovar, ou trocar um recorte/fundo/frase e regerar só aquela.

### 6.5 Título, descrição, tags e frase da thumb (etapa 13)

- Feito pela skill **`youtube-4gamers:publicacao-4gamers`** (plugin daqui). Ela já tem o padrão: 3 pares título + texto da thumb, descrição com gancho, mecânica do jogo, capítulos `MM:SS`, pergunta final e 10–15 tags. Título sempre `[Chamada] | [Formato] 4Gamers - Ep [número] | PC Gamer e Hardware`, com a grafia dos quadros (Dia&Dia, Quem sou Eu?, Resposta Rápida!, PodCast, Tier List…).
- Entrada: a transcrição do **render final** (para os capítulos baterem com a minutagem do vídeo pronto) + formato + número do episódio.
- **Número do episódio** — do jeito mais barato primeiro:
  1. registro local `Projetos/_episodios.json` (formato → último número usado), atualizado pelo app a cada vídeo longo aprovado;
  2. se faltar ou houver dúvida: `listar_videos` do MCP `youtube-4gamers` (lê "Ep N" dos títulos daquele formato);
  3. mais os longos já agendados no mLabs que ainda não saíram (`list_scheduled_posts`), para não repetir número.
  Se nada bater, a skill deixa `[número]` e a tela avisa antes de agendar.
- O app pede à skill a saída final em JSON `{titulos[3], frases_thumb[3], descricao, capitulos, tags}`; a frase N vai para a `Thumb N`. A tela mostra tudo para editar e escolher o título principal.
- **Legenda do post dos curtos** (Reels/Shorts/TikTok — o texto do post, não a legenda dentro do vídeo): o Claude gera com base nas legendas dos posts anteriores (`listar_posts` do MCP `instagram-4gamers`, posts agendados no mLabs) ou cria do zero no mesmo tom. Regras: **sem emojis**, **curta** (1–3 frases + poucas hashtags), voz do canal (mesmas proibições de clichê da skill de publicação). Aparece na Agenda para editar antes de aprovar.

### 6.6 Melhores cortes (etapa 14)

Só quando o formato é longo (`PodCast`, `DiaDia`, `TierList`, desafios longos). Chama `melhores-cortes-fellipe` sobre o render final. Saída em `MelhoresCortes/`, nome `Projeto_Corte-N_C|L_mini-descricao` (C = curto 9:16, L = longo 16:9, ~5 min para cortes de podcast).

### 6.6.1 Padrão de todo vídeo curto (motion)

Todo curto (cortes, partidas, anúncios) segue a skill **`motion-curtos-fellipe`**, que já usa as referências de motion (legendas, cores, ritmo, stickers) de `Biblioteca/Videos/Referencias_ClaudeMotion/` (`Referencia_1…N`, descritas no `INDICE.md` de lá).
- **Escolha da referência:** a tela do projeto tem um seletor "Referência de motion" (`Referencia_1…N` + "Aleatória"). Se ninguém escolher, o app **sorteia uma** e grava qual foi em `.pm/estado.json` (para os curtos do mesmo projeto ficarem com o mesmo estilo e para dar para repetir depois).
- **Exceção X1 da Sorte:** não usa as referências; usa os **arquivos de criação do X1 da Sorte anterior** — `<último projeto X1Sorte>/ClaudeMotion/` (`LEIA-ME.md`, `_comum/` com assets, scripts e motion, `PartidaN/edit_cfg.json`). Hoje é `Projetos/26-11-05_X1Sorte/ClaudeMotion/`. O estilo dele (placar no topo, cartas das opções com cor de qualidade, HUD do jogador, sem música nos curtos) está descrito nesse `LEIA-ME.md`.

### 6.7 Agendamento (etapa 15)

1. Entra na **Fila de postagem** (tela Agenda) só o que é **vídeo final para o público**: longos completos e cortes/curtos prontos, de formatos com `postar: true`. **Anúncios (Ads) e CTAs não são postados** — ficam só nas pastas de saída. Também ficam fora: testes, versões intermediárias, "SemTrilha", inserts e qualquer coisa que claramente não é um vídeo completo. Cada item leva arquivo, formato, curto/longo, título/descrição/tags da etapa 13 e as thumbs (longos).
2. O app calcula o **próximo horário livre** pelo calendário (seção 10), consultando o que já está agendado no mLabs (`list_scheduled_posts`).
3. Mostra a proposta: *"Corte-3 → Reels + Shorts + TikTok, qui 03/12 10:00, legenda: …"* com botões **Aprovar / Editar / Pular**.
4. Só depois do **Aprovar**, o job do Claude faz: `prepare_media_upload` → PUT do arquivo na `uploadUrl` → `get_media_upload` até `completed` → `create_post`.
5. Perfil: **só 4Gamers** por enquanto (nada da PC Upgrade). Confirmar o ID com `list_profiles` antes; nunca usar ID fixo sem checar.
6. **Longos do YouTube — thumbs e títulos pelo mLabs:**
   - Se o mLabs aceitar as 3 thumbs (teste A/B), manda as 3.
   - Se não aceitar o teste A/B, **fica sem teste A/B**: manda só a thumb e o título escolhidos (a variação 1, ou a que foi escolhida na tela).
   - As outras thumbs ficam em `<projeto>/Thumbs/` e o app grava `<projeto>/Thumbs/Titulos-Alternativos.txt` com os outros títulos e frases de thumb (qual PNG combina com qual título), para fazer manualmente depois se quiser.
   - Confirmar na Fase 0 o que o `create_post` do mLabs aceita para YouTube (thumb personalizada, várias thumbs).

### 6.8 Relatório mensal (botão)

- Seletor de mês → botão **"Gerar relatório"**.
- Roda os exportadores **direto em Python, sem Claude** (mais rápido e o erro vem exato):
  `_ferramentas/youtube/exportar.py`, `_ferramentas/instagram/exportar.py`, `_ferramentas/tiktok/exportar.py` → planilhas em `_relatorios/<Rede>/`. (Fase 2 começa lendo esses scripts para saber os argumentos.)
- Sempre `PYTHONIOENCODING=utf-8` (emoji quebra o console).
- Um cartão por rede: ✅ ok + link da planilha, ou ❌ com **o erro completo** (stderr inteiro, código de saída, comando rodado) num bloco copiável + **diagnóstico** quando reconhecer o padrão:
  - YouTube token inválido/expirado → "rode `python _ferramentas/youtube/login.py`".
  - Instagram (`OAuthException`, code 190) → "token expira em 29/01/2027; refazer no Graph API Explorer → Depurador → Estender; salvar em `instagram/token.txt`".
  - TikTok → "rode `python _ferramentas/tiktok/login.py`" (autorização vale 1 ano).
- Depois de gerar, botão opcional "Resumo do mês" → job do Claude lê as 3 planilhas e escreve um resumo em `_relatorios/Resumo_AAAA-MM.md`.
- Lembrete fixo na tela: o mLabs **não** dá dados por vídeo; por isso os MCPs próprios.

## 7. Formatos de projeto (`regras/formatos.yaml`)

| Formato (sufixo da pasta) | Duração | Música | Etapas / particularidades |
|---|---|---|---|
| **Ads** / **CTAs** (anúncio) | curto/médio, 9:16 | qualquer | vários takes curtos; **1 vídeo por variação** do mesmo take (hooks diferentes, frases do meio, finalização); 1 timeline por take, regravações desativadas; motion em `ClaudeMotion/<Take>/`; **sem thumb, sem título, não posta** (`postar: false`) — fica só nas pastas de saída |
| **PodCast** | 30–50 min, 16:9 | **sem copyright** na intro e no final; sem música no meio | cortes de silêncio/erros; intro com motion rápido de câmera (posição e escala); depois **melhores cortes** (~5 min longos + curtos) |
| **QuemSouEu**, **RespostaRapida**, **LDP** (Leilão das Peças) | longo | sem copyright no longo | corte base de desafio; melhores cortes |
| **X1Sorte** | curtos por partida + 1 longo | curtos: qualquer; longo: **sem copyright** | corte base → **1 curto por partida** primeiro (motion a partir dos arquivos de criação do X1 anterior, ver 6.6.1) → depois o longo juntando todas e trocando as músicas por livres |
| **Viral** | — | — | vídeo bem mais trabalhado, editado à mão: **o app não edita** por enquanto. Só organiza (criar pasta, renomear mídias); sem cortes, motion, thumb automáticos |
| **DiaDia** | 15–20 min | sem copyright | ~5 tópicos; gera muitos cortes |
| **TierList** | longo | sem copyright | cortes de silêncio; motion da tierlist (cada peça entra no momento em que decidem o rank); intro com muita movimentação de câmera |
| *(novo)* | — | — | adicionar no YAML: nome, sufixo, longo/curto, regra de música, lista de etapas, skills |

Formato do YAML (exemplo):
```yaml
PodCast:
  sufixos: [PodCast, Podcast]
  saida: longo            # longo | curto | ambos
  musica: sem_copyright   # sem_copyright | qualquer
  etapas: [transcrever, renomear, formato, cortes, biblioteca, motion_intro, render, melhores_cortes, agendar]
  skill_cortes: edição-cortes-fellipe3
  postar: true            # Ads e CTAs = false
  thumbs: true
  nome_no_titulo: PodCast # grafia do quadro no título (Dia&Dia, Quem sou Eu?, Resposta Rápida!, Tier List…)
  modelo_thumb_psd: ""    # vazio = usa o PSD do último projeto PodCast
  calendario: podcast
  dicas_para_claude: >
    Intro com motion rápido de câmera e música livre; sem música no meio; música livre no final.
```

## 8. Integração com o Claude (o coração do app)

### 8.1 Módulo `app/claude_bridge.py`

Uma função só, usada por todas as etapas:
```python
async def rodar_job_claude(projeto: Path, prompt: str, ferramentas: list[str],
                           modo: str = "acceptEdits", retomar: str | None = None) -> ResultadoJob:
    # usa claude_agent_sdk.query(prompt, options=ClaudeAgentOptions(
    #     cwd=projeto, setting_sources=["user", "project"],   # carrega plugins, skills e MCPs do usuário
    #     permission_mode=modo, allowed_tools=ferramentas, resume=retomar))
    # transmite cada mensagem para o log (SSE) e salva em <projeto>/.pm/logs/<job>.jsonl
    # guarda o session_id para "Continuar no terminal" (claude --resume <id>)
```
> Os nomes exatos dos parâmetros do SDK devem ser **confirmados na Fase 0** (a API pode ter mudado). Se o SDK não servir, a reserva é:
> `claude -p "<prompt>" --output-format stream-json --verbose --permission-mode acceptEdits --allowedTools "..."` via `subprocess`, lendo o stream linha a linha.

### 8.2 Regras para os jobs do Claude

- **Prompts em arquivos** (`app/prompts/*.md`), um por etapa, com variáveis (`{projeto}`, `{formato}`, `{transcricao}`…). Nada de prompt espalhado no código.
- Cada prompt pede **saída final em JSON** num bloco delimitado, que o app valida (pydantic). Se não validar, o job vai para `erro` mostrando a resposta crua.
- `allowed_tools` mínimo por etapa. Ex.: identificar formato = só `Read`; agendar = só as ferramentas do mLabs necessárias.
- Ações públicas (postar, responder comentário, apagar) **nunca** rodam sem o clique "Aprovar" daquela postagem específica.
- Botão **"Continuar no terminal"** em todo job: abre `claude --resume <session_id>` com `cwd` no projeto, para corrigir algo conversando.
- Fila: 1 job de Claude pesado por vez por projeto; no máximo 2 renders pesados no PC inteiro.

### 8.3 Skills e MCPs usados

| Etapa | Skill / MCP |
|---|---|
| Cortes | `edição-cortes-fellipe3` (padrão; v4 opcional nas Configurações) |
| Thumbs | modelo `1_ProjetoBase/Thumbs/Projeto.psd`; Python (`psd-tools`, MediaPipe) decide e faz as máscaras; Photoshop 2020 via COM grava o PSD; reserva 100% Python; ChatGPT para convidados e imagens que faltam |
| Título/descrição/tags | skill `youtube-4gamers:publicacao-4gamers`; nº do episódio via `_episodios.json` → MCP `youtube-4gamers` (`listar_videos`) → mLabs (`list_scheduled_posts`) |
| Motion | `motion-curtos-fellipe` + referência de `Biblioteca/Videos/Referencias_ClaudeMotion` (escolhida ou sorteada); X1 usa os arquivos do X1 anterior |
| Melhores cortes | `melhores-cortes-fellipe` |
| Agendar | MCP mLabs (`list_profiles`, `list_scheduled_posts`, `prepare_media_upload`, `get_media_upload`, `create_post`) |
| Resumo de métricas | MCPs `youtube-4gamers`, `instagram-4gamers`, `tiktok-social` (os dados brutos vêm dos exportadores Python) |

### 8.4 ChatGPT (imagens por IA)

O Claude que o app chama roda **sem janela** (pelo SDK), então ele **não** enxerga o navegador embutido do app Claude Desktop. Caminhos, para testar na Fase 0:
1. **Claude in Chrome**: o Claude Code consegue controlar o Chrome do usuário pela extensão (onde o ChatGPT precisa estar logado). Se funcionar pelo SDK, o job de thumb usa isso: abre o projeto "Claude" do ChatGPT → "Novo chat em Claude" → pede a imagem → baixa o PNG para `<projeto>/Inserts/IA/`.
2. **Semiautomático** (se o 1 não funcionar): o app monta o prompt da imagem, copia para a área de transferência, abre o projeto do ChatGPT no navegador e fica vigiando `Downloads/` (ou uma pasta escolhida); quando o PNG cair lá, ele move para o projeto e segue.

Regras:
- Usar **só** o projeto "Claude" do ChatGPT: `https://chatgpt.com/g/g-p-6b09eae1b7c08191aaedfdf3dfd61d3f/project`. Nunca chat solto nem outro projeto. (Login conferido em 30/11/2026.)
- Para criações pesadas (thumb inteira, PNG transparente difícil, peça específica) usar a aba **Work** com o modelo mais potente; para coisa simples, a aba Chat.
- Imagem usada no projeto vai para `Inserts/<subpasta>/` e é versionada.
- Texto de publicação **não** vem do ChatGPT: vem da skill `publicacao-4gamers` daqui.

## 9. Estado do projeto (`<projeto>/.pm/`)

```
.pm/
  estado.json          ← etapas, status, formato, timestamps, versão do app
  inventario.json      ← cada mídia: hash, nome original, nome atual, dispositivo, foco, take, duração, criação, offset
  renomear_*.json      ← logs para desfazer
  formato.json         ← resposta da etapa 7
  biblioteca.json      ← trilhas/inserts escolhidos
  fila_postagem.json   ← itens exportados e status de agendamento
  logs/<job>.jsonl     ← log completo de cada job
```
`estado.json` (exemplo):
```json
{
  "versao": 1,
  "projeto": "26-11-25_Ads",
  "formato": "Ads",
  "etapas": {
    "inventario": {"status": "feito", "fim": "2026-11-25T14:02:11-03:00"},
    "transcrever": {"status": "feito"},
    "renomear": {"status": "aguardando_confirmacao"},
    "cortes": {"status": "pendente"}
  },
  "jobs": [{"id": "j_0007", "etapa": "cortes", "session_id": "…", "status": "erro", "erro": "…"}]
}
```
Escrita sempre atômica (grava `.tmp` e renomeia) — o Nextcloud pode estar sincronizando ao mesmo tempo.

## 10. Calendário de postagem (`regras/calendario.yaml`)

O cronograma é **editável na tela de Configurações** (adicionar/remover dia e horário por categoria, ligar/desligar um horário) — a tela só lê e grava este YAML. Sem regras condicionais por enquanto (a ideia antiga de "terça só com 15+ vídeos guardados" foi removida; quando quiserem a terça de volta, é só ligar o horário nas Configurações).

```yaml
fuso: America/Sao_Paulo
longos:            # YouTube
  produzido_desafio:
    - {dia: qui, hora: "17:00"}
    - {dia: ter, hora: "17:00", ativo: false}   # desligado; religar nas Configurações quando quiserem
  podcast:
    - {dia: dom, hora: "10:00"}
curtos:            # Reels + Shorts + TikTok (o mesmo corte nas 3)
  desafio:
    - {dias: [ter, qui, sex, dom], hora: "10:00"}
  podcast_cortes:
    - {dias: [seg, ter, qua, qui, sex], hora: "18:00"}
    - {dias: [sab, dom], hora: "13:00"}
redes_curtos: [instagram_reels, youtube_shorts, tiktok]
perfis: [4Gamers]   # PC Upgrade fora por enquanto
```
"Próximo horário livre" = primeiro slot **ativo** daquela categoria sem post agendado no mLabs. A tela Agenda mostra o mês com os slots ocupados/livres e quantos vídeos prontos há na fila por categoria.

## 11. Telas

1. **Painel** — lista de projetos (mais recentes primeiro) com formato, etapa atual e chips de status; botão "Novo projeto" (data + formato → cria a pasta pelo `1_ProjetoBase`); aviso quando o watchdog vê mídia nova.
2. **Renomear mídias** — a tela da seção 6.1 (miniatura, ouvir, take automático, dropdowns de câmera-foco e áudio-foco, nome final ao vivo, Aplicar/Desfazer). É a primeira coisa que aparece num projeto novo.
3. **Projeto** — linha do tempo das etapas; botão "Rodar próximo passo" / "Rodar até a próxima confirmação"; log ao vivo; resultados (XMLs, exports, cortes) com "Abrir pasta" e "Abrir no player"; thumbs lado a lado para escolher; título/descrição/tags editáveis.
4. **Jobs** — fila global, cancelar, reenviar, "Continuar no terminal".
5. **Agenda** — calendário + fila de postagem + aprovar/editar/pular.
6. **Relatórios** — mês, botão gerar, cartões por rede com erro completo.
7. **Biblioteca** — índice, filtro por tipo/tag, marcar copyright, ouvir prévia.
8. **Configurações** — pastas, checagens do sistema (inclui Photoshop), **cronograma de postagem** (editor do `calendario.yaml`: dias, horários, ligar/desligar), skill de cortes (padrão v3), pessoas (Rodrigo, Marcos, Fellipe…), perfil mLabs (4Gamers), tolerância do take automático, modo automático por etapa (pular confirmações, exceto renomear e postagem).

Interface em português, tema escuro, responsiva o suficiente para abrir no celular pela rede local **não** (só `127.0.0.1`).

## 12. Fases de construção (fazer na ordem)

Cada fase termina com o app rodando. Não começar a próxima sem passar o aceite.

### Fase 0 — Prova de conceito da ponte com o Claude (meio dia)
- Script `spikes/teste_claude.py` que, via `claude-agent-sdk`, com `cwd` numa pasta de teste: (a) responde um JSON simples; (b) lista as skills disponíveis; (c) chama uma ferramenta de leitura do MCP mLabs (`list_profiles`); (d) chama `listar_videos` do MCP `youtube-4gamers`.
- `spikes/teste_photoshop.py`: copia `Projetos/1_ProjetoBase/Thumbs/Projeto.psd` para a pasta de teste, abre pelo COM do Photoshop 2020, no `Thumb 1`: troca `Linha de Cima`/`Linha de Baixo`, liga outro fundo, substitui o conteúdo do objeto inteligente `Rodrigo_002` por outro recorte de `GPT/PNG`, aplica uma máscara de teste nele, liga a categoria certa e exporta o PNG. Medir o tempo de abrir/salvar (~160 MB).
- `spikes/teste_mascara.py`: com `psd-tools` + MediaPipe, gera a máscara "corpo atrás da mesa, braço na frente" para um recorte novo e compara visualmente com a máscara de `Rodrigo_002` / `Marcos_005` no modelo.
- Testar se o Claude pelo SDK consegue usar o Claude in Chrome (8.4); se não, anotar e seguir com o semiautomático.
- Ler as ferramentas do mLabs (`create_post`) e anotar se aceita título, descrição e **thumb personalizada** para YouTube.
- **Aceite:** (a)–(d) funcionam e o log mostra cada mensagem; o PNG do Photoshop sai certo. Anotar no fim deste arquivo os parâmetros reais que funcionaram e as respostas sobre Chrome e mLabs.

### Fase 1 — Esqueleto
- `instalar.bat` (cria venv em `%LOCALAPPDATA%\4GamersPM\venv`, instala `requirements.txt`), `Iniciar.bat` (sobe uvicorn e abre `msedge --app=http://127.0.0.1:8765`).
- Configurações com as pastas + checagens (python, ffmpeg, claude, GPU, pastas).
- Painel lista os projetos de verdade; "Novo projeto" cria a pasta pelo `1_ProjetoBase`.
- Fila de jobs com SSE (job de teste que conta até 10 com log ao vivo).
- **Aceite:** abrir o app em outro PC só mudando as pastas nas Configurações.

### Fase 2 — Relatório mensal (vitória rápida)
- Ler `youtube/`, `instagram/`, `tiktok/exportar.py` e chamar com o mês escolhido.
- Cartões por rede com erro exato + diagnóstico de token.
- **Aceite:** gerar o relatório de novembro/2026; simular erro (renomear `token.txt` temporariamente) e ver a mensagem completa + instrução.

### Fase 3 — Tela "Renomear mídias"
- "Novo projeto" com sugestão de `-Video1/-Video2` quando já existe a mesma data + formato.
- `regras/dispositivos.yaml`, ffprobe, take automático por horário + `sincronizar.py`.
- Tela da seção 6.1: miniatura, ouvir, dropdowns de take / câmera-foco / áudio-foco (múltiplo), nome final ao vivo, Aplicar, Desfazer, lembrar escolhas por dispositivo.
- **Aceite:** num projeto de teste (copiar mídias de `26-11-25_Ads` para `26-11-26_Teste`, com nomes originais), o take automático acerta e, escolhendo os focos, os nomes finais batem com os que a gente deu à mão; desfazer volta tudo.

### Fase 4 — Transcrição e diarização
- Chamar `transcrever.py` (whisper CUDA) e `diarizar_takes.py` no melhor áudio de cada take (microfone > câmera); salvar em `CorteAuto/transcricao/`.
- Nomear falantes com os perfis de voz `vozes/Rodrigo.npz`, `vozes/Marcos.npz`. Fellipe fica sem perfil por enquanto (quase não aparece; fala mais como narração/voz de fundo): falante desconhecido = "Fellipe/Outro".
- **Aceite:** transcrição visível na tela do projeto, com falantes nomeados.

### Fase 5 — Formato + cortes (primeiros jobs reais do Claude)
- `regras/formatos.yaml`, prompt de identificação, tela de confirmação.
- Job de cortes chamando `edição-cortes-fellipe3`; mostrar os XMLs/MP4 gerados.
- **Aceite:** num QuemSouEu antigo, o formato sai certo e o corte gera o mesmo tipo de saída que rodando a skill na mão.

### Fase 6 — Biblioteca, motion, render, melhores cortes
- Índice da Biblioteca + tela de copyright.
- Jobs de motion e melhores cortes; render versionado com NVENC.
- **Aceite:** um projeto Ads vai do bruto até os MP4 em `ClaudeMotion/` sem abrir o terminal; um PodCast gera cortes em `MelhoresCortes/`.

### Fase 7 — Thumbs e textos do YouTube
- `_episodios.json` + leitura do número pelo YouTube/mLabs.
- Job de textos com a skill `publicacao-4gamers` → JSON com 3 títulos, 3 frases, descrição, capítulos, tags; tela de edição.
- Índice dos recortes (`GPT/PNG/_indice.json`).
- Job de thumbs (6.4): Python escolhe recortes e gera máscaras; Photoshop grava o PSD e exporta os 3 PNGs; reserva 100% Python; ChatGPT para elementos (8.4).
- Fluxo de convidado (frame → ChatGPT Work → PNG transparente em alta → `ParaThumb/Convidados/`).
- **Aceite:** a partir do `1_ProjetoBase/Thumbs/Projeto.psd`, gerar numa pasta de teste as thumbs de um X1 da Sorte com outros recortes e outras frases, no mesmo padrão das originais do `26-11-05_X1Sorte` (3 PNGs 1920×1080 + PSD editável, categoria certa ligada, braço na frente da mesa sem serrilhado), com título/descrição no padrão da skill e o número de episódio certo.

### Fase 8 — Agenda e mLabs
- `regras/calendario.yaml`, cálculo de slots, fila de postagem, aprovar → upload → `create_post` (perfil 4Gamers).
- **Aceite:** agendar 1 corte de teste num horário livre (e apagar depois, com confirmação).

### Fase 9 — Automação de um clique
- Watchdog: mídia nova estável → inventário + take automático → notificação "pronto para renomear".
- "Rodar até a próxima confirmação" encadeando as etapas pelo `formatos.yaml`.
- Depois de renomear: transcrição → formato → cortes → … seguem sozinhos até a próxima confirmação.
- **Aceite:** copiar as mídias para `Midia/`, renomear na tela, clicar uma vez, voltar depois e só ter as confirmações para responder.

## 13. Estrutura do código

```
4GamersProjectManager/
  ESPECIFICACAO.md        ← este arquivo
  CLAUDE.md               ← regras curtas para o Claude Code no VS Code
  instalar.bat
  Iniciar.bat
  requirements.txt
  app/
    main.py               ← FastAPI, rotas, SSE
    config.py             ← lê/grava %APPDATA%\4GamersPM\config.json
    jobs.py               ← fila, SQLite, cancelar, prioridade BELOW_NORMAL
    claude_bridge.py      ← única porta para o Claude
    estado.py             ← .pm/estado.json (escrita atômica)
    watcher.py            ← watchdog
    etapas/
      inventario.py  renomear.py  transcrever.py  formato.py
      cortes.py  biblioteca.py  motion.py  render.py
      thumbs.py  textos.py  melhores_cortes.py  agendar.py  relatorio.py
    photoshop/            ← ponte COM + scripts .jsx (trocar texto, trocar camada, exportar PNG)
    prompts/              ← um .md por etapa do Claude
    templates/            ← HTML (Jinja2 + HTMX)
    static/               ← css, ícones, manifest.json, vendor/ (htmx, alpine)
  regras/
    dispositivos.yaml  formatos.yaml  calendario.yaml
    textos/curtos.md      ← legenda/hashtags dos curtos (os longos usam a skill publicacao-4gamers)
  spikes/                 ← testes da Fase 0
  tests/                  ← pytest (nomeação, calendário, agrupamento de takes)
```

## 14. Decisões

### Tomadas em 30/11/2026

1. **Nome do projeto:** só `AA-MM-DD_Formato`. `-Video1`/`-Video2` apenas quando o mesmo formato longo for gravado duas vezes no mesmo dia. Arquivos de mídia sem `VideoN`.
2. **Renomear:** sempre pergunta, numa tela própria (take automático por horário; câmera-foco e áudio-foco escolhidos por nós). É o primeiro passo do projeto.
3. **Skill de cortes:** `edição-cortes-fellipe3` (a v4 não ficou tão boa).
4. **Thumbs:** entram no fluxo, sempre 3 variações para teste A/B, com o modelo `1_ProjetoBase/Thumbs/Projeto.psd` (estrutura certa e nomeada, seção 6.4). Python escolhe recortes/fundo/elemento e faz as máscaras (corpo atrás da mesa, braço na frente); o Photoshop 2020, comandado pelo Python, grava o PSD editável. Os PSDs abrem no 2020 sem aviso.
5. **Perfis:** só 4Gamers, nada da PC Upgrade por enquanto.
6. **Textos do YouTube:** skill `youtube-4gamers:publicacao-4gamers` (padrão fixo de título/frase/descrição/tags); número do episódio pelo jeito mais barato (registro local → YouTube → mLabs).
7. **ChatGPT:** só o projeto "Claude" (link em 8.4), aba Work com modelo mais potente para criações pesadas. Login ok em 30/11.
8. **Anúncios e CTAs não são postados** — ficam só nas pastas de saída. Nada que não seja vídeo final para o público entra na fila.
9. **Perfil de voz do Fellipe:** não precisa por enquanto (ele aparece mais como narração/voz de fundo).
10. **Viral:** vídeo bem mais trabalhado; o app não edita esse formato por enquanto (só organiza).
11. **Convidados na thumb:** frame bom do vídeo → ChatGPT (projeto "Claude", Work) tira o fundo e aumenta a qualidade sem deformar rosto/expressão → PNG transparente.
12. **Curtos:** sempre pela skill `motion-curtos-fellipe` com uma referência de `Referencias_ClaudeMotion` (escolhida, ou sorteada se ninguém escolher); X1 da Sorte usa os arquivos de criação do X1 anterior.

13. **Nomes de pasta sem acento nem cedilha** (e curtos): o Leilão das Peças é `LDP` (ex.: `26-11-12_LDP-Ep1`). O app tira acentos/ç/espaços de qualquer nome de pasta ou arquivo que ele cria.
14. **Thumbs no YouTube pelo mLabs:** com teste A/B se o mLabs aceitar; se não, sem teste A/B (só a escolhida) e as outras ficam em `Thumbs/` com `Titulos-Alternativos.txt` para uso manual.
15. **Terça dos longos:** função condicional removida; o cronograma passa a ser editável nas Configurações (a terça fica desligada até religarem).
16. **Legenda do post dos curtos:** gerada com base nas anteriores ou do zero; sem emojis, curta.

### Ainda falta

Só confirmações técnicas, que o próprio Claude faz testando na **Fase 0**:
1. O que o `create_post` do mLabs aceita para YouTube: título, descrição, thumb personalizada, várias thumbs (teste A/B).
2. Se o Claude chamado pelo SDK consegue usar o Claude in Chrome (para o ChatGPT); se não, fica o modo semiautomático da seção 8.4.

## 15. Fora do escopo (por enquanto)

- Projeto do Premiere (tudo é renderizado por ffmpeg/Blender; o XML continua sendo gerado pela skill de cortes para quem quiser abrir).
- Acesso pelo celular ou por outro PC da rede.
- Conta/login no app, multiusuário.
- Postar direto nas redes sem o mLabs.

---

### Anotações da Fase 0
Verificação executada em 30/11/2026 neste PC:

- Ambiente criado em `%LOCALAPPDATA%\4GamersPM\venv`, Python 3.12.10. Dependências da prova em `requirements-fase0.txt`: SDK 0.2.189, psd-tools 1.27.0, MediaPipe 1.2.3, pywin32 312. Claude Code instalado: 2.1.332; Photoshop COM: 21.0.1; ffmpeg 9.0.2; RTX 3060, driver 621.14.
- `query(prompt=..., options=ClaudeAgentOptions(...))` funcionou com `cwd`, `cli_path` apontando ao Claude instalado, `setting_sources=["user", "project"]`, `permission_mode="dontAsk"`, `allowed_tools`, `resume` e `max_turns`. `tools=["ToolSearch", "Skill"]` e `skills="all"` expõem as skills. O teste só lista skills, não executa edição. O modo restrito é específico desta prova de leitura.
- Casos JSON, skills, mLabs e YouTube executados. `mcp__claude_ai_mLabs__list_profiles` retornou o perfil 4Gamers; `mcp__youtube-4gamers__listar_videos` retornou 22 vídeos para novembro/2026. Logs JSONL e session_id gravados em `26-11-26_Teste/.pm/logs/`. Permissões precisam do nome completo da ferramenta; JSON com erro não vale como sucesso.
- YouTube e Instagram inicialmente falhavam por dependências ausentes no Python global dos MCPs, incluindo `typing_extensions`. Instaladas as dependências requeridas pelos pacotes mcp/Google/requests/openpyxl; ambos passaram a conectar. A prova de leitura real foi realizada no YouTube.
- Skills encontradas incluem `motion-curtos-fellipe`, `anthropic-skills:edição-cortes-fellipe3`, `melhores-cortes-fellipe:melhores-cortes-fellipe` e `youtube-4gamers:publicacao-4gamers`.
- Claude in Chrome: ferramenta de abas não encontrada nessa sessão SDK. Usar o modo semiautomático da seção 8.4; isso não prova incompatibilidade em toda instalação.
- mLabs `create_post`: schema inspecionado sem executar. Título YouTube documentado em `videoTitles[].text`, com `channelSourceKey="youtube"`. `content` e `scheduleMessages[].message` existem, mas seu mapeamento para a descrição do YouTube não está explícito. `videoObjects[].coverUrl`, `imageId` e `screenshot` existem sem confirmação específica para thumbnails YouTube. Nenhum campo explícito de A/B de thumbs encontrado. **Descrição, thumbnail personalizada e A/B permanecem não confirmados**, sem suposição de suporte.
- PSD original lido: 162.673.751 bytes, 1920×1080, cerca de 0,42 s de leitura. Estrutura de grupos/textos/objetos inteligentes e máscaras conferida. Existem várias camadas `Fundo`: selecionar explicitamente `Thumb 1/Cenario/Fundo`.
- Teste Photoshop executado em cópia exclusiva: substituição de `Rodrigo_002` pelo recorte `Rodrigo_003.png`, textos `TESTE LOCAL` / `4GAMERS`, fundo roxo, categoria X1, exportação de PNG e gravação do PSD editável. É uma composição técnica de teste: o elemento central QuemSouEu do modelo foi mantido, não é uma thumb de publicação.
- Máscara gerada por MediaPipe com pose em coordenadas do documento, feather de 2 px, interseção com o alfa e contorno real da mesa extraído do PSD. A linha fixa y=884 cortava o corpo antes da borda visível e foi substituída pelo alfa real da mesa. Inspeção visual do recorte testado realizada; generalização para outras poses/convidados ainda precisa de avaliação na Fase 7.
- Execução completa com recorte/máscara/PSD/PNG: aproximadamente 13 s na última execução. Diálogos de perfil de cor silenciados somente durante a automação (`DialogModes.NO`), com restauração da opção anterior em `finally`.
- Quatro testes automatizados da ponte passaram: stream/log/resultado, erro de transporte, ausência de resultado final e rejeição de modo amplo na prova de conceito. Interface e servidor pertencem à próxima fase.

### Anotações da Etapa A
Janela pywebview 6.2.1 com WebView2, título e ícone local. Iniciador atualiza dependências mesmo com servidor já rodando. Edge é reserva somente se WebView2 não estiver disponível. Janela nativa aberta de verdade e health conferido; 24 testes passaram.


### Anotações da Fase 2
Exportadores lidos e chamados sem alteração dos scripts. Adaptador só configura SAIDA e bloqueia gravação dos arquivos de credencial. Cartões e download conferidos; 27 testes passaram, incluindo erro OAuth simulado em temporário. Novembro/2026: Instagram e TikTok gerados de verdade (v1); YouTube pendente por tentativa de gravar token renovado, bloqueada pelo limite da rodada. Resumo via Claude implementado, não executado por faltar YouTube. Continuação para Fase 3 autorizada pela regra de bloqueios da rodada.

### Anotações da Fase 3
Implementada tela de inventário/renomeação e prévia obrigatória; destinos duplicados e arquivos alterados são recusados. Journal é escrito antes de renomear. Preferências de foco por dispositivo são sugestões. 31 testes passaram. Uma cópia real de áudio do Ads foi inventariada, renomeada e desfeita com comparação de bytes. Validação de múltiplas câmeras e comparação editorial de takes permanecem pendentes; sincronismo está integrado, mas não foi aprovado em material multicâmera nesta rodada. Para duplicatas longas, mantém-se o nome do projeto anterior e sugere-se o próximo VideoN livre (não se move produção).

### Anotações da Fase 4
Implementados gate de renomeação, seleção de melhor áudio, fila/SSE, transcrição e diarização CUDA, reconhecimento pelos perfis existentes e tela de leitura. Validação real em cópia de 60 s: Whisper large-v3 na GPU, 13 segmentos; diarização CUDA em 39 s; perfis retornaram Rodrigo/Marcos. Desconhecidos usam Fellipe/Outro. O reconhecimento do script é probabilístico e sua precisão em vozes de bastidor permanece para revisão humana. 34 testes passaram. Dependências de mídia em instalador separado; torch/torchaudio 2.11.0+cu128 confirmado com CUDA disponível. Nenhum perfil ou token foi editado.

## Anotações da Fase 5 — formato e cortes
Identificação com evidência e confiança, confirmação editável, regras de formato compartilhadas e jobs Claude com sessões retomáveis. Artefatos são conferidos no disco; cortes exigem XML e MP4. Permissões locais limitam ferramentas e destinos de escrita.
Validado: 39 testes. Cópia de QuemSouEu identificada com confiança 0,9; skill configurada gerou duas versões XML/MP4 de 31,899 s a partir de 60 s, com CUDA/NVENC. O trecho contém bastidores e foi mantido explicitamente para testar a montagem; não é um corte editorial aprovado. Uma câmera apenas: troca multicâmera e aprovação humana continuam pendentes.

## Anotações da Fase 6 — biblioteca, motion e render
Índice com tipo/tags/duração/copyright e revisão manual preservada; filtro de trilhas livres e bloqueio Witcher/Toguro. Referência persistida, com exceção X1 anterior. Jobs de motion e melhores cortes chamam as skills locais; render final usa CUDA/NVENC, BELOW_NORMAL e versão livre em Exports.
Validado: 41 testes; API e tela da Biblioteca abertas sem erro JavaScript após correção; índice real com 1.186 itens. Teste real Ads concluído: MP4 1080×1920 de 59,993 s, H.264/AAC, -14,4 LUFS e render final Exports/26-11-26_Ads_Final_v1.mp4 com CUDA/NVENC. A sessão SDK interrompeu antes da composição final; os scripts gerados foram auditados e concluídos diretamente. A composição de pixels usou CPU e a codificação NVENC. A folha de contato final foi inspecionada; aceite autônomo completo ainda pendente. Não existe pasta PodCast nesta cópia dos projetos: aceite real de melhores cortes pendente de mídia de teste desse formato. As classificações por nome são heurísticas, não verificação jurídica da licença.

## Anotações da Fase 7 — textos, thumbs e imagens
Textos pela skill de publicação a partir de transcrição CUDA do render final, três pares editáveis, consulta de episódio local/YouTube/mLabs e reserva local idempotente na aprovação. Thumbs versionadas com três grupos, recortes independentes, textos editáveis, categoria e máscaras MediaPipe aplicadas via Photoshop; diálogos de perfil silenciados/restaurados. Importação PNG manual ou após 30 s estáveis em Downloads, frame de convidado, prompt e link do projeto Claude. Reserva rasterizada explícita disponível.
Validado: 43 testes, tela do projeto sem erros JavaScript, importação PNG com versionamento e reserva de episódio. Teste real X1 gerou três PNGs 1920x1080 e PSD com seis smart objects distintos mascarados e seis camadas de texto editáveis; imagens inspecionadas. Os textos usados nesse teste eram frases de teste. Ainda pendem aceite editorial, confirmação real de episódio/textos via serviços e generalização de máscaras para outras poses. Índice dos recortes marca expressão/olhar/braços como revisar; seleção semântica e inclusão automática de terceiro convidado no PSD não estão validadas. A reserva rasterizada usa recortes do modelo e não equivale ao resultado editável. Outro PC: executar instalar-thumbs.bat; Photoshop 2020 para o resultado editável.
A cópia independente de smart objects usa placedLayerMakeCopy, conforme exemplo da comunidade Adobe: https://community.adobe.com/questions-712/can-i-duplicate-groups-contain-smart-objects-but-make-a-new-s-o-via-copy-for-the-same-time-1170325 .

## Anotações da Fase 8 — agenda simulada
Calendário YAML editável nas Configurações, slots ativos em America/Sao_Paulo, ocupação remota e reservas locais, fila por projeto, editar/pular/aprovar, legendas dos curtos pela transcrição. Elegibilidade exclui Ads/CTAs, testes, intermediários e inserts. Aprovação percorre prepare → PUT → completed → create_post exclusivamente em simulador sem HTTP; repetições preservam o mesmo recibo. Nenhuma configuração habilita envio real.
Validado: 46 testes; Agenda aberta sem erros JavaScript, 30 dias de novembro; consulta real somente leitura retornou 39 agendamentos futuros do perfil exatamente 4Gamers. A resposta veio com prosa e um bloco JSON: parser corrigido e resultado reprocessado sem repetir consulta. Upload/postagem reais não executados por determinação desta rodada. Descrição, thumbnail e A/B reais do mLabs continuam sem schema confirmado, mostrados como pendências no recibo. Revisar as propostas e legendas antes de qualquer uso futuro fora do simulador.

## Anotações da Fase 9 — monitor e pipeline
Watchdog por polling (compatível com pastas sincronizadas), novas mídias estáveis por 30 s, ignora proxies/temporários, enfileira inventário e avisa no painel. Não renomeia automaticamente. Pipeline usa etapas centrais dos formatos, exige renomeação, para nas confirmações e verifica artefatos antes de pular etapas. Um worker global limita produção pesada; cliques repetidos no mesmo projeto retornam o job existente. Cancelamento de subprocessos Windows encerra a árvore iniciada pelo job. Reconfiguração de pasta invalida jobs antigos.
Validado: 49 testes, incluindo estabilidade e alteração durante cópia, exclusão de proxies, gate de renomeação, pausa/retomada, falha registrada e deduplicação. Teste real com áudio sintético no projeto Teste: inventário automático e notificação após estabilidade. O fluxo completo editorial de várias câmeras até melhores cortes ainda depende dos aceites humanos e de mídia PodCast disponível. Trabalhar em um único PC por projeto de cada vez: Nextcloud não é uma fila distribuída.

### Revisão de interface e Biblioteca — 01/12/2026
Pedido posterior do usuário substitui a revisão manual de copyright por pesquisa automática com fontes, sem aprovação por faixa. Biblioteca reorganizada preservada; catálogo local v2 com tipos por pasta, tags, gêneros/vibes inferidos, paginação/filtros/players e download JSON. Atualização real: 1.284 assets. Recortes de thumbs adaptados à pasta Fotos_Rodrigo-Marcos_SemFundo.
O job do catálogo usa a ponte única do Claude e tenta descobrir navegador interno antes do Chrome, envia somente nomes/caminhos relativos e valida a resposta por lote. Pesquisa incremental e metadados preservados para arquivos movidos com assinatura única; arquivos alterados invalidam a pesquisa. Licença liberada exige fonte e condições. Na execução real desta revisão, navegador interno não apareceu no SDK e Chrome estava desconectado: catálogo local pronto, pesquisa GPT pendente e explicitamente registrada, sem aceite de pesquisa real.
Agenda ganhou sete dias da semana e células contínuas entre meses. Projeto separado por etapas; Configurações com controles visuais de fluxo e horários, espaçamentos corrigidos em todas as páginas e menu na ordem solicitada. Validação: 58 testes, node --check e verificações de interface sem erros JavaScript. Aceites editoriais anteriores continuam pendentes conforme anotações de cada fase.

### Ajustes de Biblioteca/Fila após revisão do Desktop — 01/12/2026
Progresso da pesquisa por checkpoint, histórico integral copiável e texto do console selecionável. Separação entre fontes citadas e tags inferidas. Assets visuais usam Tema/Uso baseados em nome/pasta; áudios usam Gênero/Vibe. Três tamanhos de card e lista com os controles dos Projetos. Preservadas retentativas e stderr implementados pelo Desktop. 63 testes e validação de interface; catálogo ajustado sem nova pesquisa (3.800 itens, 140 classificações mantidas, 46 áudios pendentes). A pesquisa real dos pendentes não foi executada nesta rodada.
