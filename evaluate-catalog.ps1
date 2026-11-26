param([string]$Project='bigdata-project-group08',[string]$Dataset='raw_data_group08_discovered_001',[string]$DataDir=(Join-Path $PSScriptRoot 'data'))
$ErrorActionPreference='Stop'
& (Join-Path $PSScriptRoot 'sync-catalog.ps1') -Project $Project -Dataset $Dataset -DataDir $DataDir
$api='http://127.0.0.1:8501/api'
$assets=Invoke-RestMethod "$api/assets"
foreach ($asset in $assets.psobject.Properties.Name) {
  $body=@{asset=$asset} | ConvertTo-Json
  $result=Invoke-RestMethod "$api/evaluations" -Method Post -Body $body -ContentType 'application/json' -TimeoutSec 600
  Write-Output "$asset $($result.id)"
}
