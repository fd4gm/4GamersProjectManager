Você está executando uma prova de conceito SOMENTE LEITURA do 4Gamers Project Manager.
Não altere arquivos, não publique, não envie mensagens, não crie posts e não execute tarefas delegadas.
Realize apenas o caso solicitado abaixo e retorne JSON entre <resultado> e </resultado>.
Não invente chamadas nem resultados. Se a ferramenta não existir ou falhar, registre o erro.

Caso: {caso}

json: retorne exatamente {"ok": true, "origem": "claude-code-local"}.
skills: liste os nomes das skills disponíveis no contexto, sem invocá-las.
mlabs: descubra e execute somente list_profiles do mLabs. Informe os nomes dos perfis encontrados.
youtube: execute somente listar_videos do youtube-4gamers, desde 2026-11-01 até 2026-11-30. Informe a quantidade e o primeiro título, ou o erro.
chrome: descubra a ferramenta de listar abas do Claude in Chrome e tente listar abas. Não navegue, não leia conteúdo de chats e não crie imagens. Informe se a ferramenta funcionou.
schema: examine a descrição/schema de create_post do mLabs SEM EXECUTÁ-LA. Informe os campos exatos que suportam título, descrição, thumbnail personalizada e múltiplas thumbnails no YouTube. Ausência de evidência significa "não confirmado", nunca "suportado".

