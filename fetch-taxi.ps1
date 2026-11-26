param([string]$DataDir=(Join-Path $PSScriptRoot 'data'))
$ErrorActionPreference='Stop'
[void][IO.Directory]::CreateDirectory($DataDir)
$name='yellow_tripdata_2024-01.parquet'
$target=Join-Path $DataDir $name
$hash='C4D59DA7BBC8ABAEEEB1727947EE93D9891A71ACB42854BD80DB1571B2030510'
if (!(Test-Path -LiteralPath $target)) {
  $temp="$target.$PID.tmp"
  try {
    curl.exe --fail --location --output $temp "https://d37ci6vzurychx.cloudfront.net/trip-data/$name"
    if ($LASTEXITCODE -or (Get-FileHash -LiteralPath $temp).Hash -ne $hash) {throw 'Download failed or unexpected file digest'}
    [IO.File]::Move($temp,$target)
  } finally {if(Test-Path -LiteralPath $temp){Remove-Item -LiteralPath $temp}}
}
if ((Get-FileHash -LiteralPath $target).Hash -ne $hash) {throw 'Existing file digest differs from the tested experiment'}
Write-Output $target
