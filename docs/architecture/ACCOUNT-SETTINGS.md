# Account settings — backend specification

[Dashboard](../README.md) | [Handoff](../../HANDOFF.md) | [Existing app contract](APP-ABSTRACTION.md)

**Status: Planned — 2026-12-07.** Requirements for later implementation; external Stitch design only. No backend or deployment changes.

| Section | Required features |
|---|---|
| Profile | Upload/replace/remove avatar, edit display name, change email with verification |
| Security | Set/change password, two-factor authentication, single-use recovery codes |
| Connected accounts | Link/unlink Google and Apple; protect last usable sign-in method |
| Devices and sessions | Current device, active sessions, last activity, revoke individual sessions, sign out everywhere |
| Privacy and data | Request and download personal data export |
| Danger zone | Permanently delete account and associated data |

Preferences and storage are separate. No subscriptions, billing, credits, paid plans, upgrades or usage limits.

## Authentication and security

- Sign-up, sign-in, sign-out, email verification, verified email change, password reset and recovery.
- Google/Apple OAuth with server-side assertion validation, PKCE/state/nonce as applicable. Explicit authenticated linking; no silent linking via unverified email.
- Prefer managed authentication and MFA primitives. Proposed MFA: authenticator-app TOTP; recovery codes random, hashed, single-use, rate-limited, shown once and atomically replaced. Verify provider capability first. OAuth-only accounts must work without passwords.
- Recent authentication for sensitive changes, MFA/recovery codes, identity linking/unlinking, global revocation, export and deletion. Security events and notifications for new-device login and sensitive changes. Generic unauthenticated recovery responses.
- Secure session transport and rotation, redirect allowlist, CSRF protection for cookie sessions, rate limiting, input validation, owner checks, consistent safe errors; never log credentials or tokens. Define expiration and actual revocation latency.

## Ownership and logical records

The authenticated server boundary must derive immutable internal owner scope from validated identity, not browser input. Preserve trusted native Modal history_action owner/key, durable reservations, cancellation, duplicate protection, R2 verification and recovery. Never expose privileged Modal/R2 credentials. Audit historical owner mapping before migration; never automatically reassign data.

| Record | Logical fields |
|---|---|
| Profile | Immutable user ID, display name, private avatar ref, timestamps; email from identity authority |
| Identity | User ID, provider, unique provider subject; provider-managed credentials |
| Session | Session ID, user ID, safe device label, creation/last-seen/expiry/revocation, provider reference |
| Security event | User ID, type, time, minimal safe metadata; no secrets |
| Export request | ID, owner, state, timestamps, private artifact ref, expiry, retry/error |
| Deletion request | ID, owner, state, timestamps, cleanup checkpoints, retry/error |

Logical requirements, not physical schema. Reuse provider-native records, enforce default-deny owner-scoped access and server-only privileged mutations. Validate avatar type/content/size; private objects and short-lived authorized URLs; clean replaced avatars.

## Server operations (proposed, not frozen routes)

Profile read/update and avatar upload/finalize/remove; email change and password change/reset; MFA enroll/verify/disable and recovery-code regeneration; identity list/link/unlink; session list/revoke/revoke-all; security event history; export request/status/download; deletion request/status. All must enforce appropriate authentication, ownership, reauthentication, validation and safe errors. Reconcile actual service contracts before coding.

## Export and account deletion

Export profile/account information and owner-scoped application metadata/media according to a final manifest. Exclude secrets and other owners' data. Durable asynchronous generation, verified private artifact, expiring authorized download and expiry cleanup.

Deletion: confirm irreversible scope and reauthenticate; durably register request, block new work, revoke sessions, settle or safely cancel active jobs, enumerate owner data, remove verified eligible R2 objects and application records, remove provider identity, verify cleanup. Idempotent retries and resumable checkpoints across services. Preserve guarded/uncertain history safeguards; unresolved work remains blocked/pending, never reported deleted. Do not delete shared models or other owners' resources. Define backup and minimal audit retention before launch.

## Implementation sequence and tests

1. Audit existing owner mapping, history/storage contracts; choose auth provider/session strategy and migration; verify Google/Apple prerequisites, email delivery, MFA/recovery support.
2. Auth lifecycle and trusted owner boundary: cross-owner denial, invalid/expired tokens and caller owner override rejection.
3. Profile and avatar: invalid uploads, email conflicts, verification and unauthorized access.
4. MFA, linked identities, sessions and alerts: replay prevention, last-method protection, rate limits, OAuth-only accounts, revocation enforcement.
5. Export/deletion: expired links, partial-failure retries, concurrent jobs, cross-owner denial, blocked guarded actions and end-to-end cleanup.
6. Integrate the external Stitch UI after backend qualification; test all controls and loading/error/empty states and destructive confirmations.

Open decisions: provider, server boundary, registration policy, MFA/recovery implementation, session TTL/revocation guarantees, Apple prerequisites, email delivery, export manifest/retention and deletion/backup policy. No provider setup assumed. No runtime or feature tests performed.
