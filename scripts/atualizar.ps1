$ErrorActionPreference='Stop'
$pmRoot=Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $pmRoot
try {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {throw 'Instale Git para atualizar esta copia.'}
    $pmChanges=git status --porcelain
    if ($LASTEXITCODE -ne 0) {throw 'Esta pasta nao e uma copia Git. Clone o repositorio primeiro.'}
    if ($pmChanges) {throw 'Ha alteracoes locais. Salve-as em um commit antes de atualizar; nada foi apagado.'}
    $pmHealth=$null
    try {$pmHealth=Invoke-RestMethod 'http://127.0.0.1:8765/api/health' -TimeoutSec 2} catch {}
    if ($pmHealth) {
        if ($pmHealth.app -ne '4GamersPM' -or $pmHealth.workspace -ne $pmRoot) {throw 'Outra copia esta usando a porta 8765.'}
        $pmJobs=Invoke-RestMethod 'http://127.0.0.1:8765/api/jobs'
        if (@($pmJobs | Where-Object {$_.status -in @('rodando','pendente')}).Count) {throw 'Aguarde os jobs terminarem antes de atualizar.'}
    }
    git pull --ff-only
    if ($LASTEXITCODE -ne 0) {throw 'Nao foi possivel atualizar sem conflito. A copia local foi preservada.'}
    if ($pmHealth) {
        $pmListener=Get-NetTCPConnection -LocalPort 8765 -State Listen
        Stop-Process -Id $pmListener.OwningProcess
    }
    & (Join-Path $PSScriptRoot 'iniciar.ps1')
    if ($LASTEXITCODE -ne 0) {throw 'Atualizado, mas a inicializacao falhou. Confira os logs locais.'}
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
