param(
    [ValidateRange(1, 65535)]
    [int]$Port = 8080
)

$ErrorActionPreference = 'Stop'
$composeFile = Join-Path $PSScriptRoot 'trust_workspace\compose.yaml'
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw 'Chưa tìm thấy Docker CLI. Hãy cài/mở Docker Desktop rồi chạy lại.'
}
$previousPort = $env:TRUST_WORKSPACE_PORT
try {
    $env:TRUST_WORKSPACE_PORT = $Port
    docker compose -f $composeFile up --build -d
    if ($LASTEXITCODE -ne 0) {
        throw 'Không khởi động được Data Trust Workspace. Xem lỗi Docker ở phía trên.'
    }
} finally {
    $env:TRUST_WORKSPACE_PORT = $previousPort
}
Write-Host "Data Trust Workspace đang chạy tại http://localhost:$Port"
