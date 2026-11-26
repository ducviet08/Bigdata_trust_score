param([string]$OlistDir = (Join-Path $PSScriptRoot 'data'))
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:OLIST_DIR = (Resolve-Path -LiteralPath $OlistDir).Path.Replace('\','/')
$secret = Join-Path $PSScriptRoot '.local-password'
if (!(Test-Path -LiteralPath $secret)) { [IO.File]::WriteAllText($secret,[guid]::NewGuid().ToString('N')) }
$env:DB_PASSWORD = [IO.File]::ReadAllText($secret)
docker compose up -d --build
exit $LASTEXITCODE
