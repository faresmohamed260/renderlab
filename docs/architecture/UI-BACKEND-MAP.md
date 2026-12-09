# UI ↔ backend map

What the Stitch design shows, and whether the backend already supports it. The status dashboard reads the **Map** table below. Nobody types numbers into the dashboard.

| Key | Meaning |
|---|---|
| 🟢 Covered | The UI has it and the backend supports it |
| 🟠 Backend missing | The UI has it; the backend still needs work |
| 🔵 UI missing | The backend has it; the Stitch design has no screen for it yet |
| ⚪ UI only | Pure front-end behaviour, so no backend is needed |

**Audited:** 2026-12-09, read-only. Stitch project "MIGRATED COPY of RenderLab — Home (D6)", screen "RenderLab — Web App", last edited 2026-12-07. That one design holds five views: Home, Create Image, Edit Image, Library and Account Settings. Two older projects (Home D6, Explore D6) are earlier iterations and were not counted.

**Re-audit** whenever Stitch changes. List the screens, read each one, then update the rows here. Never edit in Stitch.

## Map

| Area | UI element | Status | Backend | Note |
|---|---|---|---|---|
| Studio | Prompt box + Generate button | 🟢 Covered | `app_run` create-image (FIBO 2.0) via `/v1/actions` | `instruction` field |
| Studio | Negative prompt | 🟢 Covered | FIBO form `negative_prompt` | |
| Studio | VGL JSON box | 🟢 Covered | FIBO form `vgl_json` | |
| Studio | Seed + random seed | 🟢 Covered | FIBO form `seed` | |
| Studio | Steps slider | 🟢 Covered | FIBO form `steps` | |
| Studio | Aspect ratio + custom width/height | 🟢 Covered | FIBO form `width`/`height` | Presets are UI-only; the backend validates the size |
| Studio | Inspiration image upload | 🟢 Covered | FIBO form `inspiration` (inline upload in `app_run`) | |
| Studio | Number of images (1-N) | 🟢 Covered | FIBO form `batch` (batch orchestration) | |
| Studio | Edit: source + reference images 1-4 | 🟢 Covered | edit-image, workflows `fibo-edit-1`…`4` | |
| Studio | Edit: mask tools (brush, lasso, wand…) | 🟢 Covered | FIBO edit form `mask` | Drawing is UI-only; the backend takes the mask image |
| Studio | Edit: "Auto-select subject" mask | 🟠 Backend missing | Could reuse BiRefNet | No mask-only endpoint yet |
| Studio | Model picker: FIBO | 🟢 Covered | fibo-2 (Lite/Full) | |
| Studio | Model picker: FLUX, Z-IMAGE | 🟠 Backend missing | Not in the registry | Remove from the design, or add models later (future scope) |
| Studio | Output stage: download image | 🟢 Covered | `GET /v1/media/{run}/{file}` | |
| Studio | Send to Edit / use as inspiration / reuse settings | 🟢 Covered | `app_get` returns inputs and outputs | Glue is UI-only |
| Studio | Session history strip | 🟢 Covered | `GET /v1/jobs` | |
| Studio | Zoom, compare before/after | ⚪ UI only | | |
| Apps | Enhance & Upscale | 🟢 Covered | app enhance-upscale (Kandinsky ImageSR) | |
| Apps | Remove Background | 🟢 Covered | app remove-background (BiRefNet) | |
| Apps | Faithful Upscale | 🟢 Covered | template faithful-upscale | |
| Apps | Product Photography | 🟢 Covered | template product-photography | |
| Apps | Image Relighting | 🟢 Covered | template image-relighting | |
| Apps | Ghost Mannequin | 🟢 Covered | template ghost-mannequin | |
| Apps | App menu + featured apps | 🟢 Covered | `app_catalog` | |
| Home | "In progress" cards | 🟢 Covered | `GET /v1/jobs` + job status | |
| Home | "Recent work" grid | 🟢 Covered | `GET /v1/jobs` + media | |
| Home | "Continue with" (last settings per app) | 🟢 Covered | Derived from `GET /v1/jobs` | |
| Home | "Start from a template" / idea galleries (presets) | 🟠 Backend missing | No preset catalog | Backend templates are apps, not saved presets; could be static UI content |
| Activity | Notifications panel (unread, mark read, clear) | 🟠 Backend missing | Job status only | No notification store or read state |
| Library | Renders list | 🟢 Covered | `GET /v1/jobs` | |
| Library | Delete an item | 🟢 Covered | `POST /v1/jobs/{id}/delete` | Async deletion receipt |
| Library | Search, sort, category chips | 🟠 Backend missing | Client-side filtering only | Fine for small libraries |
| Library | Folders (new, rename, move, copy) | 🟠 Backend missing | No folders | Needs a folder store |
| Library | Uploads section (standalone uploads) | 🟠 Backend missing | Uploads exist only inside jobs | |
| Library | Workspace storage meter ("1.8 / 10 GB") | 🟠 Backend missing | No usage total | Must not become a quota (owner rule) |
| Account | Display name | 🟢 Covered | `renderlab_profile` / `renderlab_profile_update` | |
| Account | Avatar upload / remove | 🟠 Backend missing | No avatar storage | |
| Account | Change email | 🟢 Covered | Supabase Auth `updateUser` | Confirmation link needs `/auth/confirm` (E2) |
| Account | Change password | 🟢 Covered | Supabase Auth (secure change ON) | Design says 12 characters; the backend requires 15, so the design text should change |
| Account | 2-step verification on/off | 🟢 Covered | Supabase MFA (TOTP) | Turning on needs a QR enrolment step the design lacks |
| Account | Recovery codes: view / copy / regenerate | 🟢 Covered | `renderlab_recovery_codes_generate` | Codes are shown once at creation, not viewable later; the design should change |
| Account | Connected accounts: Google | 🟢 Covered | Identity link/unlink (A7) | |
| Account | Connected accounts: Apple | 🟠 Backend missing | Out of scope (no Apple sign-in) | Remove from the design |
| Account | Devices & sessions + revoke + sign out everywhere | 🟢 Covered | `renderlab_sessions`, `_session_revoke`, `_sessions_revoke_others` | |
| Account | Export personal data | 🟢 Covered | `renderlab_export_request` + account worker | |
| Account | Delete account (type DELETE) | 🟢 Covered | `renderlab_account_deletion_request` | The backend schedules deletion with a grace period; it isn't instant |
| Account | Preferences, Documentation, Send feedback | 🟠 Backend missing | Nothing behind them | Decide if needed |
| Account | Sign out | 🟢 Covered | Supabase sign-out | |
| Auth | Sign-in page (email + password, Google) | 🔵 UI missing | Supabase Auth, qualified | No screen in the design |
| Auth | Sign-up + email confirmation page | 🔵 UI missing | Supabase Auth; `/auth/confirm` route (E2) | |
| Auth | Forgot / reset password | 🔵 UI missing | Supabase recovery, qualified | |
| Auth | 2-step code prompt at sign-in + backup-code entry | 🔵 UI missing | Supabase MFA + `renderlab_recovery_code_use` | |
| Auth | Re-confirm identity before risky actions | 🔵 UI missing | Recent sign-in rule (10 min) | Needed for deletion, 2-step removal |
| Account | Security history (sign-ins, changes) | 🔵 UI missing | `renderlab_security_events` | |
| Account | Pending deletion: status + cancel | 🔵 UI missing | `renderlab_account_deletion_status` / `_cancel` | |
| Account | Past exports + download link | 🔵 UI missing | `renderlab_exports` + `/v1/account/exports/{id}/link` | |
| Studio | Job states: cancel batch, recover stuck job | 🔵 UI missing | `/v1/jobs/{id}/cancel`, `/recover` | |
| Studio | Generation error display | 🔵 UI missing | Job error states | The design shows only the success path |

## Stitch prompt: design text fixes (2026-12-09)

The owner pastes this into Stitch. Agents never edit Stitch. Afterwards, re-audit and update the rows above.

```text
On the "RenderLab — Web App" screen, Account Settings view, make these content fixes only. Keep the layout, sizes, styling and every other component exactly as they are.

1. Security > Change password: change the helper text to "Use a strong password with at least 15 characters." Add a small hint under the New password field: "At least 15 characters. Can't be the same as your current password."

2. Security > Recovery codes: backup codes can only be seen once, when they are created. Replace the "View codes" button with "Generate new codes". Show the code list only in a just-generated state, with a warning above it: "Save these now. You won't be able to see them again, and generating new codes cancels the old ones." Keep "Copy all", and add "Download .txt" next to it. In the default state, show "Backup codes are set up" instead of the codes.

3. Security > Two-factor authentication: next to the "Disable 2FA" state, add the off state too: a "Set up 2FA" button that opens a small panel with a QR code placeholder, a "Can't scan? Enter this key" text, a 6-digit code input and a "Verify and turn on" button.

4. Danger zone: the account is locked at once and permanently deleted after 7 days, so it can still be cancelled. Change the description to "Your account is locked immediately and permanently deleted after 7 days. You can cancel during that time by signing in." Rename the "Delete forever" button to "Delete my account". Add a second state of this card: "Deletion scheduled for <date>", with a "Cancel deletion" button.

5. Connected accounts: remove the Apple row. Keep Google only.

6. Studio model picker (Create and Edit): remove the FLUX and Z-IMAGE options. Keep FIBO only.
```
