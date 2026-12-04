# Configurar em outro computador — guia para a pessoa e sua IA

Este documento descreve a preview 4. Comece pelo [README](../README.md). Não copie o ambiente virtual, tokens, banco de jobs ou caminhos absolutos do PC original.

## 1. Instalação mínima e diagnóstico

1. Instale Python 3.12 e WebView2 no Windows. Confirme `py -3.12 --version`.
2. Extraia a release ou clone o repositório; execute `Iniciar.bat`.
3. O iniciador cria `%LOCALAPPDATA%/4GamersPM/venv` e instala as versões de `requirements.txt`.
4. Configure quatro pastas locais existentes: Projetos, Ferramentas, Biblioteca e Relatórios. Não aponte Ferramentas para uma pasta vazia e suponha que os motores foram instalados.
5. Abra Configurações/Geral e o diagnóstico de ferramentas. Verifique `http://127.0.0.1:8765/api/health`; o `workspace` deve corresponder à instalação que você abriu.
6. Uma janela sem conta de IA ainda permite navegar e configurar. Falta de conectores não deve ser confundida com falha de instalação do painel.

O servidor é local (`127.0.0.1`), não foi projetado para exposição direta à internet. A interface é FastAPI/Jinja, Alpine e htmx vendorizados; não precisa de Node para uso normal.

## 2. Contas de IA e plugins

### Claude Code

Instale o Claude Code por seu instalador oficial e faça login no **mesmo usuário Windows que inicia o app**. O runtime usa `claude-agent-sdk`; a sessão Desktop não é automaticamente a mesma sessão do CLI/SDK.

Confirme os MCPs no Claude Code, não apenas na interface Desktop:

| Serviço | Nome esperado pelo código | Uso |
|---|---|---|
| mLabs | `mcp__claude_ai_mLabs__...` | Perfis, uploads, agenda, comentários e directs |
| TikTok | `mcp__tiktok-social__...` | Tendências, posts próprios, comentários e respostas |
| Editio | Skills e scripts locais compatíveis | Transcrição, cortes, motion, render e thumbnails |

Os nomes e schemas são contratos, não sugestões. Confira [app/mlabs.py](../app/mlabs.py), [app/tiktok_comentarios.py](../app/tiktok_comentarios.py) e [app/tendencias.py](../app/tendencias.py) antes de conectar servidores diferentes. Não flexibilize o whitelist de ferramentas indiscriminadamente para fazer um conector incompatível passar.

O navegador embutido do Claude Desktop **não é uma ferramenta disponível automaticamente ao SDK**. A pesquisa de licenças do catálogo usa WebSearch/WebFetch do Claude; não depende de abrir o ChatGPT.

### Codex

Instale o Codex CLI, autentique a conta e confirme que `codex --version` funciona. A ponte procura o executável no PATH e em locais conhecidos; `PM_CODEX_EXE` permite apontar outra instalação. Consulte [app/codex_bridge.py](../app/codex_bridge.py).

Instale a skill/plugin **YouTube 4Gamers / `publicacao-4gamers`** para reproduzir a voz editorial do canal. Ela é particular e não vem neste repositório. Para outra marca, forneça sua skill e adapte as instruções, sem fingir que a skill original está instalada. Os prompts de carrossel/story/comunidade/revisão/comentários estão em [app/prompts/codex](../app/prompts/codex).

## 3. Módulos externos: o que precisa existir em Ferramentas

Esses módulos são do ambiente do estúdio e **não são redistribuídos na release**. É necessário obter uma cópia autorizada ou implementar adaptadores compatíveis. Não existe um `pip install` que instale toda a pasta particular.

| Caminho relativo | Contrato usado pelo app |
|---|---|
| `editio/` e skill correspondente | Detectar projeto/etapas e processar pelo contrato de [app/editio.py](../app/editio.py) |
| `imagens_livres/il_core.py` | `buscar_imagens`, `buscar_videos`, `baixar_imagem`, `baixar_video`, `buscar_unsplash`, `baixar_unsplash` |
| `freesound/fs_core.py` | `buscar(consulta, ...)`, `baixar(som_id, pasta, ...)` |
| `3d/sketchfab.py` | `get`, `resumo`, `baixar_um`, `API`, `LIC_COMERCIAL`, `MODELOS`; geração de `info.json` |
| `youtube/yt_comentarios.py` | API autenticada e normalização/listagem/resposta usadas por [app/integracoes_worker.py](../app/integracoes_worker.py) |
| Exportadores de redes | Contratos de [app/exportador.py](../app/exportador.py) e [app/relatorios.py](../app/relatorios.py) |

O Sketchfab usa um adaptador específico para o script existente, não um módulo pip genérico de mesmo nome. Os downloads sobrescrevem o destino do módulo em memória para respeitar a Biblioteca configurada; os scripts externos não são editados pelo app.

### Configuração dos bancos

- **Pixabay:** chave própria do usuário, configurada no módulo `imagens_livres`; imagens/vídeos pela API.
- **Unsplash:** chave própria no mesmo módulo; o download precisa registrar `download_location` e manter crédito/links. Só busca sob demanda; limite local de 50 buscas/hora nesta integração.
- **Freesound:** chave/API e OAuth pelos mecanismos do módulo. O original depende da autorização/cota; a alternativa HQ deve permanecer identificada como prévia. Somente CC0/CC-BY nas buscas comerciais desta integração.
- **Sketchfab:** autenticação do usuário pelo módulo; no ambiente original, variável `SKETCHFAB_API_TOKEN` ou arquivo privado do usuário. Não copie essa credencial para o repositório. A busca mostra modelos disponíveis para download e suas licenças.

Busca deve retornar `itens` com identificador, autor, página da fonte e prévia quando disponível. Download precisa retornar `arquivo` dentro da Biblioteca e criar manifesto de proveniência. Confira o normalizador em [app/rotas_bancos.py](../app/rotas_bancos.py). A interface não aceita uma URL arbitrária de download enviada pelo navegador.

### Vídeo e imagens

Instale FFmpeg/FFprobe e confirme ambos no PATH. Prepare o ambiente de [requirements-midia.txt](../requirements-midia.txt), drivers CUDA/modelos conforme a GPU e os termos de acesso dos modelos de diarização. O instalador de mídia não substitui o motor Editio e suas skills.

Photoshop/templates são necessários para o fluxo de thumbs que chama Photoshop. O Artífice compõe com Pillow/psd-tools; exporta camadas raster e briefing, não documentos com texto nativo editável. Para criar projetos pelo modelo, disponibilize `1_ProjetoBase` conforme [app/projetos.py](../app/projetos.py).

## 4. Redes, autorização e perfil de destino

YouTube comentários usa login separado do relatório; o módulo deve renovar o próprio OAuth quando necessário. Não bloqueie a renovação nem edite tokens manualmente.

No Despachante, mantenha **ensaio** durante a implantação. “Identificar perfil” consulta a conta MCP existente. A seleção atual exige um perfil ativo chamado **4Gamers**; para outro canal adapte a busca e a conferência em [app/gerentes.py](../app/gerentes.py) e [app/mlabs.py](../app/mlabs.py), mantendo a validação de destino.

Escolha redes realmente conectadas, dias e horários. A possibilidade de selecionar uma rede não implica que sua conta nela esteja autorizada. Instagram por hashtag não está implementado no MCP instalado; não simule dados como se fossem coletados. TikTok pode ser desativado nas fontes quando não houver conector.

## 5. Validação progressiva

1. Abra todas as páginas, configure pastas e teste sons/menus.
2. Busque um item em cada banco configurado e baixe em uma Biblioteca de teste; confira fonte, licença, tags e tipo.
3. Colete RSS manualmente antes de habilitar a rotina diária. As 12 fontes iniciais podem ser editadas/removidas; fonte indisponível aparece no log.
4. Use uma **cópia curta de mídia** e execute transcrição → cortes → motion → render. Confira sincronismo/falantes/legibilidade, além do status do job.
5. Gere uma peça do Artífice para pasta personalizada. Confira PNG/PSD e o briefing.
6. Teste revisão/reserva em ensaio. Só depois configure envio real e compare o recibo com a plataforma.
7. Comentários: primeiro ler e revisar sugestões. Nunca trate um retorno incerto como autorização para repetir uma resposta.

## 6. Operação, suporte e atualização

- Não rode dois computadores no mesmo projeto simultaneamente; a fila SQLite é local.
- Não encerre o servidor com jobs ativos. Janela e servidor têm ciclos separados.
- Atualizar fonte Python requer reinício do servidor; confira a versão em `/api/health`.
- Não instale uma segunda release na mesma porta enquanto a anterior está trabalhando.
- Reproduza falhas com cópias; capture o log completo e a versão do app, omitindo credenciais.
- Consulte [CONTINUIDADE_CODEX.md](../CONTINUIDADE_CODEX.md) e os relatórios antes de substituir motores ou reabrir decisões já documentadas.

## Prompt inicial para sua IA

> Leia README.md e docs/CONFIGURAR_COM_IA.md. Faça inventário das dependências deste PC sem ler ou divulgar segredos. Configure apenas os recursos disponíveis, usando caminhos deste usuário. Valide o painel e cada adaptador com dados de teste; informe explicitamente módulos externos ausentes, sem simular sucesso. Preserve o modo ensaio e os mecanismos de deduplicação/retomada. Documente comandos, versões, contratos e pendências. Para outro canal, adapte a seleção de perfil 4Gamers antes de qualquer publicação.
