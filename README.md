> **Atualização 04/12/2026 — preview 2:** o estado mais recente está em [RELATORIO_RODADA_2026-12-04.md](./RELATORIO_RODADA_2026-12-04.md). A versão acrescenta Codex editorial, Editio, revisão automática, caixa de comentários e adaptador de envio mLabs. O Despachante inicia em **modo ensaio**. As seções históricas abaixo que dizem que não existe envio descrevem a versão anterior. O fluxo público completo ainda não foi validado nesta rodada.
# 4Gamers Project Manager

## Rodada automática — resumo

**Versão 0.9.0 de teste**, com envio de redes sociais exclusivamente simulado. Os módulos estão implementados; os aceites editoriais e limitações abaixo não equivalem a aprovação para produção.

| Etapa | Entrega e validação real |
|---|---|
| A | Janela própria WebView2, logo e servidor independente; abertura real neste PC. |
| 2 | Instagram e TikTok de novembro/2026 gerados. YouTube bloqueado pela proibição de renovar token; resumo real depende dele. |
| 3 | Inventário, prévia, renomeação e desfazer testados em cópia. Sincronismo multicâmera ainda exige conferência. |
| 4 | Whisper e diarização CUDA em cópia de 60 s; falantes visíveis. Identidades precisam de revisão editorial. |
| 5 | Identificação QuemSouEu e XML/MP4 reais em cópia de 60 s. Corte de bastidores de teste, não aprovado editorialmente. |
| 6 | Biblioteca real com 1.186 itens, referências e jobs de motion/cortes. Motion Ads de 59,99 s gerado; montagem final precisou de recuperação direta após interrupção do SDK. Falta aceite autônomo completo e mídia PodCast para melhores cortes. |
| 7 | Três PNGs 1920×1080 e PSD editável X1 gerados e inspecionados em cópia, com máscaras e recortes diferentes. Textos do teste eram manuais; consulta real de episódio/textos e classificação semântica dos recortes ainda precisam de validação. |
| 8 | Agenda, calendário e aprovação simulada testados. Consulta somente leitura validada com 39 agendamentos de 4Gamers; zero publicações. |
| 9 | Watchdog de 30 s, aviso real com áudio sintético e pipeline que para nas confirmações; retomada e deduplicação testadas. |

**Verificação:** 49 testes passaram; JavaScript verificado e telas Biblioteca, Projeto e Agenda conferidas no navegador. Testes de mídia somente no projeto Teste. Modelo PSD, mídias de produção, scripts externos e credenciais não foram alterados pela rodada.

**Para o Rodrigo:** testar com cópias multicâmera, revisar cortes/máscaras, confirmar episódios e licenças das trilhas e fornecer um PodCast de teste. O índice de recortes marca expressões como “revisar”; a reserva sem Photoshop é rasterizada e usa recortes do modelo. A inclusão de um terceiro convidado no PSD exige ajuste manual. Thumbnail personalizada, descrição e A/B reais do mLabs têm schema pendente; esta versão não envia posts.

**YouTube:** o exportador tentou renovar o token e foi bloqueado: `PermissionError: Renovação de token bloqueada nesta rodada. Execute o login manualmente fora do aplicativo.` Executar o login oficial das ferramentas fora do app e tentar o relatório novamente.

### Usar e atualizar em outros PCs

1. Clone `https://github.com/fd4gm/4GamersProjectManager.git` ou atualize a cópia existente com [Atualizar.bat](Atualizar.bat). Ele usa `git pull --ff-only`, preserva alterações locais e recusa atualização com jobs ativos.
2. Dê dois cliques em [Iniciar.bat](Iniciar.bat). A instalação inicial é automática; Python 3.12 e WebView2 precisam estar disponíveis.
3. Ajuste os caminhos em Configurações. Para CUDA, use [instalar-midia.bat](instalar-midia.bat); para thumbs, [instalar-thumbs.bat](instalar-thumbs.bat), Photoshop e o modelo de pose. Claude Code, login/skills e ferramentas externas precisam existir em cada PC.
4. Não copie venv, banco de jobs ou credenciais entre PCs. Formatos, projetos e estado acompanham a pasta sincronizada. **Use um PC por projeto de cada vez**; a fila é local, não distribuída pelo Nextcloud.

Aplicativo local para organizar edição e publicação. Construção por fases conforme a [especificação](ESPECIFICACAO.md).

## Estado atual

**Versão de teste até a Fase 9.** Painel, renomeação, processamento em fila, biblioteca, textos/thumbs, agenda simulada e pipeline, com os limites do resumo acima.

## Abrir o aplicativo

Dê dois cliques em [Iniciar.bat](Iniciar.bat). Ele prepara as dependências quando necessário, inicia o servidor em `127.0.0.1:8765` e abre uma janela própria com pywebview/WebView2. Na primeira execução, a instalação pode levar alguns minutos e requer internet. Depois, a interface funciona com todos os arquivos locais; não usa CDN.

Pré-requisitos: Windows, Python **3.12 ou superior** e WebView2 Runtime (Edge como reserva). O iniciador procura Python 3.12 no local padrão, pelo launcher `py -3.12` ou pelo `python` do PATH. O diagnóstico informa se ffmpeg, ffprobe, Claude Code, GPU NVIDIA e Photoshop estão disponíveis; a ausência dessas ferramentas não impede abrir o painel.

Se preferir preparar o ambiente antes, execute [instalar.bat](instalar.bat). Em outro PC: clone este repositório, execute o instalador e ajuste as pastas em **Configurações**. Não copie o venv entre computadores.

Ao abrir novamente, o iniciador reutiliza o servidor existente. Fechar a janela não encerra o servidor, então os jobs continuam. A porta só escuta neste PC. Se outro programa ou outra cópia deste repositório ocupar a porta 8765, o iniciador informa o conflito sem encerrá-lo.

### O que está disponível

- **Projetos:** lista as pastas com data/formato, mais recentes primeiro; busca, filtros, leitura do estado existente, detalhes e abertura no Explorador. Projetos sem estado aparecem como **Não iniciado**; o app não deduz que um vídeo já foi editado apenas pela existência de arquivos.
- **Novo projeto:** data e formato, prévia do nome e cópia de `1_ProjetoBase`, preservando o modelo. Cria `.pm/estado.json` com renomeação aguardando confirmação. Longos repetidos no dia recebem o próximo sufixo VideoN livre.
- **Configurações:** salvar pastas, sugerir caminhos do Nextcloud e verificar existência/escrita e ferramentas do sistema. Detectar não salva automaticamente. A entrada mLabs é opcional.
- **Fila de jobs:** teste que conta até 10, progresso, cancelamento, reenvio e histórico via SSE. Os jobs ficam no SQLite; uma execução interrompida pelo encerramento do servidor aparece como erro na próxima abertura, e pode ser reenviada.
- **Exibição dos projetos:** botões para diminuir/aumentar os cards (pequeno, médio, grande) e modo lista com detalhes (etapa, progresso, status, erro); a escolha fica salva no navegador.
- **Formatos de vídeo:** adicionar e excluir nas Configurações. A lista fica em `<pasta de projetos>/_formatos.json` (compartilhada pelo Nextcloud entre os PCs); sem o arquivo, vale a lista padrão. O nome na pasta é sugerido sem acento/ç/espaço. Excluir um formato não mexe nos projetos que já existem.
- **Interface:** tema das referências, logo local e sons de interação. Trocar entre Projetos, Fila de jobs e Configurações não recarrega a página (htmx boost), então o som não é cortado. Volume geral no slider das Configurações (padrão 40%) e opção de silenciar no topo, ambos salvos no navegador.

O botão de contagem não chama o Claude nem processa mídias. Os botões de produção usam ferramentas locais e o login Claude do computador. A Agenda permanece em modo simulado.

### Onde os dados ficam

- Configurações: `%APPDATA%\4GamersPM\config.json`.
- Ambiente: `%LOCALAPPDATA%\4GamersPM\venv`.
- Jobs: `%LOCALAPPDATA%\4GamersPM\jobs.db`.
- Logs de início: `%LOCALAPPDATA%\4GamersPM\servidor-erros.log`, `servidor.log` e `instalacao.log`.
- Estado dos projetos: `<projeto>/.pm/estado.json`, com escrita atômica.

Para validar sem usar projetos de produção: instalar [requirements-dev.txt](requirements-dev.txt) no venv e executar `python -m pytest tests -q` com o Python do ambiente. Os testes criam seus próprios modelos em pastas temporárias e verificam troca de caminhos, cópia, duplicidade, segurança das rotas, cancelamento, recuperação e reconexão SSE. [tests/smoke_local.py](tests/smoke_local.py) testa um servidor já aberto, incluindo diagnóstico e contagem real, sem modificar projetos.

## Provas da Fase 0

As provas de conceito da Fase 0 continuam disponíveis separadamente:

- Python 3.12.10; ambiente isolado em `%LOCALAPPDATA%\4GamersPM\venv`.
- Claude Code local via SDK: JSON, descoberta de skills, leitura mLabs e YouTube testados.
- Photoshop 2020 via COM: cópia versionada do modelo, texto editável, fundo, categoria, substituição de objeto inteligente, máscara MediaPipe e PNG 1920×1080 testados.
- Diálogos do Photoshop desativados apenas durante a chamada e restaurados em `finally`; as preferências de cor não são alteradas.
- Chrome indisponível na sessão SDK testada: adotar o fluxo semiautomático previsto na especificação.
- Schema do mLabs confirma títulos de YouTube; thumbnail personalizada, A/B e mapeamento da descrição permanecem não confirmados. Nenhuma publicação foi feita.

Os testes de imagem validam um recorte de Rodrigo. A qualidade de máscaras para outras poses e convidados ainda exige validação visual; este código é uma prova de conceito, não um gerador de thumbs pronto para produção.

## Executar os testes

PowerShell, na raiz deste repositório:

```powershell
$env:PYTHONIOENCODING = 'utf-8'
$pmPython = "$env:LOCALAPPDATA\4GamersPM\venv\Scripts\python.exe"
& $pmPython -m pip install -r requirements-fase0.txt
& $pmPython -m spikes.diagnostico
& $pmPython -m spikes.inspecionar_sdk
& $pmPython -m spikes.teste_claude json
& $pmPython -m spikes.teste_claude skills
& $pmPython -m spikes.teste_claude mlabs --ferramenta mcp__claude_ai_mLabs__list_profiles
& $pmPython -m spikes.teste_claude youtube --ferramenta mcp__youtube-4gamers__listar_videos
& $pmPython -m spikes.teste_claude schema
& $pmPython -m spikes.teste_claude chrome
& $pmPython -m pytest tests -q
```

As consultas do Claude usam o login e os serviços conectados do usuário e consomem sua cota. Logs completos ficam em `26-11-26_Teste/.pm/logs/`; não devem ser publicados, pois podem conter dados dos serviços conectados. O modo `dontAsk` autoriza somente as ferramentas explicitamente listadas. Os nomes dos MCPs podem variar entre PCs: conferir a descoberta no log antes de alterar os argumentos.

Para inspecionar o PSD sem abrir o Photoshop:

```powershell
& $pmPython -m spikes.teste_photoshop
```

Para o teste completo de imagem, instalar o modelo oficial de pose e exportar:

```powershell
New-Item -ItemType Directory -Force spikes/modelos
Invoke-WebRequest 'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task' -OutFile spikes/modelos/pose_landmarker_full.task
& $pmPython -m spikes.teste_photoshop --exportar
```

Cada execução cria uma pasta exclusiva em `26-11-26_Teste/.pm/spikes/`. O PSD modelo nunca é salvo pelo teste. O PNG com máscara chama-se `Thumb-1_mascara.png`; conferir visualmente antes de considerar o caso aprovado.

## Direção visual da interface

Seguir [index-1.html](ReferenciasVisuais/index-1.html) e [index-2.html](ReferenciasVisuais/index-2.html): fundo azul-escuro `#0b0e17`, painéis `#151b2b`, bordas `#30394e`, roxo `#9980ff`, verde-menta `#51e6c2`, cantos arredondados e tipografia de sistema. Usar o [logo](assets/logo-4gamers.png) e os [sons locais](assets/sfx/) com opção de silenciar.

## Etapa A — janela própria
Implementada e aberta neste PC com o título 4Gamers Project Manager; servidor independente reutilizado. Ícone ICO derivado do PNG local, menus de contexto desativados pelo backend WebView2 em modo normal. 24 testes passaram. Fechar a janela mantém o servidor. Documentação consultada: https://pywebview.flowrl.com/api/ .


## Fase 2 — relatórios
Tela de relatórios com mês, três cartões independentes, download, comando/código/stdout/stderr e diagnóstico. Fila persistente executa os exportadores existentes com destino configurado; cancelar interrompe o subprocesso. Resumo opcional usa Claude, exige três planilhas e não sobrescreve resumo existente.
Validado: 27 testes; página aberta; exportação real de novembro/2026 gerou Instagram e TikTok v1 em `_relatorios`. YouTube bloqueou a gravação do token renovado. Resumo real pendente pela falta da terceira planilha.

## Bloqueios para o Rodrigo
- Fase 2 / YouTube: `PermissionError: Renovação de token bloqueada nesta rodada. Execute o login manualmente fora do aplicativo.` O exportador tenta salvar a renovação; a rodada proíbe alterar tokens. Executar `python _ferramentas/youtube/login.py` fora do app e gerar novamente. Instagram/TikTok concluíram sem alteração de credenciais pelo app.

## Fase 3 — renomeação
Inventário ffprobe, agrupamento temporal com tolerância de 20 s, regras YAML, frame do meio e prévia de áudio, focos múltiplos, nomes ao vivo, prévia confirmada, journal e desfazer. Sugestão de Video1/Video2 para duplicatas longas preserva o projeto anterior. Sincronismo chama o script existente sobre cópias WAV de até 120 s; falhas ficam visíveis para revisão.
Validado: 31 testes e cópia real de um microfone do Ads dentro de `26-11-26_Teste/.pm/validacoes`, incluindo ffprobe, aplicar e desfazer com conteúdo idêntico. Tela do projeto aberta. A comparação humana de takes de várias câmeras e qualidade da correlação ainda não foi validada; o app não trata horários como prova de sincronismo.

## Fase 4 — transcrição
Fila de transcrição bloqueada antes da renomeação; seleção de microfone por take, WAV 16 kHz, Whisper CUDA, diarização CUDA, comparação com perfis pelo `quem_fala.py` existente e leitura na tela. Desconhecidos aparecem como Fellipe/Outro. Saídas em execuções separadas de `CorteAuto/transcricao`.
Validação real: cópia de 60 s do Ads no projeto Teste; Whisper large-v3 gerou 13 segmentos (3 s de inferência); pyannote rodou em CUDA (39 s); reconhecimento retornou Rodrigo/Marcos. A exatidão editorial das identidades não foi auditada por uma pessoa. 34 testes passaram. Em outro PC execute `instalar-midia.bat`; requer NVIDIA/CUDA e acesso aos modelos Hugging Face. Referência de instalação CUDA: https://pytorch.org/get-started/previous-versions/ .

## Fase 5 — formato e cortes
Identificação com evidência e confiança, confirmação editável, regras de formato compartilhadas e jobs Claude com sessões retomáveis. Artefatos são conferidos no disco; cortes exigem XML e MP4. Permissões locais limitam ferramentas e destinos de escrita.
Validado: 39 testes. Cópia de QuemSouEu identificada com confiança 0,9; skill configurada gerou duas versões XML/MP4 de 31,899 s a partir de 60 s, com CUDA/NVENC. O trecho contém bastidores e foi mantido explicitamente para testar a montagem; não é um corte editorial aprovado. Uma câmera apenas: troca multicâmera e aprovação humana continuam pendentes.

## Fase 6 — biblioteca, motion e render
Índice com tipo/tags/duração/copyright e revisão manual preservada; filtro de trilhas livres e bloqueio Witcher/Toguro. Referência persistida, com exceção X1 anterior. Jobs de motion e melhores cortes chamam as skills locais; render final usa CUDA/NVENC, BELOW_NORMAL e versão livre em Exports.
Validado: 41 testes; API e tela da Biblioteca abertas sem erro JavaScript após correção; índice real com 1.186 itens. Teste real Ads concluído: MP4 1080×1920 de 59,993 s, H.264/AAC, -14,4 LUFS e render final Exports/26-11-26_Ads_Final_v1.mp4 com CUDA/NVENC. A sessão SDK interrompeu antes da composição final; os scripts gerados foram auditados e concluídos diretamente. A composição de pixels usou CPU e a codificação NVENC. A folha de contato final foi inspecionada; aceite autônomo completo ainda pendente. Não existe pasta PodCast nesta cópia dos projetos: aceite real de melhores cortes pendente de mídia de teste desse formato. As classificações por nome são heurísticas, não verificação jurídica da licença.

## Fase 7 — textos, thumbs e imagens
Textos pela skill de publicação a partir de transcrição CUDA do render final, três pares editáveis, consulta de episódio local/YouTube/mLabs e reserva local idempotente na aprovação. Thumbs versionadas com três grupos, recortes independentes, textos editáveis, categoria e máscaras MediaPipe aplicadas via Photoshop; diálogos de perfil silenciados/restaurados. Importação PNG manual ou após 30 s estáveis em Downloads, frame de convidado, prompt e link do projeto Claude. Reserva rasterizada explícita disponível.
Validado: 43 testes, tela do projeto sem erros JavaScript, importação PNG com versionamento e reserva de episódio. Teste real X1 gerou três PNGs 1920x1080 e PSD com seis smart objects distintos mascarados e seis camadas de texto editáveis; imagens inspecionadas. Os textos usados nesse teste eram frases de teste. Ainda pendem aceite editorial, confirmação real de episódio/textos via serviços e generalização de máscaras para outras poses. Índice dos recortes marca expressão/olhar/braços como revisar; seleção semântica e inclusão automática de terceiro convidado no PSD não estão validadas. A reserva rasterizada usa recortes do modelo e não equivale ao resultado editável. Outro PC: executar instalar-thumbs.bat; Photoshop 2020 para o resultado editável.
A cópia independente de smart objects usa placedLayerMakeCopy, conforme exemplo da comunidade Adobe: https://community.adobe.com/questions-712/can-i-duplicate-groups-contain-smart-objects-but-make-a-new-s-o-via-copy-for-the-same-time-1170325 .

## Fase 8 — agenda simulada
Calendário YAML editável nas Configurações, slots ativos em America/Sao_Paulo, ocupação remota e reservas locais, fila por projeto, editar/pular/aprovar, legendas dos curtos pela transcrição. Elegibilidade exclui Ads/CTAs, testes, intermediários e inserts. Aprovação percorre prepare → PUT → completed → create_post exclusivamente em simulador sem HTTP; repetições preservam o mesmo recibo. Nenhuma configuração habilita envio real.
Validado: 46 testes; Agenda aberta sem erros JavaScript, 30 dias de novembro; consulta real somente leitura retornou 39 agendamentos futuros do perfil exatamente 4Gamers. A resposta veio com prosa e um bloco JSON: parser corrigido e resultado reprocessado sem repetir consulta. Upload/postagem reais não executados por determinação desta rodada. Descrição, thumbnail e A/B reais do mLabs continuam sem schema confirmado, mostrados como pendências no recibo. Revisar as propostas e legendas antes de qualquer uso futuro fora do simulador.

## Fase 9 — monitor e pipeline
Watchdog por polling (compatível com pastas sincronizadas), novas mídias estáveis por 30 s, ignora proxies/temporários, enfileira inventário e avisa no painel. Não renomeia automaticamente. Pipeline usa etapas centrais dos formatos, exige renomeação, para nas confirmações e verifica artefatos antes de pular etapas. Um worker global limita produção pesada; cliques repetidos no mesmo projeto retornam o job existente. Cancelamento de subprocessos Windows encerra a árvore iniciada pelo job. Reconfiguração de pasta invalida jobs antigos.
Validado: 49 testes, incluindo estabilidade e alteração durante cópia, exclusão de proxies, gate de renomeação, pausa/retomada, falha registrada e deduplicação. Teste real com áudio sintético no projeto Teste: inventário automático e notificação após estabilidade. O fluxo completo editorial de várias câmeras até melhores cortes ainda depende dos aceites humanos e de mídia PodCast disponível. Trabalhar em um único PC por projeto de cada vez: Nextcloud não é uma fila distribuída.

### Atualização de interface e catálogo — 01/12/2026

- Menu: Projetos → Agenda → Relatórios → Biblioteca → Fila de jobs → Configurações.
- Espaçamento interno uniforme; projeto dividido em Mídias, Edição, Publicação e Automação, sem blocos de resultados vazios. Configurações com formulários de etapas e calendário, sem editar JSON/YAML à mão.
- Agenda mensal com sete colunas, dias da semana, continuidade entre meses, hoje destacado e navegação anterior/próximo/hoje.
- Biblioteca em cards de 24 itens por página, filtros de tipo/pasta/gênero/vibe/licença, busca sem acentos, imagens e players de áudio/vídeo. Download do catálogo JSON pela interface.
- Índice `_indice.json` versão 2 na Biblioteca: reconhece a organização atual, prioriza pastas Musicas/Sfx sobre extensão e mantém pesquisa ao mover arquivos quando a assinatura anterior é única. Alteração de conteúdo invalida metadados de pesquisa. Não move nem renomeia mídias.
- Atualização real encontrou 1.284 arquivos: 91 músicas, 95 SFX, 946 imagens, 134 vídeos, 16 personagens e 2 modelos 3D. Recortes de thumbs usam `Imagens/ParaThumb/Fotos_Rodrigo-Marcos_SemFundo`, com compatibilidade para a pasta antiga.
- O job pesquisa na internet, pelo próprio Claude (WebSearch/WebFetch), só **músicas e efeitos sonoros**, em lotes de 10 salvos a cada lote. Guarda fontes, condições, gêneros, vibes e tags; sem fonte verificável, não marca como livre. Imagens, vídeos e o resto ficam com as tags do nome e da pasta. Pesquisas já feitas são reaproveitadas. Detalhes em `MUDANCAS_CLAUDE_DESKTOP.md`.
- O navegador embutido do Claude Desktop não existe para o Claude chamado pelo SDK, e o Claude in Chrome depende da extensão conectada. Por isso a pesquisa da Biblioteca deixou de usar o ChatGPT (01/12/2026).
- Validação: 58 testes passaram; JavaScript validado; navegação, filtros, calendário, projeto e formulários conferidos no navegador sem erros JavaScript. Envio mLabs continua simulado.

### Biblioteca e logs — revisão de 01/12/2026 (tarde)
Controles de visualização iguais aos Projetos: diminuir/aumentar cards e alternar lista. Cards pequenos sem tags; preferência por PC. Imagens/vídeos/modelos filtrados por Tema/Uso inferidos do nome/pasta, sem gêneros musicais indevidos. Áudios mantêm Gênero/Vibe. Fila com Copiar log completo e texto selecionável, diagnóstico visível e progresso por checkpoint que não zera durante mensagens do SDK. Integra correções do Desktop de pesquisa web, stderr e novas tentativas limitadas. Catálogo de 3.800 itens preservado, com 140 áudios classificados; 46 ainda pendentes de retomada real. 63 testes passaram; verificações de interface realizadas. Detalhes em RETORNO_CODEX_PARA_CLAUDE.md.

### Central de produção (prévia, 03/12/2026)
A página inicial reúne os quatro gerentes em duas barras laterais. Projetos em `/projetos`; conversa por sessão acessível no projeto. Vigilante e Artífice ainda são destinos sem motor implementado. A edição e a agenda preservam o fluxo existente. A produção integralmente autônoma e o executável distribuível ainda não estão prontos.

### Prévia executável dos gerentes — 03/12/2026
- Vigilante: fontes RSS/Atom e APIs JSON configuráveis; coleta diária enquanto o servidor estiver ativo; catálogo em `<Projetos>/_central/Vigilante`, deduplicação por URL e expiração 1/4/7/14 dias. A nota vem da configuração da fonte, não de uma classificação automática de importância. Instagram, TikTok e Trends ainda precisam de conectores.
- Artífice: composição de 1 a 10 slides, PNG 1080×1350 e PSD RGB composto (sem camadas de texto); briefing JSON preserva texto, legenda e fontes. Ação Criar com IA usa Claude para preparar a pauta do catálogo. Ainda não há geração autônoma diária de peças nem todos os layouts editoriais propostos.
- Tecelão: organização reversível e processamento do projeto com identificação de formato; aprovação automática de formato só acima de confiança 0,85. Monitor opcional espera 120 segundos de estabilidade de todos os arquivos em Midia. Identidades desconhecidas ficam genéricas. Fluxo ainda pode parar nas confirmações do pipeline existente. Não há inbox global com criação/nomeação automática de projetos ou montagem combinatória de anúncios implementada.
- Despachante: recebimento idempotente das peças; publicação externa aguarda conexão e implementação do envio real. A agenda de vídeos existente continua disponível. Nenhum post foi enviado.
- Executável: `scripts/build-release.ps1` compila launcher Windows com os fontes embutidos. Extrai em LocalAppData e chama o instalador existente; requer Python 3.12, internet na primeira instalação e ferramentas de mídia/Claude configuradas. Não é um pacote offline com Python/GPU embutidos. Teste de extração aprovado; 94 testes passaram.

Atualização: o Vigilante permite definir até 10 peças por coleta e nota mínima. Pautas inéditas podem seguir automaticamente para o Artífice, que usa Claude para o briefing e entrega ao Despachante após gerar os arquivos. A origem factual é preservada. O envio externo continua aguardando integração; não foi simulado como publicação concluída. As quatro páginas foram verificadas no navegador com duas barras visíveis, sem overflow horizontal ou erros de JavaScript.
