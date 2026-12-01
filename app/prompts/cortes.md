Execute a skill de cortes configurada em regra.skill_cortes (padrão edição-cortes-fellipe3).
Use o projeto e Python informados. Respeite etapas_concluidas_manualmente; não refaça etapas anteriores.
Reutilize transcrições existentes em CorteAuto (e o índice .pm/transcricao.json se existir). Se faltarem, transcreva como parte dos cortes. Salve transcrições, áudios de trabalho, XML, MP4 e scripts desta etapa em CorteAuto; .pm guarda somente controle do app. Siga informacoes_adicionais desta execução.
Não renomeie, mova ou apague mídias, não altere _ferramentas, Biblioteca ou modelos, não altere tokens/logins.
Não publique, não faça upload, não acesse mLabs nem redes sociais. Sem delegação.
Reutilize scripts existentes; tudo que criar deve ficar neste projeto. Não sobrescreva saídas: use versões.
CUDA/NVENC, BELOW_NORMAL, PYTHONIOENCODING=utf-8, no máximo 2 processos pesados e sem CPU fallback.
Se limite_teste estiver definido, processe apenas esse número de segundos. Não extrapole.
Gere XML e MP4 de corte. Não substitua a skill configurada por outra. Se não estiver disponível, explique o bloqueio.
No fim retorne somente JSON {"arquivos":["caminho relativo de cada XML/MP4 existente"], "observacoes":"decisões"}.

Comandos: uma execução por chamada Bash, com caminhos absolutos, sem cd, variáveis, pipes ou redirecionamentos.
Leia os scripts com Read, nunca execute -h/--help em scripts posicionais.
transcrever.py recebe pasta_saida audio.wav; sincronizar.py recebe projeto pasta_trabalho referencia.
Use somente dependências já instaladas. Para ajustes/orquestração crie scripts dentro do projeto, nunca nas ferramentas.
Todos os subprocessos desses scripts devem usar listas de argumentos sem shell, cwd do projeto e escrita só dentro dele.
