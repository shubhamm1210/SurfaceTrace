$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$bytes = New-Object byte[] 32
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$config = (Get-Content -Raw "$root\.env.example").Replace('replace_with_random_local_password', [BitConverter]::ToString($bytes).Replace('-', ''))
New-Item -Path "$root\.env" -ItemType File -Value $config | Out-Null
