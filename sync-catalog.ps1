param([string]$Project='bigdata-project-group08',[string]$Dataset='raw_data_group08_discovered_001',[string]$DataDir=(Join-Path $PSScriptRoot 'data'))
$ErrorActionPreference='Stop'
if (!$env:CLOUDSDK_CONFIG -and (Test-Path 'D:\gcloud-config')) { $env:CLOUDSDK_CONFIG='D:\gcloud-config' }
if (Test-Path 'D:\google-cloud-sdk\bin') { $env:Path='D:\google-cloud-sdk\bin;'+$env:Path }
$items=@{}
$bucketEvidence=@{}
$tables=bq.cmd "--project_id=$Project" ls --max_results=1000 --format=json $Dataset
if ($LASTEXITCODE) { throw 'Cannot list BigQuery tables' }
foreach ($table in (($tables -join "`n") | ConvertFrom-Json)) {
  if ($table.type -ne 'EXTERNAL') { continue }
  $id=$table.tableReference.tableId
  $raw=bq.cmd "--project_id=$Project" show --format=json "$Dataset.$id"
  if ($LASTEXITCODE) { throw "Cannot read $id" }
  $meta=($raw -join "`n") | ConvertFrom-Json
  $uris=@($meta.externalDataConfiguration.sourceUris)
  if ($uris.Count -ne 1) { continue }
  $rawObjects=gcloud.cmd storage ls $uris[0]
  if ($LASTEXITCODE) { throw "Cannot resolve $id" }
  $objects=@($rawObjects | Where-Object { $_ -like 'gs://*' })
  if ($objects.Count -ne 1) { continue }
  $obj=gcloud.cmd storage objects describe $objects[0] --format=json
  if ($LASTEXITCODE) { throw "Cannot inspect $id" }
  $o=($obj -join "`n") | ConvertFrom-Json
  $name=($objects[0] -split '/')[-1]
  $file=Join-Path $DataDir $name
  if (!(Test-Path -LiteralPath $file -PathType Leaf)) { continue }
  $hex=(Get-FileHash -LiteralPath $file -Algorithm MD5).Hash
  $md5=[Convert]::ToBase64String([byte[]]@(for ($i=0;$i -lt 32;$i+=2) { [Convert]::ToByte($hex.Substring($i,2),16) }))
  if ($md5 -ne $o.md5_hash) { throw "Local/cloud mismatch: $name" }
  if ($items.ContainsKey($name)) { throw "Ambiguous table: $name" }
  $bucket=([uri]$objects[0]).Host
  if (!$bucketEvidence.ContainsKey($bucket)) {
    $checks=@{}
    $ref="gs://$bucket"
    $observed=[DateTime]::UtcNow.ToString('o')
    $expires=[DateTime]::UtcNow.AddDays(1).ToString('o')
    $rawSettings=gcloud.cmd storage buckets describe $ref --format="json(uniform_bucket_level_access)"
    if ($LASTEXITCODE -eq 0) {
      $settings=($rawSettings -join "`n") | ConvertFrom-Json
      if ($settings.uniform_bucket_level_access -is [bool]) {
        $checks['SEC.protection_controls']=@{passed=[int]$settings.uniform_bucket_level_access;total=1;reference=$ref;detail='Uniform bucket-level access enabled';scope='PLATFORM';observed_at=$observed;expires_at=$expires}
      }
    }
    $rawPolicy=gcloud.cmd storage buckets get-iam-policy $ref --format=json
    if ($LASTEXITCODE -eq 0) {
      $iam=($rawPolicy -join "`n") | ConvertFrom-Json
      if ($null -ne $iam.bindings) {
        $public=@($iam.bindings | Where-Object { $_.members -contains 'allUsers' -or $_.members -contains 'allAuthenticatedUsers' })
        $checks['ACC.policy_alignment']=@{passed=[int]($public.Count -eq 0);total=1;reference=$ref;detail='No public principal in direct bucket IAM grants';scope='PLATFORM';observed_at=$observed;expires_at=$expires}
      }
    }
    $bucketEvidence[$bucket]=$checks
  }
  $items[$name]=@{table=$meta.id; schema=$meta.schema.fields; labels=$meta.labels; controls=$bucketEvidence[$bucket]; description=$meta.description; uri=$objects[0]; generation=$o.generation; sha256=(Get-FileHash -LiteralPath $file).Hash.ToLower(); observed_at=[DateTime]::UtcNow.ToString('o')}
}
if (!$items.Count) { throw 'No matching assets' }
$target=Join-Path $DataDir 'catalog-snapshot.json'
$temp="$target.$PID.tmp"
[IO.File]::WriteAllText($temp,($items | ConvertTo-Json -Depth 15))
if (Test-Path -LiteralPath $target) { [IO.File]::Replace($temp,$target,"$target.previous") } else { [IO.File]::Move($temp,$target) }
$items.Keys
