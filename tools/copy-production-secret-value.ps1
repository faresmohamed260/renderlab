<#
Copies ONE value for the Modal secret `renderlab-api-production-config` to the clipboard.
Owner-run helper. It never prints a value; paste it into the Modal dashboard, then run with -Field clear.

  pwsh tools/copy-production-secret-value.ps1 -Field publishable   # RENDERLAB_SUPABASE_PUBLISHABLE_KEY
  pwsh tools/copy-production-secret-value.ps1 -Field dsn           # RENDERLAB_AUTH_JOB_DSN (decrypts the saved DPAPI credential)
  pwsh tools/copy-production-secret-value.ps1 -Field ca            # RENDERLAB_AUTH_JOB_DB_CA_PEM
  pwsh tools/copy-production-secret-value.ps1 -Field clear         # empty the clipboard afterwards
#>
param([Parameter(Mandatory)][ValidateSet('publishable', 'dsn', 'ca', 'clear')][string]$Field,
      [string]$Runtime = 'B:\homelab\renderlab-inference\auth-runtime')
$ErrorActionPreference = 'Stop'
$runtime = $Runtime
$dbHost = 'aws-1-eu-west-1.pooler.supabase.com'
$ref = 'rashyleshocuvpgcooxy'

switch ($Field) {
  'publishable' {
    $key = (Get-Content "$runtime\qa-config.json" -Raw | ConvertFrom-Json).key
    if ($key -notlike 'sb_publishable_*') { throw 'qa-config.json does not hold a publishable key' }
    Set-Clipboard -Value $key
  }
  'dsn' {
    # Hex of a DPAPI blob (this Windows user only). Decrypt directly so it works whether it was saved by
    # ConvertFrom-SecureString (UTF-16 text) or by Python CryptProtectData (UTF-8 bytes).
    Add-Type -AssemblyName System.Security
    $hex = (Get-Content "$runtime\job-writer-credential.dpapi" -Raw).Trim()
    if ($hex -notmatch '^[0-9a-fA-F]+$' -or $hex.Length % 2) { throw 'job-writer-credential.dpapi is not a hex DPAPI blob' }
    $bytes = [Convert]::FromHexString($hex)
    $clear = [Security.Cryptography.ProtectedData]::Unprotect($bytes, $null, 'CurrentUser')
    $utf16 = $clear.Length -ge 2 -and $clear.Length % 2 -eq 0 -and ($clear[1..($clear.Length - 1)] | Where-Object { $_ -eq 0 }).Count -ge ($clear.Length / 2 - 1)
    $plain = if ($utf16) { [Text.Encoding]::Unicode.GetString($clear) } else { [Text.Encoding]::UTF8.GetString($clear) }
    [Array]::Clear($clear, 0, $clear.Length)
    if ($plain -match '^\s*host=') {
      $dsn = $plain.Trim()
    } else {
      $quoted = $plain.Replace('\', '\\').Replace("'", "\'")
      $dsn = "host=$dbHost port=5432 dbname=postgres user=renderlab_job_writer.$ref password='$quoted' sslmode=verify-full"
    }
    Set-Clipboard -Value $dsn
    $shape = if ($plain -match '^\s*host=') { 'saved full connection string' } else { "built from a saved password of $($plain.Length) characters" }
    Write-Host "DSN: $shape." -ForegroundColor DarkGray
    $plain = $null; $dsn = $null; $quoted = $null
  }
  'ca' {
    $pem = Get-Content "$runtime\job-writer-ca.crt" -Raw
    if ($pem -notmatch '-----BEGIN CERTIFICATE-----') { throw 'job-writer-ca.crt is not a PEM certificate' }
    Set-Clipboard -Value $pem
  }
  'clear' { Set-Clipboard -Value ' '; Write-Host 'Clipboard emptied.'; return }
}
Write-Host "Copied $Field to the clipboard (not shown). Paste it into Modal, then run with -Field clear."
