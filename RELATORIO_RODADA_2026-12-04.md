# Rodada de integração — 04/12/2026

## Escopo e estado real

Esta rodada segue as decisões novas do Rodrigo registradas em [RETORNO_CODEX_PARA_CLAUDE.md](./RETORNO_CODEX_PARA_CLAUDE.md), especialmente os itens A–H da noite de 04/12, e as integrações descritas em [MUDANCAS_CLAUDE_DESKTOP.md](./MUDANCAS_CLAUDE_DESKTOP.md). As entradas anteriores desses documentos foram preservadas.

Base: commit `611d687`. Versão de distribuição preparada: **1.0.0-preview.3**. É uma versão de teste ampliada, não uma declaração de que a produção completa de qualquer vídeo já foi validada sem supervisão. Não houve publicação, agendamento real de post ou resposta pública durante os testes desta rodada. Houve um upload técnico de imagem sintética no mLabs, sem postagem.

## 1. Codex: textos, revisão e continuidade

Foi criado [app/codex_bridge.py](./app/codex_bridge.py), que localiza o executável instalado, envia o prompt por stdin, usa sandbox somente leitura e exige saída JSON validada pelo Pydantic. Não lê nem copia tokens de autenticação. Cada chamada registra o contrato, o resultado e o identificador da sessão em `.pm/codex` do projeto.

Textos de YouTube e legendas de curtos passaram para Codex. Há prompts separados para carrossel, story, comunidade, comentários, classificação, tendências e revisão em [app/prompts/codex/](./app/prompts/codex/). Para YouTube, o conteúdo da skill local `publicacao-4gamers` é incorporado quando disponível.

A retomada `codex exec resume` foi testada de verdade com um dado sintético. As respostas editoriais entram no log com identificação **Codex**, não como se fossem respostas do Claude. A chamada de retomada conserva a mesma sessão e o contrato de saída.

## 2. Tecelão e entrada de mídia

O motor padrão passou a ser **Editio Absoluta**, selecionável em Configurações → Tecelão. O motor legado permanece disponível. [app/editio.py](./app/editio.py) oferece detecção sem IA e execução por etapa, com a sessão Editio preservada no projeto e tempos de execução específicos. Confere existência, extensão e confinamento dos arquivos retornados dentro do projeto. O prompt exige resumo normalizado da transcrição e mantém os arquivos de transcrição/diarização em CorteAuto.

A etapa de detecção foi executada em um projeto existente: reconheceu etapas prontas sem iniciar render. **Não foi reeditado nem renderizado um vídeo real inteiro nesta rodada.** Sincronismo, diarização, pré-roll e qualidade editorial continuam exigindo a validação da Editio no material real; não há promessa de erro zero.

A pasta `_Entrada`, dentro da raiz configurada de projetos, agora pode receber arquivos soltos/subpastas. Com Tecelão automático ligado:

1. Aguarda 120 segundos sem alteração no conjunto de arquivos.
2. Copia um lote para uma pasta provisória de projeto, usando o modelo quando disponível.
3. Confere tamanho e alteração durante a cópia; não sobrescreve colisões.
4. Preserva os originais na entrada e grava um journal.
5. Enfileira o Tecelão, identifica o formato e renomeia o projeto provisório.
6. Atualiza o histórico dos jobs para o nome novo.

O journal permite reconhecer um lote já copiado após interrupção, mesmo se o marcador global estiver ausente. A estabilidade de dois minutos é uma heurística de chegada, não uma prova de que nenhum arquivo adicional virá depois.

No pipeline Editio, textos e thumbs produzidos seguem para a revisão do Despachante em vez de exigirem aprovação humana de cada etapa. A entrega final de vídeo é idempotente pelo caminho do render e exclui formatos sem postagem, Ads, CTAs e Viral. Confirmações por ambiguidade ou erro real não são ignoradas.

## 3. Conversas, Central e navegação

A conversa de projeto reúne o histórico de todas as suas execuções, inclusive Tecelão e pipeline, sem o limite global de 100 jobs. Continua permitindo responder/retomar a sessão parada e orientar sessões Claude locais que aceitam esse recurso.

Produções avulsas têm uma conversa própria, acessível pelo job. Responder retoma a sessão Codex da última peça daquela execução e gera nova versão, preservando as anteriores. A caixa de texto fica salva localmente. Uma execução com várias peças continua pela **última peça**, não por todas simultaneamente.

A Central passou a listar projetos, peças e execuções, com estado, etapas, progresso e link para o job correto. Há filtros de gerente, estado e data inicial; contadores de execução, erro, reprovação e agendamentos do dia/semana. Esses indicadores de agendamento são dos recibos locais, não substituem as métricas das redes.

As duas barras foram mantidas. A barra estreita continua com SVGs `#ebebee` e Configurações no rodapé. A segunda barra varia por gerente. Configurações tem seções Geral, Vigilante, Tecelão, Artífice, Despachante, Contas e Interface/sons. Algumas seções apontam para o editor específico do gerente, evitando duplicar a mesma configuração em dois lugares.

## 4. Vigilante

Depois da coleta, o Codex classifica lotes de até 20 pautas: nota, tags e duplicata. Valida IDs, rejeita omissões/repetições e ciclos de duplicatas. A expiração usa a nota por item e a data original da coleta: até 3 = 1 dia; até 5 = 4; até 8 = 7; acima de 8 = 14. Duplicatas semânticas deixam de alimentar a produção automática.

O catálogo preserva a imagem fornecida pelo feed, inclusive `picture` do Google Trends. Foi adicionado atalho para Google Trends Brasil, cujo feed oficial respondeu HTTP 200 no teste. TikTok `discovery_search` pode ser incluído na coleta; termos são tratados como sinais de interesse, não como fatos comprovados.

**Instagram por hashtag:** a descoberta de ferramentas confirmou que o MCP `instagram-4gamers` instalado não oferece essa operação. Ela não foi simulada. O conector atual fornece métricas e posts da própria conta. RSS/APIs JSON continuam disponíveis como fontes alternativas.

## 5. Artífice e bancos de imagens

Os PSDs deixaram de ser arquivos chapados: têm camadas raster separadas de fundo, identidade, título, corpo, numeração e foto opcional, usando `psd-tools`. O PNG é composto dessas mesmas camadas. Os textos ficam também no briefing JSON, mas **não são camadas tipográficas nativas editáveis do Photoshop**.

Tamanhos: feed/carrossel 1080×1350; story 1080×1920; comunidade 1080×1080. Há conferência de transbordamento de texto. A composição aceita fotografia local por slide. Novas versões recebem pastas novas, sem sobrescrever o trabalho anterior.

Gerar avulso permite pedido livre, tipo, quantidade e destino: pasta personalizada sem agendamento ou entrega ao Despachante. Comunidade YouTube fica como tarefa manual para o Studio. **Geração de vídeo a partir apenas de texto não foi implementada nesse formulário**: vídeo continua pelo projeto com suas mídias no Tecelão.

A tela de bancos pesquisa Pixabay e Unsplash pelo módulo Python existente. Downloads guardam créditos e metadados. Unsplash só é acionado por busca manual, com controle local de 50 buscas/hora; a cota real da conta ainda pode ser compartilhada com outros clientes. A indexação lê `_fontes.json` e preserva autoria, tags, licença e crédito sem mandar esses arquivos para nova pesquisa de licença.

**Ainda não entregue:** importação automática da futura pasta de modelos de design; layouts especializados de podcast em tela dividida; geração de elementos visuais pelo Codex CLI. A composição atual é um layout base com foto opcional, não uma reprodução automática de referências de design.

## 6. Despachante

[app/despachante.py](./app/despachante.py) implementa revisão por contrato, reservas e envio separado. O fluxo é:

- Imagens: entrega os PNGs/JPGs reais ao Codex.
- Vídeos: prepara uma grade distribuída pela duração e sequência dos primeiros três segundos, incluindo transcrição e textos no contexto. Isso não equivale a assistir ao vídeo inteiro nem comprova sincronismo audiovisual.
- Falha/incapacidade do Codex: tenta Claude com o mesmo contrato.
- Reprovação: retoma a conversa de origem para gerar nova versão. Até duas devoluções; terceira reprovação vira `precisa_humano`.
- Aprovação: reserva horário compatível com tipo, redes, dia e hora, respeitando limite diário e ocupação local/remota conhecida.
- Ensaio: registra a reserva sem chamar criação de post.
- Modo real: prepara upload, envia bytes, espera processamento, chama `create_post` com `requestId` estável e salva o recibo.

Há pausa global, modo ensaio padrão, limite diário por rede aplicado às reservas, regras múltiplas por tipo, calendário mensal com seleção de dia e lista de entregas. Conectar perfil identifica especificamente **4Gamers**, não o perfil 4Gamers 2. Envios sem confirmação ficam `envio_incerto` e não são repetidos automaticamente. A pausa é conferida também antes da criação do post.

Foram validados os contratos reais de perfis, upload/processamento e leitura de agendamentos. Os retornos reais usam `state`/`imageId` no upload e `schedules`/`channelSourceKey` no calendário; o código foi ajustado a eles.

**Limitações ainda presentes:** não houve teste de criação pública de post; reconciliação de envio incerto é manual; o calendário mostra o dia e suas reservas, mas ainda não permite arrastar ou escolher manualmente qualquer peça/horário; correções de vídeo retornam a motion/render, sem um roteador completo de alterações exclusivamente textuais. Uma correção posterior de peça já agendada não cancela automaticamente o agendamento anterior.

## 7. Comentários e directs

A caixa local guarda mensagem, rascunho, estado e recibo em SQLite. Possui atualização manual/periódica, período de posts, teto por execução, sugestão Codex editável, envio individual e opção automática. A reserva de envio acontece antes da chamada pública; falha incerta bloqueia repetição.

- **YouTube:** leitor do módulo local com paginação dos posts recentes e conferência das respostas do canal. Login real validado: 6 comentários retornados, 4 já respondidos. Nenhuma resposta enviada.
- **Instagram/Facebook:** mLabs Chat para comentários e conversas existentes. Consultas reais retornaram caixas vazias; o caminho com mensagens reais e envio ainda não foi validado. Normalização recusa IDs não presentes no retorno original e casos sem certeza sobre resposta anterior vão para humano.
- **TikTok:** leitura dos posts da própria conta validada. A consulta de comentários de um post não trouxe comentários; o envio não foi executado. O adaptador confere todas as páginas de respostas antes de responder e não cria comentários de primeiro nível.

Casos sensíveis, preço, estoque, garantia, reclamações e incerteza ficam separados para humano. O app não inicia direct novo. Filtros de rede, tipo comentário/direct, estado, busca e data estão disponíveis. As fontes sociais adicionais e a resposta automática são opções, não foram ativadas em produção durante o teste.

**Limitações:** filtros específicos por formato de post e contadores separados por rede ainda não têm toda a apresentação prevista; normalização das caixas mLabs/TikTok usa Codex porque os formatos variam. Isso adiciona chamadas e deve ser acompanhado com dados reais. Um erro numa fonte pode encerrar aquela atualização antes das seguintes; o log identifica a falha.

## 8. Validação e distribuição

- Suíte de regressão: **108 testes passaram**. Diagnóstico do editor sem erros. Executável compilado e extração validada (131 arquivos). O checksum do EXE está nas notas da release.
- Testes adicionais: licença comprovada da Biblioteca; deduplicação de resposta; envio incerto; contratos Editio; reserva/limite diário; terceira reprovação; PSD em camadas; entrada estável e recuperação; contrato real do calendário remoto.
- Testes reais não públicos: Codex JSON, retomada da mesma sessão, revisão visual em ensaio, YouTube, TikTok, perfil/calendário mLabs e upload técnico.
- Navegador: Central, Despachante, bancos de imagem, avulsos, comentários e configurações de interface sem erros JavaScript nem overflow horizontal na janela de teste.
- Prévia Windows: launcher versionado em `1.0.0-preview.3`, com ícone ICO da marca. Requer Python 3.12, instalação de dependências e ferramentas/contas locais, como antes. Não é instalador offline com GPU/Python embutidos.
- O executável do launcher tem identidade própria; o processo da janela continua usando Python/WebView2. Não foi prometida troca completa de identidade no Gerenciador de Tarefas.

## 9. Como testar sem publicar

1. Abra o aplicativo e confira Configurações → Tecelão → Editio Absoluta.
2. No Despachante, mantenha **Ensaio** ligado e cadastre regras semanais. Conecte o perfil 4Gamers para consultar a ocupação remota.
3. Gere uma peça avulsa com destino à agenda. Acompanhe revisão, nota, alterações e reserva.
4. Em Comentários, atualize primeiro com resposta automática desligada. Confira os itens antes de habilitar outras redes ou envio automático.
5. Para entrada global, use uma cópia de mídia em `_Entrada` e ligue Tecelão automático. Os originais serão preservados.
6. Só desligue Ensaio quando quiser que entregas aprovadas criem agendamentos reais; isso não aconteceu nos testes desta rodada.

As pendências acima são funcionais ou de validação, não foram ocultadas como simples configuração. Não foi enviado recado ao Claude Desktop; este relatório fica disponível para consulta futura.

A preview 3 também corrige a troca da pasta de projetos: o Despachante passa a usar imediatamente a raiz nova, sem manter a pasta anterior em memória.
