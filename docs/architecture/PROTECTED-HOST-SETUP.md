# Protected Modal qualification host — operator setup

[Readiness checklist](AUTH-READINESS.md) | [Host source](../../archive/model-infra/auth_host.py)

## Secret provisioning (operator only)

Use the [Modal Secrets dashboard](https://modal.com/secrets), environment main, and create a custom named secret **renderlab-auth-qualification-config**. Do not overwrite unrelated secrets. Never put a credential in chat, Git, a browser application, or an unencrypted configuration file.

| Required key | Value or approved source |
|---|---|
| RENDERLAB_SUPABASE_REF | rashyleshocuvpgcooxy |
| RENDERLAB_SUPABASE_PUBLISHABLE_KEY | Existing project publishable key, from Supabase Connect settings or local auth-runtime/qa-config.json |
| RENDERLAB_AUTH_QUALIFICATION_USERS | eaba7d2e-9bf4-4d0e-9377-7cadcda2a293,c47e970b-eee1-4498-8072-4dd5dbd20e41 |
| RENDERLAB_AUTH_JOB_DB_HOST | aws-1-eu-west-1.pooler.supabase.com |
| RENDERLAB_AUTH_JOB_DSN | Dedicated renderlab_job_writer connection, session port 5432, database postgres, sslmode=verify-full |
| RENDERLAB_AUTH_JOB_DB_CA_PEM | Complete certificate PEM from job-writer-ca.crt in the local auth-runtime directory |

DSN format (placeholder, not a secret): host=aws-1-eu-west-1.pooler.supabase.com port=5432 dbname=postgres user=renderlab_job_writer.rashyleshocuvpgcooxy password=REPLACE_WITH_DEDICATED_SERVICE_PASSWORD sslmode=verify-full. Use appropriate libpq connection-string quoting for special characters. Use the existing service credential via the owner's approved credential-handling process; it was saved encrypted in job-writer-credential.dpapi under B:/homelab/renderlab-inference/auth-runtime. If the operator cannot access that service credential, use an explicitly authorized dedicated-role rotation and update local credential storage; never reset a personal email, QA account, or database administrator password. Leave RENDERLAB_AUTH_ALLOWED_ORIGINS and RENDERLAB_AUTH_JOB_DB unset. The protected host rejects direct browser origins.

## Production secret (B2, owner only)

For the public production host [production_host.py](../../archive/model-infra/production_host.py) (Modal app `renderlab-api`, not deployed). Create a **new** secret; do not edit the qualification secret above.

1. [Modal Secrets](https://modal.com/secrets), environment **main** → Create new secret → Custom.
2. Name: **renderlab-api-production-config**.
3. Add exactly these five keys. No `RENDERLAB_AUTH_QUALIFICATION_USERS` (the host refuses to start with one).

| Key | Value | How to get it |
|---|---|---|
| RENDERLAB_SUPABASE_REF | `rashyleshocuvpgcooxy` | Type it |
| RENDERLAB_SUPABASE_PUBLISHABLE_KEY | Publishable key | `pwsh tools/copy-production-secret-value.ps1 -Field publishable` |
| RENDERLAB_AUTH_JOB_DB_HOST | `aws-1-eu-west-1.pooler.supabase.com` | Type it |
| RENDERLAB_AUTH_JOB_DSN | Job-writer connection string | `pwsh tools/copy-production-secret-value.ps1 -Field dsn` (decrypts the saved DPAPI credential to the clipboard; never shown) |
| RENDERLAB_AUTH_JOB_DB_CA_PEM | Database CA certificate | `pwsh tools/copy-production-secret-value.ps1 -Field ca` |

4. After pasting the last value: `pwsh tools/copy-production-secret-value.ps1 -Field clear`. If Windows clipboard history (Win+V) is on, delete the entries there too.
5. Save, then tell the agent. The agent checks only that the secret exists (`modal secret list`), never its values. Deploying still needs the security review and a separate owner go-ahead.

Do not set `RENDERLAB_AUTH_ALLOWED_ORIGINS`, `RENDERLAB_AUTH_MODE` or `RENDERLAB_AUTH_JOB_MANAGEMENT`: the host fixes them (origin `https://renderlab.faresuniform.uk`) and refuses other values.

## Qualification after provisioning

Confirm named secret exists (metadata only). Deploy model-infra/auth_host.py in main as renderlab-auth-qualification, not either inference/history app. Verify anonymous proxy denial and authorized health from a trusted server-side client; confirm no browser credentials, test database connection and endpoint denial, then qualify a single planned GPU action and restore the exact receipt after interruption. Stop the qualification app if the security boundary fails. No production DNS, UI or public access changes. See [Modal secrets documentation](https://modal.com/docs/guide/secrets) and [proxy authentication](https://modal.com/docs/guide/webhook-proxy-auth).

## Current qualification checkpoint

Owner secret provisioning complete; protected CPU host deployed. PEM line wrapping restored without changing certificate DER bytes; pinned dashboard CA fingerprint and cloud restricted-role TLS connection verified using one-off CPU configuration probe. Anonymous HTTP access denied. Authorized proxy HTTP requests still fail at Modal (401 invalid credentials); temporary test tokens revoked. No need to re-enter database credentials. See [deployment evidence](AUTH-READINESS.md#protected-modal-host-deployment--2026-12-08).

## Updated HTTP checkpoint

Positive protected HTTP health and application anonymous guard verified with scoped temporary proxy authentication; earlier probe tokens revoked. Temporary loopback restart relay ready for manual QA sign-in, not public deployment. See [restart preparation and cleanup](AUTH-READINESS.md#b2-protected-http-qualification-and-pending-restart-preparation--2026-12-08).
