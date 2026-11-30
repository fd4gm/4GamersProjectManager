# Rodada automática — Etapa A + Fases 2 a 9

Instruções para o Claude Code fazer tudo em sequência, sem o Rodrigo por perto. Antes de começar, leia `ESPECIFICACAO.md`, `CLAUDE.md` e `README.md` inteiros. O Rodrigo não vai estar disponível para perguntas: as decisões de produto estão na seção 14 da especificação; o que faltar, decida pelo padrão mais seguro e anote.

## Ordem
1. **Etapa A — janela própria.** Trocar a janela do Edge (`--app`) por uma janela **pywebview** (WebView2), sem os menus do Edge (sem o mini menu de seleção de texto), com o título "4Gamers Project Manager" e o ícone `assets/logo-4gamers.png`. O servidor continua num processo separado: fechar a janela não para o servidor nem os jobs, e abrir de novo reaproveita o servidor que já está rodando. Edge `--app` só como reserva, se faltar o WebView2. `user-select:none` em botões, cards, menu e títulos; deixar selecionável só o que é útil copiar (logs, caminhos, nomes de projeto, erros). Atualizar `instalar.bat`, requirements, README e testes.
2. **Fases 2, 3, 4, 5, 6, 7, 8 e 9**, nessa ordem (seção 12 da especificação).

## Em cada fase
1. Implementar seguindo a especificação e o `CLAUDE.md` (sons com `data-sound` e o listener global, nunca dois sons juntos; `hx-boost` no menu; formatos sempre de `app/formatos.py`; GPU/NVENC com BELOW_NORMAL; `PYTHONIOENCODING=utf-8`; nomes sem acento).
2. Escrever testes e rodar a suíte inteira com `%LOCALAPPDATA%\4GamersPM\venv\Scripts\python.exe -m pytest tests -q`. Ela tem que passar.
3. Conferir no app: reiniciar o servidor só quando não houver job rodando (parar o processo que escuta na 8765 e subir como `scripts/iniciar.ps1` faz) e testar por requisições ou pela tela.
4. Atualizar o README (estado atual) e as "Anotações da Fase N" na especificação: o que foi feito, o que foi validado de verdade e o que ficou pendente.
5. **Um commit local por fase** (`feat: Fase N — ...`). **Sem push.**
6. Se travar (dependência que não instala, API que falha, aceite impossível sem o Rodrigo): não ficar em loop. Registrar em "Bloqueios para o Rodrigo" no README (erro exato + o que ele precisa fazer), fazer o que der, commitar e seguir para a próxima fase. Se a próxima depender do bloqueio, implementar com dados de teste.

## Limites (obrigatórios)
- **Nunca** postar, agendar, editar ou apagar nada no mLabs, nem responder ou apagar comentários em rede nenhuma. Fase 8: fluxo completo até a tela "Aprovar", com o envio testado contra um mLabs simulado (mock). Ler (`list_profiles`, `list_scheduled_posts`) pode.
- **Nunca** renomear, mover ou apagar mídias de projetos reais. Testes com mídia só em cópias dentro de `...\Midias\Projetos\26-11-26_Teste` ou em pastas temporárias. `1_ProjetoBase` (incluindo `Thumbs/Projeto.psd`) nunca é salvo; trabalhar sempre numa cópia.
- **Nunca** mexer em tokens ou logins (`_ferramentas/*/token*`, `oauth*`, `client_secret*`). Erro de token se simula com arquivo falso em pasta temporária.
- Não alterar os scripts de `...\Projetos\_ferramentas`: o app chama, não reescreve.
- Jobs pesados: no máximo 2 ao mesmo tempo, na GPU. Nas validações das Fases 5–7, usar trechos curtos (1–2 min de mídia) para não gastar horas nem cota.
- Fase 2: gerar o relatório real de novembro/2026 é permitido (só leitura); as planilhas vão para `_relatorios`.
- Não usar o ChatGPT nem o navegador para gerar imagens nesta rodada: deixar o fluxo semiautomático da seção 8.4 implementado e testado com um PNG de exemplo.

## No fim
No topo do README, uma seção "Rodada automática — resumo": o que ficou pronto em cada fase, o que foi validado de verdade, os bloqueios e o que o Rodrigo precisa testar ou decidir. Deixar o servidor rodando com a versão final e o working tree limpo (tudo commitado, sem push).
