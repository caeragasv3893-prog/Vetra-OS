#Requires -Version 5.1
[CmdletBinding()]
param(
    [string]$Destination = (Join-Path $env:USERPROFILE 'Downloads\Vetra-Live'),
    [switch]$StartVM,
    [switch]$FullScreen
)
$ErrorActionPreference = 'Stop'
$repository = 'caeragasv3893-prog/Vetra-OS'
if (!(Get-Command gh -CommandType Application -ErrorAction SilentlyContinue)) {
    throw 'Instala o GitHub CLI ou usa a página Releases do repositório privado.'
}
$raw = gh release view --repo $repository --json tagName,assets
if ($LASTEXITCODE -ne 0) { throw 'Não foi possível consultar a versão. Confirma o acesso com gh auth status.' }
$release = $raw | ConvertFrom-Json
if ($release.tagName -notmatch '^v(\d+\.\d+\.\d+)-build\.\d+\.\d+$') { throw 'Versão inválida.' }
$fileName = "Vetra-OS-$($Matches[1])-Live-amd64.iso"
$buildDir = Join-Path $Destination $release.tagName
[void][System.IO.Directory]::CreateDirectory($buildDir)
$iso = Join-Path $buildDir $fileName
$sha = "$iso.sha256"
foreach ($asset in @("$fileName.sha256", $fileName)) {
    if ($release.assets.name -notcontains $asset) { throw "A versão não inclui $asset." }
    $target = Join-Path $buildDir $asset
    if (!(Test-Path -LiteralPath $target -PathType Leaf)) {
        $staging = Join-Path $buildDir ([Guid]::NewGuid().ToString())
        gh release download $release.tagName --repo $repository --pattern $asset --dir $staging
        if ($LASTEXITCODE -ne 0) { throw "Falha na transferência de $asset." }
        Move-Item -LiteralPath (Join-Path $staging $asset) -Destination $target
        Remove-Item -LiteralPath $staging
    }
}
$expectedHash = (Get-Content -Raw -LiteralPath $sha).Trim().Split(' ')[0]
if ($expectedHash -notmatch '^[a-fA-F0-9]{64}$' -or (Get-FileHash -LiteralPath $iso -Algorithm SHA256).Hash -ne $expectedHash) {
    throw 'A ISO não corresponde à soma da versão. A VM não foi alterada.'
}
Write-Output "Vetra OS $($release.tagName) verificado em $iso"
if ($StartVM) {
    & (Join-Path $PSScriptRoot 'Test-Vetra.ps1') -Iso $iso -FullScreen:$FullScreen
}
