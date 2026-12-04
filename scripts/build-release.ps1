$ErrorActionPreference='Stop'
$pmRoot=Split-Path $PSScriptRoot -Parent
$pmBuild=Join-Path $pmRoot '.pm/release'
New-Item -ItemType Directory -Force $pmBuild | Out-Null
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zipPath=Join-Path $pmBuild 'app.zip'
if(Test-Path $zipPath){Remove-Item -LiteralPath $zipPath}
$zip=[IO.Compression.ZipFile]::Open($zipPath,[IO.Compression.ZipArchiveMode]::Create)
try {
 $files=@(git -C $pmRoot ls-files --cached --others --exclude-standard)
 foreach($file in $files){
  if($file -match '^(app/|assets/|docs/|[^/]+\.md$|regras/|scripts/|[^/]+\.bat$|requirements.*\.txt$|Iniciar.bat$|README.md$)'){
   [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip,(Join-Path $pmRoot $file),$file,[IO.Compression.CompressionLevel]::Optimal)|Out-Null
  }
 }
}finally{$zip.Dispose()}
$exe=Join-Path $pmBuild '4GamersPM-1.0.0-preview.4.exe'
& "$env:WINDIR/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /target:winexe /reference:System.Windows.Forms.dll /reference:System.IO.Compression.dll /reference:System.IO.Compression.FileSystem.dll "/win32icon:$(Join-Path $pmRoot 'assets/logo-4gamers.ico')" "/resource:$zipPath,app.zip" "/out:$exe" (Join-Path $PSScriptRoot 'Launcher.cs')
if($LASTEXITCODE -ne 0){throw 'Falha na compilação'}
Get-FileHash $exe -Algorithm SHA256
