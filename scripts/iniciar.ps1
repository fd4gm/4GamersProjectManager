param([switch]$Instalar)
$ErrorActionPreference = 'Stop'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
$pmRoot = Split-Path $PSScriptRoot -Parent
$pmData = Join-Path $env:LOCALAPPDATA '4GamersPM'
$pmVenv = Join-Path $pmData 'venv'
$pmPython = Join-Path $pmVenv 'Scripts\python.exe'
$pmPythonw = Join-Path $pmVenv 'Scripts\pythonw.exe'
$pmRequirements = Join-Path $pmRoot 'requirements.txt'
$pmUrl = 'http://127.0.0.1:8765'
$pmMutex = New-Object System.Threading.Mutex($false, 'Local\4GamersPM-Launcher')
$pmOwned = $false

function Get-PmHealth {
    try { return Invoke-RestMethod "$pmUrl/api/health" -TimeoutSec 2 -UseBasicParsing } catch { return $null }
}
function Find-PmPython {
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'),
        'C:\Python312\python.exe'
    )
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate) { return @{Path=$candidate; Prefix=@()} }
    }
    $py = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($py) { return @{Path=$py.Source; Prefix=@('-3.12')} }
    $python = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($python -and $python.Source -notlike '*WindowsApps*') { return @{Path=$python.Source; Prefix=@()} }
    throw 'Python 3.12 nao encontrado. Instale Python 3.12 e abra Iniciar.bat novamente.'
}
function Install-Pm {
    New-Item -ItemType Directory -Force -Path $pmData | Out-Null
    if (-not (Test-Path -LiteralPath $pmPython)) {
        $python = Find-PmPython
        & $python.Path @($python.Prefix) -m venv $pmVenv *> (Join-Path $pmData 'instalacao.log')
        if ($LASTEXITCODE -ne 0) { throw "Nao foi possivel criar o ambiente Python. Veja $pmData\instalacao.log" }
    }
    & $pmPython -m pip install --disable-pip-version-check -r $pmRequirements *> (Join-Path $pmData 'instalacao.log')
    if ($LASTEXITCODE -ne 0) { throw "Falha ao instalar dependencias. Confira sua conexao e $pmData\instalacao.log" }
    & $pmPython -c 'import fastapi, uvicorn, jinja2; import sys; assert sys.version_info >= (3,12)' *> (Join-Path $pmData 'verificacao.log')
    if ($LASTEXITCODE -ne 0) { throw "Ambiente Python invalido. Veja $pmData\verificacao.log" }
    (Get-FileHash -LiteralPath $pmRequirements -Algorithm SHA256).Hash | Set-Content (Join-Path $pmData 'requirements.sha256')
}

try {
    try { $pmOwned = $pmMutex.WaitOne(120000) } catch [System.Threading.AbandonedMutexException] { $pmOwned = $true }
    if (-not $pmOwned) { throw 'Outra inicializacao ainda esta em andamento. Aguarde e tente novamente.' }
    Set-Location -LiteralPath $pmRoot
    if ($Instalar) { Install-Pm; exit 0 }
    $edgeCandidates = @(
        (Join-Path ${env:ProgramFiles(x86)} 'Microsoft\Edge\Application\msedge.exe'),
        (Join-Path $env:ProgramFiles 'Microsoft\Edge\Application\msedge.exe'),
        (Join-Path $env:LOCALAPPDATA 'Microsoft\Edge\Application\msedge.exe')
    )
    $pmEdge = $edgeCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $pmEdge) { throw 'Microsoft Edge nao encontrado. Instale o Edge para abrir a janela do aplicativo.' }
    $health = Get-PmHealth
    if ($health) {
        if ($health.app -ne '4GamersPM' -or $health.workspace -ne $pmRoot) {
            throw 'A porta 8765 esta sendo usada por outro aplicativo ou outra copia do projeto.'
        }
    } else {
        $tcp = New-Object Net.Sockets.TcpClient
        try { $tcp.Connect('127.0.0.1',8765); $occupied = $true } catch { $occupied = $false } finally { $tcp.Dispose() }
        if ($occupied) { throw 'A porta 8765 esta ocupada. Feche o processo que usa essa porta e tente novamente.' }
        $expected = (Get-FileHash -LiteralPath $pmRequirements -Algorithm SHA256).Hash
        $stampPath = Join-Path $pmData 'requirements.sha256'
        $stamp = if (Test-Path -LiteralPath $stampPath) { (Get-Content -LiteralPath $stampPath -Raw).Trim() } else { '' }
        if (-not (Test-Path -LiteralPath $pmPython) -or $stamp -ne $expected) { Install-Pm }
        $server = Start-Process -FilePath $pmPythonw -ArgumentList @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8765','--no-proxy-headers') -WorkingDirectory $pmRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $pmData 'servidor.log') -RedirectStandardError (Join-Path $pmData 'servidor-erros.log') -PassThru
        try { $server.PriorityClass = 'BelowNormal' } catch { }
        @{pid=$server.Id; workspace=$pmRoot} | ConvertTo-Json | Set-Content (Join-Path $pmData 'servidor.json')
        $ready = $false
        for ($i=0; $i -lt 50; $i++) {
            Start-Sleep -Milliseconds 300
            $health = Get-PmHealth
            if ($health -and $health.app -eq '4GamersPM' -and $health.workspace -eq $pmRoot) { $ready = $true; break }
            if ($server.HasExited) { break }
        }
        if (-not $ready) { throw "O servidor nao iniciou. Veja $pmData\servidor-erros.log" }
    }
    Start-Process -FilePath $pmEdge -ArgumentList @("--app=$pmUrl",'--window-size=1440,960')
} catch {
    $message = $_.Exception.Message
    if ($Instalar) { Write-Host $message -ForegroundColor Red }
    else { Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.MessageBox]::Show($message,'4Gamers Project Manager','OK','Error') | Out-Null }
    exit 1
} finally {
    if ($pmOwned) { $pmMutex.ReleaseMutex() }
    $pmMutex.Dispose()
}
