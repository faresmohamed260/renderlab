<#
Copies ONE value for the Modal secret `renderlab-api-production-config` to the clipboard.
Owner-run helper. It never prints a value; paste it into the Modal dashboard, then run with -Field clear.

  pwsh tools/copy-production-secret-value.ps1 -Field publishable   # RENDERLAB_SUPABASE_PUBLISHABLE_KEY
  pwsh tools/copy-production-secret-value.ps1 -Field dsn           # RENDERLAB_AUTH_JOB_DSN (decrypts the saved DPAPI credential)
  pwsh tools/copy-production-secret-value.ps1 -Field ca            # RENDERLAB_AUTH_JOB_DB_CA_PEM
  pwsh tools/copy-production-secret-value.ps1 -Field clear         # empty the clipboard afterwards
#>
param([Parameter(Mandatory)][ValidateSet('publishable', 'dsn', 'ca', 'clear')][string]$Field)
$ErrorActionPreference = 'Stop'
$runtime = 'B:\homelab\renderlab-inference\auth-runtime'
$dbHost = 'aws-1-eu-west-1.pooler.supabase.com'
$ref = 'rashyleshocuvpgcooxy'

switch ($Field) {
  'publishable' {
    $key = (Get-Content "$runtime\qa-config.json" -Raw | ConvertFrom-Json).key
    if ($key -notlike 'sb_publishable_*') { throw 'qa-config.json does not hold a publishable key' }
    Set-Clipboard -Value $key
  }
  'dsn' {
    # Saved with ConvertFrom-SecureString (DPAPI, this Windows user only).
    $secure = Get-Content "$runtime\job-writer-credential.dpapi" -Raw | ConvertTo-SecureString
    $plain = [Net.NetworkCredential]::new('', $secure).Password
    if ($plain -match '^\s*host=') {
      $dsn = $plain.Trim()
    } else {
      $quoted = $plain.Replace('\', '\\').Replace("'", "\'")
      $dsn = "host=$dbHost port=5432 dbname=postgres user=renderlab_job_writer.$ref password='$quoted' sslmode=verify-full"
    }
    Set-Clipboard -Value $dsn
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
