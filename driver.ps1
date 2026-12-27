$ErrorActionPreference = 'Stop'
$folder = Join-Path $env:TEMP ([Guid]::NewGuid().ToString())
$package = Join-Path $folder 'ViGEmBus.exe'
$source = 'https://github.com/nefarius/ViGEmBus/releases/download/v1.22.0/ViGEmBus_1.22.0_x64_x86_arm64.exe'
try {
    New-Item -ItemType Directory -Path $folder | Out-Null
    Invoke-WebRequest -Uri $source -UseBasicParsing -OutFile $package
    $signature = Get-AuthenticodeSignature -FilePath $package
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'Nefarius Software Solutions') {
        throw 'Driver publisher could not be verified.'
    }
    Start-Process -FilePath $package -Wait
} catch {
    Write-Warning $_
    Write-Warning 'Use Driver page in Deck-U to review the official release.'
    Read-Host 'Press Enter to return'
} finally {
    if (Test-Path -LiteralPath $package) { Remove-Item -LiteralPath $package }
    if (Test-Path -LiteralPath $folder) { Remove-Item -LiteralPath $folder }
}
