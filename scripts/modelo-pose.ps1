$ErrorActionPreference='Stop'
$pmModel=Join-Path (Split-Path $PSScriptRoot -Parent) 'spikes/modelos/pose_landmarker_full.task'
if (-not (Test-Path -LiteralPath $pmModel)) {
    New-Item -ItemType Directory -Force (Split-Path $pmModel -Parent) | Out-Null
    Invoke-WebRequest 'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task' -OutFile ($pmModel+'.tmp')
    Move-Item -LiteralPath ($pmModel+'.tmp') -Destination $pmModel
}
