#Requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)]
    [string]$Iso,
    [switch]$FullScreen
)
$ErrorActionPreference = 'Stop'
$tool = Join-Path $env:ProgramFiles 'Oracle\VirtualBox\VBoxManage.exe'
if (!(Test-Path -LiteralPath $tool)) { throw 'VirtualBox não encontrado.' }
function Invoke-VetraVBox {
    & $tool @args
    if ($LASTEXITCODE -ne 0) { throw "Erro do VirtualBox ($LASTEXITCODE)." }
}
$path = (Resolve-Path -LiteralPath $Iso).ProviderPath
if ([IO.Path]::GetFileName($path) -notmatch '^Vetra-OS-\d+\.\d+\.\d+-Live-amd64\.iso$') {
    throw 'Escolhe uma ISO Vetra Live amd64.'
}
$hash = (Get-Content -LiteralPath "$path.sha256" -Raw).Trim().Split(' ')[0]
if ($hash -notmatch '^[a-fA-F0-9]{64}$' -or (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $hash) {
    throw 'A soma SHA-256 não coincide. Descarrega novamente a ISO e o ficheiro .sha256.'
}
$name = 'Vetra Live - Preview'
$tag = 'Vetra/ManagedLive'
$registered = @(Invoke-VetraVBox list vms)
if ($registered -match '^"Vetra Live - Preview" ') {
    $id = Invoke-VetraVBox getextradata $name $tag
    if ($id -ne 'Value: v1') { throw 'Já existe uma VM com este nome. Foi preservada.' }
    $info = Invoke-VetraVBox showvminfo $name --machinereadable
    if (!($info -contains 'VMState="poweroff"')) { throw 'Desliga primeiro a VM Vetra Live - Preview.' }
} else {
    Invoke-VetraVBox createvm --name $name --ostype Debian_64 --register
    Invoke-VetraVBox modifyvm $name --memory 4096 --cpus 2 --graphicscontroller vmsvga --vram 128 --boot1 dvd --boot2 none --boot3 none --boot4 none --nic1 nat
    Invoke-VetraVBox storagectl $name --name 'Vetra Optical' --add sata --controller IntelAhci --portcount 1
    Invoke-VetraVBox setextradata $name $tag v1
}
Invoke-VetraVBox storageattach $name --storagectl 'Vetra Optical' --port 0 --device 0 --type dvddrive --medium $path
if ($FullScreen) {
    Invoke-VetraVBox setextradata $name GUI/Fullscreen true
}
Invoke-VetraVBox startvm $name --type gui
