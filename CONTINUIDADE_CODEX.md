# Continuidade Codex — ler antes de retomar

## Estado da entrega

Rodada **Alterações 2**, 04/12/2026, preparada como **v1.0.0-preview.4** sobre `75214a1` (preview 3). Consulte Git e a release para o hash final. Objetivo: revisão de navegação/visual, Biblioteca independente, bancos, formulários por gerente, documentação e release. Pedido do usuário: executar sem perguntas; ele está ausente por dois dias.

Leia nesta ordem, sem reconstruir o chat enorme:

1. [RELATORIO_ALTERACOES_2.md](RELATORIO_ALTERACOES_2.md) — esta rodada.
2. [RELATORIO_RODADA_2026-12-04.md](RELATORIO_RODADA_2026-12-04.md) — integração Codex/Editio/gerentes anterior.
3. Últimas entradas de [MUDANCAS_CLAUDE_DESKTOP.md](MUDANCAS_CLAUDE_DESKTOP.md) e [RETORNO_CODEX_PARA_CLAUDE.md](RETORNO_CODEX_PARA_CLAUDE.md), apenas se necessário.
4. [README.md](README.md) e [docs/CONFIGURAR_COM_IA.md](docs/CONFIGURAR_COM_IA.md) para implantação.

## Decisões do usuário que persistem

- Sempre duas barras laterais. Home “4”; gerentes; divisor; Biblioteca; Configurações embaixo à esquerda. SVGs #ebebee.
- Biblioteca separada dos gerentes, sem Personagens nem Tudo. Tipos no sidebar, tamanhos iguais a Projetos e filtros múltiplos.
- Sons e navegação não devem recarregar a página; hover usa o arquivo atual `remove.wav`.
- O Artífice tem produção automática após coleta e modo sob demanda; compositor manual é opcional.
- O Tecelão continua em Editio; não reintroduzir o pipeline legado como padrão.
- Codex editorial/revisor; Claude/Editio em vídeo e conectores. Conta YouTube comentários já foi conectada no ambiente original.
- Não confundir navegador do Desktop com ferramenta disponível no SDK. Pesquisa do catálogo usa WebSearch/WebFetch.
- Commit/push/release autorizados. Preservar alterações de usuário/Claude e não publicar conteúdo de teste em redes sociais.

## Arquitetura relevante

- FastAPI/Jinja: `app/main.py`; frontend Alpine e htmx locais.
- `app/templates/base.html` usa `nav_manager`, não sobrescreve o nome de exibição `gerente`.
- `app/static/navigation.js` mantém body/shell, áudio e notificações. Só troca `#app-view`, Alpine faz lifecycle e htmx processa parciais. Não recolocar navegação com `location.href` em ações internas.
- `app/static/refinements.css` contém overrides da rodada; atenção aos antigos media queries em `app.css`.
- `app/static/demand.js` + `templates/avulsos.html`: HUD específico por gerente e unificado na Central.
- `app/rotas_bancos.py`, `integracoes_worker.py`: adaptadores reais, capacidade por banco, download/catalogação direcionada.
- `app/biblioteca.py`: `indexar(..., somente=arquivo)` preserva outros itens; lock por event loop/raiz. Índice completo continua incremental por assinatura. `_fontes.json` prevalece sobre `_creditos.json`.
- `app/fontes_padrao.py`: 12 RSS; migração única `fontes_padrao_versao` preserva remoções futuras.
- `app/despachante.py`: `Regra.dias` novo, `dia` legado compatível. Envio incerto não deve ser repetido.
- Jobs SQLite locais/serializados; projetos em pastas e `.pm`, gerentes em `_central`.

## Ambiente original e comandos úteis

Workspace: `C:/Users/4Gamers/Documents/Projetos/4GamersProjectManager`.

Python do app: `C:/Users/4Gamers/AppData/Local/4GamersPM/venv/Scripts/python.exe` (3.12). Antes de rodar Python, siga a configuração de ambiente exigida pelas ferramentas da sessão. PowerShell: use `PYTHONIOENCODING=utf-8`; para here-string piped, defina `$OutputEncoding=[Text.UTF8Encoding]::new($false)` para não transformar acentos em `?`.

Ferramentas externas: `C:/Users/4Gamers/Nextcloud/4Gamers/Midias/Projetos/_ferramentas`. **Não estão na release.** Não ler/mostrar chaves ou tokens. Os módulos fazem sua própria renovação de OAuth.

Servidor principal: 8765. Metadados/logs em `%LOCALAPPDATA%/4GamersPM`. Fechar janela não para servidor. Só reiniciar depois de consultar jobs e verificar PID/comando/workspace. Nunca matar genericamente todos os processos Python.

Fixture de UI usada: `.pm/ui_preview.py`, porta 8766, dados isolados em `.pm/ui-preview`. Scripts e downloads `.pm` são scratch, ignorados pelo Git, não artefatos da release. Playwright foi instalado somente no ambiente local para conferir UI com Edge headless; não é dependência do usuário final.

## Validação e release

113 testes passaram; buscas e downloads reais dos quatro bancos em pasta de teste; mesma instância de documento/áudio entre páginas; agenda com vários dias. Ver relatório para limites. Não chamar isso de validação integral da produção em massa.

Build: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build-release.ps1`. Alinhar versões em main, Launcher.cs, build e sidebar. O EXE extrai para uma pasta versionada: incrementar a versão ao lançar outra release.

Repo: https://github.com/fd4gm/4GamersProjectManager. CLI portátil local em `.pm/gh/bin/gh.exe`; Git usa gerenciador normal de credenciais. Não salvar tokens em scripts nem logs. A release é prerelease.

## Próximas verificações reais, se solicitadas

- Um vídeo completo com cópias de mídias, até conferir render e agendamento.
- Fluxos de comentário/direct com dados não vazios e autorização de envio correspondente.
- Identidade visual especializada de posts/carrosséis, referências de design e geração visual avançada.
- Implantação em PC limpo com módulos externos compatíveis; outra marca precisa remover a seleção fixa 4Gamers do adaptador mLabs.
- Não tratar indisponibilidade de conector como dado coletado nem alegar sucesso em postagem não executada.

## Operação ao encerrar esta rodada

O reinício do servidor de produção em 8765 foi recusado pela revisão automática de aprovação (`blocked by policy`), sem motivo mais específico. O comando verificaria workspace/PID e ausência de jobs antes de encerrar o processo. Não foi executado por outra via. Portanto, a instância já aberta pode continuar reportando preview 3; para carregar o backend preview 4 será necessário reiniciar o servidor, sem jobs ativos. Fechar somente a janela não encerra o servidor.