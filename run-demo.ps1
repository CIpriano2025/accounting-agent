# Atalho para quem não programa: roda as três operações e mostra o resultado.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Ambiente não encontrado. Rode primeiro o bloco de instalação do README." -ForegroundColor Yellow
    exit 1
}

if (-not (Test-Path ".env")) {
    Write-Host "Arquivo .env não encontrado. Copie .env.example para .env e preencha a chave." -ForegroundColor Yellow
    exit 1
}

& ".venv\Scripts\python.exe" -m accounting_agent --demo
