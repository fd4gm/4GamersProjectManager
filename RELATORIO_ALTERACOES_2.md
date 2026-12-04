# Relatório — Alterações 2 · 04/12/2026

Versão preparada: **1.0.0-preview.4**. Base desta rodada: preview 3, commit `75214a1`. A solicitação foi implementar a revisão completa da experiência, documentar implantação/continuidade e publicar uma release. As mídias originais e os scripts externos não foram alterados.

## 1. Navegação, resposta e sons

- Removido o atraso artificial de 140 ms antes de navegar.
- A navegação interna agora busca o HTML e substitui apenas `#app-view`. Documento, AudioContext e serviço de notificações continuam vivos; não há reload a cada gerente.
- Voltar/avançar do navegador, âncoras, foco do título, cancelamento de navegação anterior e mensagens de erro foram tratados. Downloads/APIs/links externos não são interceptados como páginas.
- O Alpine destrói os componentes antigos e inicializa os novos; htmx continua responsável pelos parciais de projetos. O áudio não depende de reinicialização da página.
- Hover usa o `assets/sfx/remove.wav` atual. Não interrompe sons de clique/resultado já tocando e limita eventos muito próximos. Sons continuam sujeitos ao volume/mute e à liberação inicial de áudio do navegador.
- Assets podem ser reutilizados do cache; dados/API/HTML continuam frescos. CSS/JS usam revalidação.
- A base de navegação fica em [navigation.js](app/static/navigation.js); ajustes visuais em [refinements.css](app/static/refinements.css).

## 2. Duas barras e identidade visual

- Gerente ativo com fundo roxo e indicação lateral; tooltip imediato à direita, fundo arredondado, transição de opacidade/escala.
- Ícones menores; Home separado por divisor curto. Outro divisor separa Biblioteca após Despachante.
- SVGs renderizados por máscara em **#ebebee**. `biblioteca.svg` foi copiado da pasta indicada, sem modificar o original.
- Configurações permanece embaixo na barra estreita. A barra larga é contextual; os links da Central não encaminham para páginas de outro gerente.
- Corrigida uma colisão de variável no template base que fazia o nome de gerente aparecer como slug minúsculo.
- Removido o comportamento responsivo antigo que transformava a segunda barra em navegação horizontal em telas menores. As duas barras permanecem.
- Botões sem classe agora recebem estilo consistente, checkboxes têm tamanho próprio, campos/ações foram alinhados, fontes RSS usam uma grade e o calendário do Despachante deixou de ser cinza nativo.
- Selects têm superfície animada, teclado, foco e seleção refletida no controle original. Filtros múltiplos usam menus com abertura/fechamento; movimento reduzido respeita a preferência do sistema.

## 3. Gerentes e produção sob demanda

- **Central:** entrada unificada com escolha dos quatro gerentes, sem transformar o sidebar da Central em atalhos para outros pilares.
- **Vigilante:** coleta das fontes ou registro de uma pauta específica (título, fonte, contexto, importância), opcionalmente enviada ao Artífice.
- **Tecelão:** projeto, etapa e informações adicionais; usa as rotas existentes e a sessão do projeto. Render não recebe orientações arbitrárias: utiliza a composição do Motion. Os rascunhos continuam salvos.
- **Artífice:** briefing, tipo, quantidade e destino. A página explica o caminho automático Vigilante → Artífice → Despachante; o compositor manual fica em uma seção opcional recolhida.
- **Despachante:** seleção de entrega existente para revisão e preparação de distribuição. Mantém as regras e o modo ensaio; o formulário não cria posts vazios.
- O início do Tecelão agora apresenta nome e descrição no mesmo padrão dos outros gerentes.

Esses formulários são interfaces para capacidades reais já existentes; não foi implementada geração de vídeo do zero por texto ou um novo motor de pesquisa livre por assunto.

## 4. Fontes iniciais e TikTok

Adicionadas as 12 URLs fornecidas: TechPowerUp, VideoCardz, Tom’s Hardware, NVIDIA, AMD, Intel, Google Trends Brasil, Hugo Gloss, UOL Economia, UOL Esporte, Folha e G1 Pop & Arte.

A migração adiciona fontes ausentes uma vez e grava `fontes_padrao_versao`. Depois disso, remover/editar fontes permanece respeitado. Configuração existente é preservada; novas configurações habilitam descoberta TikTok por padrão. Uma escolha anterior explícita de desativação não é sobrescrita. A coleta diária e a produção após coleta não foram ligadas à força. Instagram por hashtag continua sem conector disponível.

## 5. Despachante

- “Identificar perfil no mLabs conectado” explica que usa a conexão MCP existente, sem exigir novo login.
- Regras aceitam várias redes e vários dias em menus de seleção múltipla.
- `Regra.dias` é persistido; regras antigas com `dia` são migradas na leitura. O campo antigo permanece compatível, e a reserva considera todos os dias selecionados.
- Validação impede salvar uma regra sem dias/redes pela interface. O calendário mantém a seleção e usa cores da identidade.
- Não houve alteração para publicar testes. Ensaio, limites, recibos e proteção contra repetir envio incerto continuam ativos.

## 6. Biblioteca independente e bancos

- A barra larga da Biblioteca contém Música, SFX, Imagens, Vídeos, Modelos 3D e Adicionar +. Links redundantes do Tecelão/Artífice foram removidos.
- Não existe mais categoria Personagens: índices legados são normalizados para imagem ou 3D segundo a extensão, sem mover arquivos.
- Busca começa centralizada e passa para o topo quando executada. Guarda os últimos oito termos localmente.
- Formatos são limitados por banco: Pixabay imagem/vídeo; Unsplash foto; Freesound SFX/música; Sketchfab 3D.
- Integrações reutilizam os módulos existentes do usuário em processo separado. Não leem nem imprimem credenciais para a interface.
- Downloads preservam autor/licença/crédito e geram/consomem os manifestos. Freesound já existente em `_creditos.json` passa a ser reconhecido na indexação.
- Atualização direcionada indexa só o arquivo novo e preserva os demais itens. Um lock por Biblioteca/event loop evita duas indexações simultâneas do app perderem atualizações.
- Não dispara pesquisa web de licença de um arquivo que já veio com fonte e condições registradas pelo banco. Não se presume que o nome de uma música comprova uso livre.

## 7. Verificação realizada

- **113 testes automatizados passando**, incluindo migração de dias, reservas multidia, fontes iniciais/removidas, tipos legados e catalogação direcionada sem perda do acervo.
- Verificação de sintaxe dos scripts JavaScript e diagnósticos do editor.
- Navegador: mesmo documento e AudioContext após trocar de gerente; select personalizado; Biblioteca com formatos dependentes do banco; regra salva para segunda/quarta/sexta; formulários específicos sem erros JavaScript nas telas verificadas.
- Buscas reais: Pixabay imagens e vídeos, Unsplash, Freesound e Sketchfab.
- Downloads reais em `.pm/banks-smoke/Biblioteca` (pasta de teste, ignorada pelo Git): uma imagem Pixabay, uma Unsplash, um SFX Freesound e um modelo Sketchfab. Os quatro foram catalogados com fonte/licença/tipo. Nenhuma mídia foi baixada para a Biblioteca de produção nesses testes.
- Capturas de tela do ambiente de teste incluídas no README, sem informações privadas de projetos.

## 8. Documentação e distribuição

- README reescrito para explicar primeiro o produto e o fluxo, depois instalação, dependências, contas, dados e limites. O texto antigo está arquivado em `docs/HISTORICO_README.md`.
- [Guia de configuração com IA](docs/CONFIGURAR_COM_IA.md): módulos externos, contratos, MCPs, plugins, ambiente Python, mídia e checklist de validação em outro computador.
- [Continuidade Codex](CONTINUIDADE_CODEX.md): ponto de retomada compacto, decisões e arquivos importantes.
- [Retorno Claude](RETORNO_CODEX_PARA_CLAUDE.md): atualização consolidada preservando o histórico anterior.
- Release com EXE iniciador e código-fonte. A release não redistribui ferramentas particulares, modelos pesados ou credenciais; esses requisitos são explícitos no README.

## 9. Limites que não devem ser confundidos com conclusão

Não foi executado o fluxo completo de um vídeo real até publicação pública. A qualidade editorial, diarização perfeita e distribuição autônoma sem falhas não podem ser garantidas por essa revisão visual. As pendências de layouts especializados, geração visual avançada e testes de redes com dados não vazios permanecem no [relatório anterior](RELATORIO_RODADA_2026-12-04.md).

O adaptador mLabs ainda seleciona a marca 4Gamers; outra conta precisa ajustar o contrato. Serviços externos podem alterar disponibilidade/cotas. Falta de módulo ou login gera erro, não uma simulação de sucesso. O binário é um launcher, não uma instalação autossuficiente de todos os motores.

## Operação ao encerrar esta rodada

O reinício do servidor de produção em 8765 foi recusado pela revisão automática de aprovação (`blocked by policy`), sem motivo mais específico. O comando verificaria workspace/PID e ausência de jobs antes de encerrar o processo. Não foi executado por outra via. Portanto, a instância já aberta pode continuar reportando preview 3; para carregar o backend preview 4 será necessário reiniciar o servidor, sem jobs ativos. Fechar somente a janela não encerra o servidor.