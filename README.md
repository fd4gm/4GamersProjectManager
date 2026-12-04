# 4Gamers Project Manager

Um estúdio de produção de conteúdo que roda no seu PC: pesquisa, edição de vídeo, design de peças e distribuição coordenados por quatro gerentes, com projetos em pastas, jobs e conversas com as IAs.

**Versão de teste: 1.0.0-preview.4 · Windows.** O app orquestra ferramentas locais; não inclui contas de IA, modelos de mídia ou os módulos particulares do estúdio.

![Central de produção](docs/imagens/central.png)

## Os gerentes e suas etapas

| Gerente | Entrada | Processo | Entrega |
|---|---|---|---|
| **Vigilante** | RSS, APIs, tendências e pautas manuais | Coleta, classificação editorial, deduplicação, tags e expiração por relevância | Pautas para o Artífice; caixa de comentários separada |
| **Tecelão** | Takes, câmeras e áudios | Estabilização, organização, transcrição/diarização, sincronismo, cortes, motion, render e textos | Vídeos e materiais para revisão |
| **Artífice** | Pautas ou briefing sob demanda | Codex estrutura textos; Python compõe slides | PNGs e PSDs com camadas raster, legendas e briefing versionado |
| **Despachante** | Peças produzidas | Revisão, retorno de ajustes, reserva de horários e envio via mLabs quando habilitado | Agenda, estados e recibos |

### Caminho do vídeo

1. Receber mídias no projeto ou em `_Entrada`; esperar 2 minutos sem mudanças na entrada automática.
2. Organizar takes e nomes, registrar o estado e identificar formato.
3. Transcrever e diarizar; processar cortes com o motor Editio.
4. Executar **Motion** para composição, referências e efeitos.
5. Executar **Render** para exportar essa composição. Render não substitui Motion.
6. Preparar textos, thumbnails e recortes de acordo com o formato.
7. Entregar ao Despachante para revisão e distribuição.

A automação depende das ferramentas, mídias e regras configuradas. Falhas e baixa confiança podem pedir intervenção. Vídeo avulso usa um projeto existente: geração de vídeo do zero por texto não está incluída.

### Produção sob demanda

Cada gerente tem um formulário próprio; a Central reúne os quatro. O Vigilante coleta ou registra uma pauta; o Tecelão recebe projeto/etapa/orientações; o Artífice cria variações; o Despachante revisa uma entrega. Rascunhos de briefing e orientações ficam salvos localmente.

![Produção sob demanda](docs/imagens/producao.png)

## Navegação e Biblioteca

As **duas barras laterais** permanecem: a estreita escolhe o espaço, a larga contém suas páginas. O “4” abre a Central; Configurações fica embaixo à esquerda. Biblioteca é independente dos gerentes.

A navegação interna preserva o documento, áudio e serviço de notificações. Há destaque do gerente ativo, tooltips imediatos, cliques e menus animados. Biblioteca oferece três tamanhos de cards, lista detalhada e filtros com múltiplas seleções. Imagens/vídeos usam tema e uso, não gênero musical.

| Banco | Formatos integrados | Dependência externa |
|---|---|---|
| Pixabay | Imagens e vídeos | Módulo `imagens_livres` e chave |
| Unsplash | Fotos sob demanda | Mesmo módulo e chave própria |
| Freesound | SFX e música filtrada por `music` | Módulo `freesound`, API/OAuth |
| Sketchfab | Modelos 3D baixáveis | Módulo `3d/sketchfab.py`, autenticação do usuário |

“Adicionar +” busca, apresenta prévias e salva com créditos, licença e tags. Cada download cataloga só o arquivo novo. O botão Atualizar índice continua disponível para reorganizações maiores e pesquisa pendente de áudio.

A [API do Pixabay](https://pixabay.com/api/docs/) usada aqui expõe imagens/vídeos, não música/SFX. A [API do Sketchfab](https://sketchfab.com/developers/download-api) exige autenticação para download. Freesound pode retornar prévia HQ em vez do original; o aviso é exibido. Licenças e créditos devem acompanhar o uso dos recursos.

![Adicionar recursos](docs/imagens/biblioteca.png)

## Instalar no seu PC

### Release com EXE

1. Baixe o EXE em [Releases](https://github.com/fd4gm/4GamersProjectManager/releases).
2. Instale **Python 3.12** com launcher `py` e **Microsoft Edge WebView2 Runtime**.
3. Abra o EXE. A versão extrai em `%LOCALAPPDATA%\4GamersPM\releases\1.0.0-preview.4` e prepara as dependências.
4. A primeira execução precisa de internet. Depois, a interface usa arquivos locais.
5. Configure suas pastas pelo ícone inferior esquerdo.

O EXE é um iniciador com os arquivos do app, **não um pacote de Python/CUDA/contas/IA/Photoshop**. Não é assinado digitalmente. A janela interna pode aparecer como Python/WebView2 no Gerenciador de Tarefas.

### Código-fonte

```powershell
git clone https://github.com/fd4gm/4GamersProjectManager.git
cd 4GamersProjectManager
.\Iniciar.bat
```

Ou dê dois cliques em [Iniciar.bat](Iniciar.bat). [instalar.bat](instalar.bat) prepara antecipadamente. [Atualizar.bat](Atualizar.bat) atualiza uma cópia Git por fast-forward e recusa jobs ativos.

### O que configurar

- Pastas próprias de **Projetos**, **Biblioteca**, **Ferramentas** e **Relatórios**.
- Runtime de [requirements.txt](requirements.txt), instalado pelo iniciador.
- **Vídeo:** FFmpeg/FFprobe no PATH, ambiente Whisper/diarização, modelos e Editio compatível. [instalar-midia.bat](instalar-midia.bat) auxilia o ambiente de mídia; CUDA depende de GPU/driver compatíveis.
- **Editorial:** Codex CLI autenticado e skill `publicacao-4gamers` para YouTube. Os outros prompts ficam em [app/prompts/codex](app/prompts/codex).
- **Edição/conectores:** Claude Code autenticado, SDK, skills do Editio e MCPs disponíveis no usuário que inicia o aplicativo.
- **Thumbnails Photoshop:** Photoshop, templates e [instalar-thumbs.bat](instalar-thumbs.bat). A composição raster do Artífice não exige Photoshop para exportar.
- **Redes:** módulos externos e autorizações de cada serviço. Comentários YouTube usam login separado do relatório YouTube.

**Para entregar à sua IA de configuração:** [Guia completo de novo computador](docs/CONFIGURAR_COM_IA.md). Os módulos particulares externos não estão na release: o guia lista os contratos e as limitações sem eles.

## Agenda, contas e operação

O Despachante começa em **ensaio**, sem publicar. “Identificar perfil no mLabs conectado” reutiliza a conexão do Claude Code desse usuário e seleciona o perfil; não refaz login.

**Atenção para outros canais:** o adaptador atual seleciona o perfil ativo chamado **4Gamers**. Adapte a seleção e as validações em [app/gerentes.py](app/gerentes.py) e [app/mlabs.py](app/mlabs.py) antes de ativar envio em outra conta.

Regras aceitam várias redes e dias, com limite diário. Envios incertos não são repetidos automaticamente. Comunidade YouTube permanece manual no Studio; anúncios/CTA/viral são excluídos da reserva automática atual.

![Despachante](docs/imagens/despachante.png)

## Dados, atualização e diagnóstico

- Configuração: `%APPDATA%\4GamersPM\config.json`.
- Ambiente Python, jobs e logs: `%LOCALAPPDATA%\4GamersPM`.
- Estado do projeto: pastas do projeto e `.pm`; gerentes: `_central` dentro de Projetos.
- Biblioteca: mídias, créditos e `_indice.json` na pasta escolhida.
- **Use um computador por projeto por vez.** Nextcloud não transforma filas locais em uma fila distribuída.
- Fechar a janela não encerra o servidor, para preservar jobs. Atualizações do código Python precisam de reinício sem jobs ativos. O iniciador avisa se outra instalação ocupa a porta.
- A fila permite copiar o log completo. Use os logins oficiais das ferramentas; não apague tokens para tentar corrigir falhas.

## Verificação e limites

113 testes automatizados passaram nesta rodada. Buscas reais: Pixabay imagem/vídeo, Unsplash, Freesound e Sketchfab. Downloads dos quatro bancos foram catalogados em uma pasta de teste. Navegação preservou documento/AudioContext e regras de agenda salvaram múltiplos dias.

Não houve postagem ou resposta pública nos testes. Um vídeo completo até publicação não foi revalidado nesta versão. Os PSDs do Artífice têm camadas raster, não texto nativo editável. Referências especializadas e geração visual avançada continuam com limites descritos nos relatórios.

## Desenvolvimento e continuidade

- [Continuidade Codex](CONTINUIDADE_CODEX.md)
- [Retorno consolidado Claude](RETORNO_CODEX_PARA_CLAUDE.md)
- [Relatório Alterações 2](RELATORIO_ALTERACOES_2.md)
- [Relatório da integração anterior](RELATORIO_RODADA_2026-12-04.md)
- [Histórico do README antigo](docs/HISTORICO_README.md) — não representa o estado atual.

Instale [requirements-dev.txt](requirements-dev.txt) no ambiente de desenvolvimento e execute `python -m pytest -q`. Para gerar o iniciador: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build-release.ps1`.