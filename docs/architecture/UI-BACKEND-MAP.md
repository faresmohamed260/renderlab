# UI ↔ backend map

What the Stitch design shows, and whether the backend already supports it. The status dashboard reads the **Map** table below. Nobody types numbers into the dashboard.

| Key | Meaning |
|---|---|
| 🟢 Covered | The UI has it and the backend supports it |
| 🟠 Backend missing | The UI has it; the backend still needs work |
| 🔵 UI missing | The backend has it; the Stitch design has no screen for it yet |
| ⚪ UI only | Pure front-end behaviour, so no backend is needed |

**Audited:** 2026-12-09, read-only; re-audited the same day after the design text fixes (all 6 applied). Stitch project "MIGRATED COPY of RenderLab — Home (D6)", screen "RenderLab — Web App", last edited 2026-12-07. That one design holds five views: Home, Create Image, Edit Image, Library and Account Settings. Two older projects (Home D6, Explore D6) are earlier iterations and were not counted.

**Interaction states** audited 2026-12-09 across all views from the design's scripts (toasts, dialogs, hidden panels), compared with each backend flow. Rows start with "States:".

**2026-12-13:** Perceived Performance edits E1–E5 (design system + web app screen); prompts and before/after snapshots kept outside the repo in the Stitch snapshot folder `2026-12-13-pp`. Rows marked "Stitch E…" were re-checked after those edits.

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
| Studio | Edit: "Auto-select subject" mask | 🟠 Backend missing | Could reuse BiRefNet | Keep → **U6** |
| Studio | Basic edit tools (crop, rotate, flip, resize, adjustments) + Save copy/replace | 🟠 Backend missing | No save-edited-image path | **U5**. In the Studio since 2026-12-09, but shallow (no crop box, resize does nothing, Edit Image panel not wired); fix prompts A-B below |
| Studio | Model picker: FIBO only | 🟢 Covered | fibo-2 (Lite/Full) | FLUX/Z-IMAGE removed 2026-12-09 |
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
| Home | "Start from a template" / idea galleries (presets) | 🟠 Backend missing | No preset catalog | Keep, **deferred** (owner): bigger future feature that will host future apps |
| Activity | Notifications panel (unread, mark read, clear) | 🟠 Backend missing | Job status only | Keep → **U1** (in-app + browser push) |
| Library | Renders list | 🟢 Covered | `GET /v1/jobs` | |
| Library | Delete an item | 🟢 Covered | `POST /v1/jobs/{id}/delete` | Async deletion receipt |
| Library | Search, sort, category chips | 🟠 Backend missing | Client-side filtering only | Keep → **U4** |
| Library | Albums + favorites (replaced folders) | 🟠 Backend missing | No albums or favorites | **U3**; in the design since 2026-12-09 |
| Library | Image viewer (open an image: large view, details, actions) | ⚪ UI only | Details come from `GET /v1/jobs` | In the design since 2026-12-09; no pan when zoomed, fake prompt for uploads, delete closes it; fix prompt C below |
| Library | Uploads section (standalone uploads) | 🟠 Backend missing | Uploads exist only inside jobs | Keep → **U2** |
| Account | Display name | 🟢 Covered | `renderlab_profile` / `renderlab_profile_update` | |
| Account | Avatar upload / remove | 🟢 Covered | Private `avatars` bucket (A9, live qualified) | Earlier row was stale |
| Account | Change email | 🟢 Covered | Supabase Auth `updateUser` | Confirmation link needs `/auth/confirm` (E2) |
| Account | Change password | 🟢 Covered | Supabase Auth (secure change ON) | 15-character minimum matches the design (fixed 2026-12-09) |
| Account | 2-step verification on/off | 🟢 Covered | Supabase MFA (TOTP) | Setup panel with QR + 6-digit verify added 2026-12-09 |
| Account | Recovery codes: generate / copy / download | 🟢 Covered | `renderlab_recovery_codes_generate` | Shown once at creation, as the design now says |
| Account | Connected accounts: Google only | 🟢 Covered | Identity link/unlink (A7) | Apple removed 2026-12-09 |
| Account | Devices & sessions + revoke + sign out everywhere | 🟢 Covered | `renderlab_sessions`, `_session_revoke`, `_sessions_revoke_others` | |
| Account | Export personal data | 🟢 Covered | `renderlab_export_request` + account worker | |
| Account | Delete account (type DELETE) + scheduled state + cancel | 🟢 Covered | `renderlab_account_deletion_request` / `_status` / `_cancel` | 7-day grace period as the design says; but the scheduled card belongs on a locked-account screen (see States rows) |
| Account | Preferences, Documentation, Send feedback | 🟠 Backend missing | Nothing behind them | Keep all → **U7** Preferences, **U8** feedback, **U9** docs link. All three in the design since 2026-12-09 |
| Account | Sign out | 🟢 Covered | Supabase sign-out | |
| Auth | Sign-in page (email + password, Google) | 🟢 Covered | Supabase Auth, qualified | Re-audit: errors, unconfirmed-email state, Google return and error. Demo email is prefilled; clear it at integration |
| Auth | Sign-up + email confirmation page | 🟢 Covered | Supabase Auth; `/auth/confirm` route (E2) | Re-audit: 15-character checks, 6-digit code, 60 s resend, link page needs a Confirm click |
| Auth | "Sign-ups are closed" state (sign-up form and new Google accounts) | 🔵 UI missing | Supabase returns `422 signup_disabled` ("Signups not allowed for this instance") since 2026-12-09 | Owner decision: new sign-ups off until the owner declares RenderLab finished. Add to next Stitch prompt: friendly closed message, keep Sign in available |
| Auth | Forgot / reset password | 🟢 Covered | Supabase recovery, qualified | Re-audit: neutral "if an account exists" message, code, new password, signed out everywhere |
| Auth | Email-link landing page `/auth/confirm` (all link types) | 🔵 UI missing | Supabase `POST /auth/v1/verify` (token_hash); temporary plain page live 2026-12-09 ([site/](../../site/maintenance/auth/confirm/index.html)) | Owner 2026-12-09: the future UI must cover it. States: Confirm button (no auto-verify), Confirming…, email confirmed, email changed, "one more step" (other address must confirm), reset → new password + repeat (15+ chars) → "signed out everywhere", link expired/used + way to request a new email, invalid link, connection error. Add to next Stitch prompt; the Stitch app replaces the temporary page |
| Auth | 2-step code prompt at sign-in + backup-code entry | 🟢 Covered | Supabase MFA + `renderlab_recovery_code_use` | Re-audit: warns a backup code turns 2-step off, reminder toast after |
| Account | Security history (sign-ins, changes) | 🟢 Covered | Email alerts + devices list | Owner decision 2026-12-09: no history screen; `renderlab_security_events` stays backend-only (kept 1 year) |
| States: app | Toast messages (≈49 across the app) | 🟢 Covered | | Success and error variants (re-audit) |
| States: app | "RenderLab is temporarily unavailable" banner (API down / 5xx / network), auto-hides when back | 🔵 UI missing | `GET /health`; any 502/503/504 or network failure | Found 2026-12-09 ([runbook](OPERATIONS-RUNBOOK.md#1--api-down-or-erroring)). Sign-in keeps working (Supabase is separate), so users land in an app that can't load. Calm message, "your renders are safe", no data loss wording |
| States: library | Library couldn't load (error + Try again instead of endless skeleton) | 🟢 Covered | `GET /v1/jobs` fails | Stitch E4 2026-12-13: "Couldn't load your library." + Retry; "Still loading…" after a slow load |
| States: app | Error vs success styling for messages | 🟢 Covered | Backend refusals | Re-audit: red error variant used for every refusal |
| States: app | Busy state on buttons (Saving…, spinner, disabled) | 🟢 Covered | Every call is a network request | Re-audit: Saving…/Verifying…/Exporting…/Deleting…/Generating spinner |
| States: app | Re-confirm identity dialog (password or Google, then 2-step code) | 🟢 Covered | Recent sign-in rule (10 min) + AAL2 | Re-audit: used before new backup codes and delete account; includes backup-code and wrong-password states |
| States: app | "Session expired, sign in again" | 🟢 Covered | Expired/revoked session returns 401 | Re-audit: dialog with Sign in button |
| States: app | Sign out lands on the sign-in page | 🟢 Covered | Supabase sign-out | Re-audit: sign-in screen with "You've been signed out." |
| States: studio | Generate disabled until prompt or image | 🟢 Covered | Form validation | Tooltip explains why |
| States: studio | Progress (activity bar, progressive reveal, batch n/N) | 🟢 Covered | Job status | |
| States: studio | Failed generation on the stage (message + Retry) | 🟢 Covered | Job error state | Re-audit: Create and Edit stages, Try again + Edit settings |
| States: studio | Input refused (file type, too large, bad size) | 🟢 Covered | `app_validate` refusals | Re-audit: dropzone hint + width/height error |
| States: studio | Stop a running batch | 🟢 Covered | `/v1/jobs/{id}/cancel` | Re-audit: Stop pill; "Stopped. 2 of 4 images were finished and kept." |
| States: studio | Per-image batch tiles (own stage, failed + retry as new render, canceled) and cancel results (Canceling… → Canceled / Finished before the cancel / Could not cancel) | 🟢 Covered | Per-image progress + `cancel` state (PP8) | Stitch E3/E5 2026-12-13 |
| States: studio | Stage progress: Preparing → Starting a GPU / Waiting for a GPU ("2 earlier requests waiting") → Generating ("Step 12 of 28", blurred Preview) → Saving → Done; ETA only when sent; amber "Taking longer than usual — still working." | 🟢 Covered | `GET /v1/jobs/{id}` per-image `stage`, `step/total`, `waiting.ahead`, `eta`, `slow` + PP6 live messages ([PERCEIVED-PERFORMANCE](PERCEIVED-PERFORMANCE.md)) | Stitch E2/E5 2026-12-13; invented percentages removed. ETA and slow stay off until P7 data (owner decision) |
| States: studio | "We couldn't confirm this render" final state (+ Try again as a new render, user's choice) | 🔵 UI missing | Recover settles uncertain (rare) | Found 2026-12-09. Frontend calls recover automatically once on `needs_recovery`/`submission_unknown` (safe: never re-runs); this state only if that can't confirm |
| States: studio | Interrupted job: "Checking…" then recovered or failed | 🟢 Covered | `/v1/jobs/{id}/recover` | Re-audit: "Connection lost. Checking on your render…"; no auto-retry |
| States: studio | Live connection chip: Reconnecting… → Catching up… | 🟢 Covered | Supabase Realtime private channel + GET resync (PP6, migration at P7) | Stitch E2/E4 2026-12-13; also in Activity entries |
| States: library | Delete confirmation dialog | 🟢 Covered | | |
| States: library | "Deleting…" pending, then gone or failed | 🟢 Covered | Async deletion receipt | Re-audit: overlay, then error toast on failure |
| States: library | Empty state | 🟢 Covered | | |
| States: library | Loading placeholders | 🟢 Covered | `GET /v1/jobs` | Re-audit: skeleton grid |
| States: account | Profile saved | 🟢 Covered | | |
| States: account | Email change pending ("check both inboxes") | 🟢 Covered | Supabase email change | Re-audit: notice + Resend / Cancel change |
| States: account | Password checks (15 chars, differs, match) | 🟢 Covered | | Client-side copies of backend rules |
| States: account | Wrong current password + emailed code step | 🟢 Covered | Secure password change | Re-audit: error + 6-digit email code step |
| States: account | 2-step: turn on panel + wrong code | 🟢 Covered | Supabase MFA | |
| States: account | 2-step: turn off asks for a code | 🟢 Covered | AAL2 required | Re-audit: dialog with code or backup code |
| States: account | 2-step just turned on: show backup codes | 🟢 Covered | `renderlab_recovery_codes_generate` | Re-audit: fresh codes shown on enable |
| States: account | New backup codes: confirm "old codes stop working" | 🟢 Covered | Old codes are cancelled | Re-audit: confirm, then Confirm it's you |
| States: account | Disconnect Google: confirm + refusal | 🟢 Covered | A7 guard | Re-audit: confirm dialog + only-sign-in-method error |
| States: account | Connect Google: return from Google, success or error | 🟢 Covered | OAuth callback (E2) | Re-audit: success and error toasts |
| States: account | Revoke device / sign out everywhere | 🟢 Covered | Session RPCs | No confirmation; acceptable |
| States: account | Export: preparing (ready within 24 hours, daily worker), ready + download, expired | 🟢 Covered | `renderlab_exports` + link endpoint | Re-audit: three states in the card |
| States: account | Deletion requested: user is signed out, account locked | 🟢 Covered | Lock blocks everything except status/cancel | Re-audit: Confirm it's you, then signed-out dialog with lock date |
| States: account | Signed in while deletion pending: lock screen with only "Cancel deletion" | 🟢 Covered | `_status` / `_cancel` (needs recent sign-in) | Re-audit: full-page lock screen; settings card removed |

## Stitch prompt: design text fixes (2026-12-09)

🟢 **Applied and verified** in the re-audit on 2026-12-09. Kept as a record. The owner pastes prompts like this into Stitch. Agents never edit Stitch. Afterwards, re-audit and update the rows above.

```text
On the "RenderLab — Web App" screen, Account Settings view, make these content fixes only. Keep the layout, sizes, styling and every other component exactly as they are.

1. Security > Change password: change the helper text to "Use a strong password with at least 15 characters." Add a small hint under the New password field: "At least 15 characters. Can't be the same as your current password."

2. Security > Recovery codes: backup codes can only be seen once, when they are created. Replace the "View codes" button with "Generate new codes". Show the code list only in a just-generated state, with a warning above it: "Save these now. You won't be able to see them again, and generating new codes cancels the old ones." Keep "Copy all", and add "Download .txt" next to it. In the default state, show "Backup codes are set up" instead of the codes.

3. Security > Two-factor authentication: next to the "Disable 2FA" state, add the off state too: a "Set up 2FA" button that opens a small panel with a QR code placeholder, a "Can't scan? Enter this key" text, a 6-digit code input and a "Verify and turn on" button.

4. Danger zone: the account is locked at once and permanently deleted after 7 days, so it can still be cancelled. Change the description to "Your account is locked immediately and permanently deleted after 7 days. You can cancel during that time by signing in." Rename the "Delete forever" button to "Delete my account". Add a second state of this card: "Deletion scheduled for <date>", with a "Cancel deletion" button.

5. Connected accounts: remove the Apple row. Keep Google only.

6. Studio model picker (Create and Edit): remove the FLUX and Z-IMAGE options. Keep FIBO only.
```

## Stitch prompts: interaction states (2026-12-09)

🟢 **Applied and verified** in a read-only re-audit (2026-12-09): all 20 items are in the design. Still open: menu "Sign out" only shows a toast (not part of these prompts). They add missing states only. Keep the existing layout and components, and design the new states in the same style.

### Prompt 1: app-wide, Studio and Library

```text
On the "RenderLab — Web App" screen, add these missing interaction states. Keep every existing layout and component as it is; design the new states in the same visual style.

App-wide
1. Toasts: add an error variant (red accent, error icon) and a success variant (check icon). Use the error variant for every validation or failure message, for example "Password must be at least 15 characters".
2. Busy state: every action button that saves or sends something (Save changes, Save password, Generate, Verify and turn on, Export, Delete) shows a spinner and is disabled while working, e.g. "Saving…".
3. "Confirm it's you" dialog, used before sensitive actions: title "Confirm it's you", text "For your security, sign in again to continue." Password field + "Continue" button, or "Continue with Google". If 2-step is on, a second step asks for the 6-digit code, with a "Use a backup code instead" link. Include a wrong-password error state.
4. "Session expired" dialog: "You've been signed out. Sign in again to continue." with a "Sign in" button.

Studio (Create and Edit)
5. Failed result on the stage: an error card in place of the image, e.g. "Generation failed. The source image is larger than the 4K limit." with "Try again" and "Edit settings" buttons.
6. Input refused: an inline error under the upload slot or dropzone, e.g. "PNG, JPG or WEBP up to 4K", and an error outline on invalid width/height.
7. While a batch runs, a "Stop" button next to the progress. Text after stopping: "Stopped. 2 of 4 images were finished and kept."
8. Interrupted job: a stage state "Connection lost. Checking on your render…" with a spinner, which ends either in the finished image or in the failed card from item 5. No automatic retry.

Library
9. After confirming delete, the item shows a "Deleting…" overlay until it disappears; if deletion fails, a toast "Couldn't delete. Try again."
10. Loading placeholders (skeleton cards) for the grid while items load.
```

### Prompt 2: Account Settings

```text
On the "RenderLab — Web App" screen, Account Settings view, add these missing interaction states. Keep the layout and existing components; design the new states in the same style. The "Confirm it's you" dialog is the one added in the app-wide prompt.

1. Email change: after saving a new email, show a notice under the field: "Check both inboxes. Your email changes after you click the link we sent to <new email>." Show the old email as still active, with a "Resend" and a "Cancel change" link.
2. Change password: add a "Current password is incorrect" error state. Add a second step for when a code is required: "We sent a code to your email" with a 6-digit input and "Confirm".
3. Turning 2-step off: "Disable 2FA" opens a dialog that asks for the 6-digit code from the authenticator app (or a backup code) before turning it off.
4. Right after 2-step is turned on, show the new backup codes immediately, using the existing just-generated codes state.
5. "Generate new codes" opens a confirmation first: "Generate new backup codes? Your current codes will stop working." with Cancel / Generate. It then goes through "Confirm it's you".
6. Disconnect Google: a confirmation dialog "Disconnect Google? You'll sign in with your email and password." plus an error state "You can't disconnect Google because it's your only way to sign in. Set a password first."
7. Connect Google: a returning state with a success toast, or an error toast "Couldn't connect Google. This Google account may already be linked to another RenderLab account."
8. Export personal data: replace the single button with states: "Preparing your export… this can take up to 15 minutes" (superseded 2026-12-09: "usually ready within 24 hours", applied by Stitch prompt W) → "Your export is ready" with "Download (.zip)" and "Link expires Dec 16" → "Expired. Request a new export." Show the most recent export in this card.
9. Delete account: after "Delete my account", go through "Confirm it's you". Then the user is signed out, with the message "Your account is locked and will be deleted on <date>."
10. Locked-account screen: a full-page screen, outside the normal app, shown when signing in while deletion is pending. It shows only: "Your account is scheduled for deletion on <date>", a "Cancel deletion" button and "Sign out". Remove the "Deletion scheduled" card from the normal Account Settings page, because a locked account can't open the app.
```

## Stitch prompt: sign-in, sign-up and reset screens (2026-12-09)

🟢 **Applied and verified** in a read-only re-audit (2026-12-09): all 10 items are in the design. It covers the four Auth rows and the sign-out gap. It lists content and states only; layout and styling are Stitch's choice. Backend rules it follows: password at least 15 characters, sign-in blocked until the email is confirmed, 6-digit email codes, resend no sooner than 60 seconds, password reset signs out every device, a backup code at sign-in turns 2-step off, and messages must not reveal whether an email has an account.

```text
Add the signed-out screens to the "RenderLab — Web App" design, in the same visual style as the app. Keep every existing view as it is. These screens sit outside the app (no sidebar or app navigation).

1. Sign in: email and password, "Sign in" button, "Continue with Google", a "Forgot password?" link and a "Create an account" link. Error states: "Email or password is incorrect" and, for an unconfirmed email, "Confirm your email first" with a "Send a new code" link. Busy state on the button ("Signing in…").
2. Two-step check after sign-in (only when 2-step is on): "Enter the 6-digit code from your authenticator app", a "Verify" button, an invalid-code error, and a "Use a backup code instead" link. The backup-code version takes one code and warns: "Using a backup code turns off two-step verification. You can turn it on again in Account settings." After it succeeds, show a toast reminding the user to turn 2-step back on.
3. Create account: name, email, password and confirm password, "Create account" button, "Continue with Google", and a "Sign in instead" link. Live checks: "At least 15 characters" and "Passwords match". Busy state ("Creating account…").
4. Confirm your email: "We sent a 6-digit code to <email>". Code input, "Confirm" button, invalid or expired code error, and "Resend code" that is disabled with a countdown ("Resend in 60s"). Also a "Use a different email" link. After success, go into the app with a toast "Email confirmed".
5. Email link landing (when the user opens the link from the email instead of typing the code): a simple screen "Confirm your RenderLab email" with one "Confirm email" button (the link must not confirm by itself), then success "Email confirmed. Continue to RenderLab" or error "This link has expired or was already used" with "Send a new code".
6. Forgot password: email field and "Send reset code". Afterwards always show the same neutral message, whether or not the account exists: "If an account exists for <email>, we sent a 6-digit code." Then a code input with "Resend code" countdown.
7. Set a new password (after the code is accepted): new password and confirm, with the same live checks (at least 15 characters, matching, different from the old password). Button "Save new password". Success: "Password changed. You've been signed out on all devices." with a "Sign in" button.
8. Google sign-in return: a short "Signing you in with Google…" state, and an error state "Couldn't sign in with Google. Try again or use your email and password."
9. Sign out: choosing "Sign out" from the account menu takes the user to the Sign in screen with a small notice "You've been signed out." instead of only showing a toast.
10. The existing locked-account screen (deletion pending) and "Session expired" dialog stay as they are; signing in to a locked account goes to the locked-account screen.
```

## Owner decisions: backend-missing items (2026-12-09)

Research for grouping (summary): Leonardo and Ideogram use **Collections**, Midjourney uses **folders** plus self-filling saved searches, Freepik uses **Projects**, Adobe Firefly **Boards** are free-form canvases, Runway uses move-only **folders** ([Leonardo](https://intercom.help/leonardo-ai/en/articles/9047341-collections), [Midjourney](https://docs.midjourney.com/hc/en-us/articles/33329462451469), [Firefly](https://helpx.adobe.com/firefly/web/access-your-files/organize-your-generations.html), [Freepik](https://www.freepik.com/ai/faq/projects), [Runway](https://help.runwayml.com/hc/en-us/articles/23998498329107-How-to-organize-assets), [Ideogram](https://docs.ideogram.ai/using-ideogram/ui-overview/pages-ui/library-page)). The owner chose albums + favorites.

| Design item | Decision | Plan |
|---|---|---|
| Folders | 🔁 Replace with **albums + favorites** (one image in many albums; deleting an album keeps the images) | U3 + Stitch redesign |
| Notifications | 🟢 Keep: in-app bell + browser push | U1 |
| Storage meter | ❌ Remove from the design | Stitch prompt |
| Standalone uploads | 🟢 Keep | U2 |
| Profile photo | 🟢 Already built (A9) | Done |
| Search and sort | 🟢 Keep | U4 |
| Templates gallery | ⏸️ Keep, deferred: larger future feature | Later |
| Auto-select subject | 🟢 Keep | U6 |
| Basic edit tools (new) | 🟢 Crop, rotate, flip, resize + adjustments; Save asks copy or replace | U5 |
| Preferences | 🟢 Studio defaults + notification settings | U7 |
| Send feedback | 🟢 Stored privately + emailed to the owner | U8 |
| Documentation | 🟢 Separate docs site, new tab | U9 |

## Stitch prompt: Library albums, edit tools and settings (2026-12-09)

🟡 **Partly applied** (re-audit 2026-12-09): 1-4, 5, 7, 8 and 11 done. Missing: the "can't be undone" confirmation in 6, the Preferences page (9) and the feedback dialog (10). Item 5 never said *where* the tools go, so Stitch built a separate Library pop-up. The follow-up prompt below fixes that.

```text
On the "RenderLab — Web App" screen, make these changes. Keep everything else as it is and use the same visual style.

Library
1. Remove folders completely (new folder, rename, move, copy, folder cards and breadcrumbs). Replace them with Albums: create, rename and delete an album; "Add to album" from an image (an image can be in several albums, with checkboxes); "Remove from album". Deleting an album asks for confirmation and says "Images stay in your Library."
2. Add Favorites: a heart on each image and a "Favorites" filter next to All, Uploads and Albums.
3. Remove the "Workspace Storage 1.8 / 10 GB" meter and any storage wording.
4. Keep search, sort and the Uploads section.

Basic edit tools (no AI)
5. Opening an image for editing offers simple tools: crop (free and 1:1, 4:5, 3:2, 16:9), rotate, flip, resize, and adjustments with sliders (brightness, contrast, exposure, saturation, warmth, sharpness), plus Reset and Undo.
6. Save opens a choice: "Save as copy" (keeps the original) or "Replace original" (asks to confirm: "The original will be replaced. This can't be undone."). Show a busy state while saving.
7. Keep the existing AI tools (including "Auto-select subject") separate from these basic tools.

Notifications and settings
8. Notifications: keep the bell panel. Add a one-time prompt "Get notified when your renders finish?" with "Turn on" and "Not now", and a state for when the browser has blocked notifications ("Notifications are blocked in your browser settings").
9. Preferences page: Studio defaults (image size, number of images, output format, open the last-used app) and Notifications (on/off per event: render finished, render failed, batch stopped, export ready, account deletion reminders; and browser notifications on/off). Include a "Saved" confirmation.
10. Send feedback: a dialog with a message field (required), an optional category (Bug, Idea, Other), "Send" with busy state, and a thank-you confirmation.
11. Documentation: the menu link opens the help site in a new tab (show an external-link icon).
```

## Stitch prompt: edit tools in the Studio, Library viewer, settings (2026-12-09)

🟡 **Applied but shallow** (re-audit below). Superseded by the edit-tools prompt series A-E.

Original text, kept for the record: Content and states only; layout and styling are Stitch's choice.

```text
On the "RenderLab — Web App" screen, make these changes. Keep everything else as it is and use the same visual style.

Basic edit tools move into the Studio
1. Remove the separate "Edit Image" pop-up from the Library (the one with crop, rotate, flip, resize and adjustments) and its "Edit Image" item in the image menu.
2. Put the same basic tools inside the Studio, in both Create Image and Edit Image. They work on the image currently shown on the stage (a finished render or an uploaded source). Tools: crop (free, 1:1, 4:5, 3:2, 16:9), rotate left/right, flip horizontal/vertical, resize (width, height, aspect lock), adjustment sliders (brightness, contrast, exposure, saturation, warmth, sharpness), Undo and Reset. Keep them clearly apart from the AI controls (prompt, model, Generate, "Auto-select subject").
3. In Edit Image, the user can adjust the source image before generating.
4. Save shows "Save as copy" (keeps the original) or "Replace original". "Replace original" asks to confirm: "The original will be replaced. This can't be undone." Show a busy state while saving and a "Saved to Library" confirmation.

Library image viewer
5. Clicking an image in the Library opens a full-size viewer: previous/next, zoom, close (Esc), and a details panel (prompt, model, size, date, album names).
6. Viewer actions: Favorite, Add to album, Download, Open in Studio (opens Edit Image with this image as the source), Delete (with confirmation).
7. States: loading, image failed to load (with "Try again"), and the last image (next is disabled).

Settings still missing from the last change
8. Preferences page: Studio defaults (image size, number of images, output format, open the last-used app) and Notifications (on/off per event: render finished, render failed, batch stopped, export ready, account deletion reminders; and browser notifications on/off). Include a "Saved" confirmation.
9. Send feedback: a dialog with a message field (required), an optional category (Bug, Idea, Other), "Send" with busy state, and a thank-you confirmation.
```

## Audit: Studio edit tools and Library viewer (2026-12-09)

Read-only. The design's HTML was served locally and clicked through in a browser, and its scripts were read. Only the design is judged here; real image processing comes later in U5.

| Area | Finding | Severity |
|---|---|---|
| Crop | No crop box. A ratio button only changes the stage frame shape and centre-cuts the image. You can't drag, resize or reposition a crop area. "Free" just goes back to the original frame. | 🔴 |
| Rotate | Rotates the picture inside the frame. With a 16:9 crop, +90° leaves a tilted image in a letterbox; the frame and size don't swap. No straighten (small angles). | 🔴 |
| Resize | Width/height start at a fixed 1920 × 1440 whatever the image is. The lock assumes 4:3. Typing a number changes nothing on screen, and crop/rotate don't update it. | 🔴 |
| Edit Image panel | The "Adjust" panel in Edit Image is a copy with **no code behind it**. Nothing on it works. | 🔴 |
| Adjustments | Preview only (CSS filters). Sharpness is extra contrast, exposure is extra brightness, warmth is sepia. Values have no per-slider reset. | 🟠 |
| History | Undo only, no Redo, no shortcuts. Edits are not tied to an image: switching images keeps the old settings. No unsaved-changes warning. | 🟠 |
| Save | Copy / replace choice and the "can't be undone" confirmation exist ✅. The saved item only stores display filters, and the result size isn't shown. | 🟡 |
| Viewer: zoom | Zoom scales from the centre only; dragging does nothing, so corners can't be inspected. No fit / 100% toggle, no zoom-at-cursor. The image opens small, with lots of empty space. | 🔴 |
| Viewer: details | Uploads show a made-up prompt ("Uploaded source reference"). No seed, steps, negative prompt or source image; no copy prompt. | 🟠 |
| Viewer: actions | Delete closes the viewer even if you cancel. Download is a toast only, with no format. No "reuse settings", no compare-with-source for edits, no rotation shown for edited items. | 🟠 |
| Masking | Brush, eraser, lasso, rectangle, magic wand, auto-subject, invert, feather and opacity exist ✅. But the mask is drawn at screen size and is **wiped when the stage resizes** (opening the Adjust panel does that). No subtract mode for shapes, no wand tolerance, no brush hardness, no grow/shrink, and feather is a display blur only. | 🔴 |
| Layers | None. | ⚪ proposal |

Research references: [Photoshop selections for Generative Fill](https://helpx.adobe.com/photoshop/desktop/make-selections/refine-modify-selections/use-selections-for-generative-editing.html), [Krea edit](https://www.krea.ai/docs/features/edit), [Leonardo canvas editor](https://intercom.help/leonardo-ai/en/articles/8947028-edit-images-with-the-canvas-editor), [Layer.ai canvas](https://help.layer.ai/en/articles/11057272-introduction-to-the-canvas), [Lightroom web geometry](https://helpx.adobe.com/lightroom/web/edit-photos/crop-and-rotate/adjust-image-geometry.html).

## Audit: Web App vs Design System (2026-12-09)

The Design System was rebuilt from the live screen (DESIGN.md: dark glass, one cyan accent, 12px controls, 16px cards, Inter 10-14px in tools). Then the whole screen and its code were checked against it, token by token. Read-only; nothing changed in Stitch.

**Overall: 🟢 the screen follows its own style well.** About 95% of colours, corners and text sizes are on the system. The differences cluster in a few places:

| # | Where | Divergence | Fix |
|---|---|---|---|
| 1 | Home: In progress, Product ideas, Relighting looks, Start from a template, Continue with, Recent work | An older style: solid grey cards (#15171D, #1A1C22, #1D1B29), grey borders (#3A3D47), grey text (#C4C5CD, #9CA3AF), titles at 17-19px | Use glass cards, white/15 borders, #f5f5f7/#bbc9cd/#8e96a4 text, 13-14px titles |
| 2 | Studio model and aspect-ratio dropdowns (Create and Edit) | Menu colour #11151E/95 instead of the menu glass rgba(20,22,27,0.94) | Use the menu glass |
| 3 | Library viewer stage | Solid #090c12 instead of the glass/near-black backdrop | Use the overlay backdrop |
| 4 | Edit Image reference slot labels | 8px text, below the 10px minimum | 10px |
| 5 | Save choice buttons, Generate buttons, album menus | 6px corners (rounded-md) instead of 12px | 12px |
| 6 | Status colours | Red, amber and green come from default Tailwind shades with varying strength; the Design System has no success or warning colour | Add success (#34d399) and warning (#fcd34d) to the Design System; use one strength each for text, fill (/15) and border (/35) |
| ✅ | Google sign-in buttons (#131314, #8E918F, #E3E3E3) | Off-palette on purpose: Google's own dark button rules | Keep |
| ✅ | Keyboard-key chips and skeleton text lines at 4px | Small elements; 12px would look wrong | Keep, and note it in the Design System |

**Stitch API note:** the new Design System exists in the project (it shows as "DESIGN.md" on the canvas), but the API still lists no Design System and refuses writes. So item 6 (adding success and warning) has to be added in the Stitch website or through a screen edit.

**Fix prompt F (style consistency)** goes first, before A-E, so the new tools are built on a consistent base:

```text
On the "RenderLab — Web App" screen, make the Home view and a few controls match the rest of the app's style. Change colours, corners and text sizes only; keep every layout, text, image and behaviour the same.

1. Home sections "In progress", "Product ideas", "Relighting looks", "Start from a template", "Continue with" and "Recent work": use the same dark frosted glass cards as the Featured apps cards (rgba(16,20,29,0.75), strong blur, 1px white/15 border, white/30 on hover). Text colours: titles #F5F5F7, secondary #BBC9CD, meta #8E96A4. Card titles 13-14px semibold, not 17-19px.
2. The model and aspect-ratio dropdown menus in Create Image and Edit Image: use the same menu glass as the account menu (rgba(20,22,27,0.94), blur 20px, white/12 border).
3. Library image viewer: the image area uses the near-black overlay backdrop instead of a solid colour.
4. Edit Image reference slot labels: 10px instead of 8px.
5. Save-choice buttons, Generate buttons and album menu items: 12px corners.
6. Status colours everywhere: errors #F87171 (text), red at 15% fill and 35% border; warnings #FCD34D with amber at 15% fill and 35% border; success #34D399.
```

## Stitch prompt series A-E: edit tools, viewer, masking, layers (2026-12-09)

I run these myself, **one at a time**, in the original Stitch project through Stitch's v2 API, and re-audit after each, which stops Stitch drifting. Prompt F: 🟢 applied 2026-12-09 with no lost images, IDs or scripts; small leftovers (two Home title sizes, one corner, red shades) go in a short F3.

| # | Prompt | Status |
|---|---|---|
| A | Crop, rotate, straighten, resize | 🟢 Applied + verified 2026-12-09 (with fixes A2-A4) |
| B | Adjustments, history, saving; wire Edit Image | 🟢 Applied + verified 2026-12-09 |
| C | Library viewer | ⏸️ Ready; waiting for Stitch's daily limit to reset |
| D | Masking | ⚪ Waiting for C |
| E | Layers (U10) | ⚪ Approved 2026-12-09, waiting for D |

### Prompt A: crop, rotate, straighten, resize

```text
On the "RenderLab — Web App" screen, improve the Studio's Basic Edit tools (the "Adjust" panel) in Create Image. Keep everything else as it is and use the same visual style. Change only the crop, rotate and resize behaviour.

1. Crop mode: choosing Crop shows a crop box on top of the image with 8 drag handles (corners and edges), a rule-of-thirds grid while dragging, and a dimmed area outside the box. Drag inside the box to move it. The whole image stays visible while cropping.
2. Ratio choices: Original, Free, 1:1, 4:5, 3:2, 16:9, plus a button to swap portrait/landscape. Picking a ratio resizes the box to the largest box of that ratio, centred; the user can still move it. Free lets each handle move on its own.
3. "Apply" and "Cancel" buttons for crop mode, and Enter/Esc do the same. After Apply, the stage shows only the cropped image.
4. Straighten: a slider from -45° to +45° (0 in the middle, double-click resets). The image turns and the crop box shrinks automatically so no empty corners show.
5. Rotate -90°/+90° turns the whole image: the frame and the width/height swap. Flip horizontal/vertical mirrors the image.
6. Resize shows the image's real size (for example 2560 × 1600) and updates after crop and rotate. The lock keeps the current crop's proportions. Typing a value shows the new output size under the fields ("Output: 1280 × 800 px"). If the size is larger than the image, show a warning: "Larger than the original; the image may look soft."
7. Show the current output size near the Save button at all times.
```

### Prompt B: adjustments, history, saving, Edit Image

```text
On the "RenderLab — Web App" screen, continue improving the Studio's Basic Edit ("Adjust") panel. Keep everything else as it is, including the crop changes just made.

1. Each adjustment slider (brightness, contrast, exposure, saturation, warmth, sharpness) shows its value, resets on double-click, and has a small reset icon when changed. Add "Highlights", "Shadows" and "Vignette" sliders.
2. A "Before/after" button and holding the "\" key show the original while held.
3. Undo and Redo buttons with Ctrl+Z and Ctrl+Shift+Z. A "Reset all" asks for confirmation when there are changes.
4. Edits belong to the image on the stage. Switching to another image while there are unsaved edits asks: "Discard your edits?" with "Discard" and "Keep editing".
5. Leaving the Studio with unsaved edits asks the same.
6. Save keeps the "Save as copy" / "Replace original" choice and the "can't be undone" confirmation. The dialog also shows the result size and format, and a busy state, then "Saved to Library" with a "View" link.
7. The same panel works in Edit Image, on the source image: the same tools, same states, same history. Add a third save option there: "Use as source" (applies the edits to the source image for the next generation, without saving to the Library).
8. Opening or closing the panel must never clear a mask the user has drawn.
```

### Prompt C: Library viewer

```text
On the "RenderLab — Web App" screen, improve the Library image viewer. Keep everything else as it is.

1. The image opens fitted to the available space (as large as possible). A "Fit" / "100%" toggle, zoom in/out, mouse-wheel zoom centred on the cursor, double-click to toggle Fit/100%, and drag to pan when zoomed in (cursor changes to a hand).
2. A strip of small thumbnails of the current Library view; the current one is highlighted; click to jump. Previous/next and left/right arrow keys stay.
3. The details panel can be hidden with a button and the "I" key. Details: prompt with a "Copy" button, negative prompt, model, seed, steps, size, aspect ratio, created date, albums as chips. For edited images: "Edited from" with a small thumbnail that opens the original. For uploads: show "Uploaded" and the file name instead of a prompt.
4. Actions: Open in Studio, "Reuse settings" (opens Create Image with the same prompt and settings), Favorite, Add to album, Download (choose PNG, JPG or WebP), Delete.
5. For edited images, a "Compare with original" slider.
6. Delete asks for confirmation inside the viewer. Confirming moves to the next image (or closes if none are left); cancelling keeps the viewer open.
7. Keyboard: Esc closes, F favorites, Delete asks to delete, +/- zoom, 0 fits. On touch: swipe for previous/next and pinch to zoom.
8. States: a blurred thumbnail while the full image loads, "Couldn't load image" with "Try again", and the first/last image with previous/next disabled.
```

### Prompt D: masking

```text
On the "RenderLab — Web App" screen, improve the masking tools in Edit Image. Keep the current tools (brush, eraser, lasso, rectangle, magic wand, auto-select subject, invert, feather, opacity, pan) and the rest of the screen as they are.

1. Add/Subtract mode for every tool: a toggle in the mask toolbar; holding Alt subtracts temporarily. The cursor shows + or -.
2. Brush: size, hardness and a round cursor preview showing the size. "[" and "]" change the size.
3. Add an ellipse tool next to rectangle. Holding Shift keeps a perfect circle/square.
4. Magic wand: a tolerance slider and a "Contiguous" on/off switch.
5. Auto-select: "Subject" and "Background" choices, with a busy state ("Finding subject…") and a "No subject found" message.
6. Refine: Grow/Shrink (in pixels) and Feather. Feather changes the mask edge itself, and the preview shows the soft edge.
7. View options: colour overlay, mask only (black and white), or hidden; and an overlay colour choice.
8. The mask belongs to the image, not the screen: it stays in place when zooming, panning, resizing the window or opening any panel, and it follows crop, rotate and flip.
9. A small "Mask covers 24% of the image" label, and an empty-mask state on Generate: "Paint the area to change, or use Auto-select."
```

### Prompt E: layers (needs the owner's OK)

```text
On the "RenderLab — Web App" screen, add a Layers panel to Edit Image. Keep everything else as it is.

1. The source image is the bottom layer ("Background", locked by default).
2. Every generated edit arrives as a new layer above, with its mask attached, so the user can hide it, lower its opacity or delete it without losing the original.
3. Each layer: thumbnail, name (double-click to rename), show/hide eye, lock, opacity slider, and a menu with Duplicate, Merge down, Delete.
4. Drag to reorder layers. The selected layer is highlighted.
5. "Add image layer" from an upload or from the Library. A selected image layer can be moved, resized (corner handles, Shift keeps proportions) and rotated on the stage.
6. Each layer can have its own mask; painting a mask with a layer selected masks that layer.
7. Save flattens the visible layers into one image, with the copy/replace choice. Show "Layers are not saved; the result is one flat image." in the save dialog.
8. States: one layer only (panel shows "Generate an edit to add layers"), a hidden selected layer ("This layer is hidden"), and the undo history covering layer changes.
```
