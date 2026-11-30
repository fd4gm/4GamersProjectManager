# 4Gamers Project Manager

Aplicativo local para organizar edição e publicação. Construção por fases conforme a [especificação](ESPECIFICACAO.md).

## Estado atual

Fase 0: provas de conceito implementadas e executadas neste PC. A interface, o servidor FastAPI e os lançadores pertencem à Fase 1 e ainda não estão implementados.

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
