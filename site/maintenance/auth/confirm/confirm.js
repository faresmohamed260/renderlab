// RenderLab email-link confirmation. No libraries, no storage: tokens stay in memory only.
// Nothing is verified until the user clicks Confirm, so mail scanners that open links cannot use them.
"use strict";
(() => {
  const AUTH = "https://rashyleshocuvpgcooxy.supabase.co/auth/v1";
  const KEY = "sb_publishable_Erz_UUs49DgHHDkFoXfztA_m6CbHTqw"; // public by design
  const TYPES = {
    signup: ["Confirm your email", "Click Confirm to finish creating your RenderLab account."],
    email: ["Confirm your email", "Click Confirm to verify your email address."],
    invite: ["Accept invitation", "Click Confirm to accept your RenderLab invitation."],
    magiclink: ["Confirm sign-in", "Click Confirm to verify this sign-in link."],
    email_change: ["Confirm email change", "Click Confirm to change the email address on your RenderLab account."],
    recovery: ["Reset your password", "Click Confirm, then choose a new password."],
  };
  const $ = (id) => document.getElementById(id);
  const say = (title, text) => { $("title").textContent = title; $("text").textContent = text; };
  const fail = (text) => { $("err").textContent = text; };
  const q = new URLSearchParams(location.search);
  const tokenHash = q.get("token_hash") || "";
  const type = q.get("type") || "";
  history.replaceState(null, "", location.pathname); // drop the token from the address bar and history
  const call = (path, init, bearer) => fetch(AUTH + path, {
    ...init, cache: "no-store", credentials: "omit", referrerPolicy: "no-referrer",
    headers: { apikey: KEY, "Content-Type": "application/json", ...(bearer ? { Authorization: "Bearer " + bearer } : {}) },
  });
  const dropSession = (token, scope) => call("/logout?scope=" + scope, { method: "POST" }, token).catch(() => {});

  if (!TYPES[type] || !/^[A-Za-z0-9_-]{10,200}$/.test(tokenHash)) {
    say("Link not valid", "This link is incomplete or not a RenderLab link. Request a new email from RenderLab.");
    return;
  }
  say(...TYPES[type]);
  const go = $("go"); go.hidden = false;

  go.addEventListener("click", async () => {
    go.disabled = true; go.textContent = "Confirming…"; fail("");
    let res, body = {};
    try {
      res = await call("/verify", { method: "POST", body: JSON.stringify({ type, token_hash: tokenHash }) });
      body = await res.json().catch(() => ({}));
    } catch {
      go.disabled = false; go.textContent = "Try again";
      fail("Couldn't reach RenderLab. Check your connection and try again.");
      return;
    }
    go.hidden = true;
    if (!res.ok) {
      say("Link expired", "This link has expired or was already used. Request a new email from RenderLab.");
      return;
    }
    const token = body.access_token;
    if (!token) {
      // Secure email change: the other address must confirm too.
      say("One more step", "Done for this address. Also click the link we sent to your other email address to finish the change.");
      return;
    }
    if (type !== "recovery") {
      await dropSession(token, "local"); // this page does not keep anyone signed in
      say(type === "email_change" ? "Email changed" : "Email confirmed",
          type === "email_change" ? "Your RenderLab email address has been changed. You can close this tab."
                                  : "Your email is confirmed. You can close this tab.");
      return;
    }
    say("Choose a new password", "Enter your new password below.");
    const form = $("pw"); form.hidden = false; $("p1").focus();
    form.addEventListener("submit", async (e) => {
      e.preventDefault(); fail("");
      const p1 = $("p1").value, p2 = $("p2").value;
      if (p1.length < 15) return fail("Use at least 15 characters.");
      if (p1 !== p2) return fail("The two passwords don't match.");
      const save = $("save"); save.disabled = true; save.textContent = "Saving…";
      try {
        const r = await call("/user", { method: "PUT", body: JSON.stringify({ password: p1 }) }, token);
        if (!r.ok) {
          const b = await r.json().catch(() => ({}));
          save.disabled = false; save.textContent = "Save new password";
          const code = b.error_code || b.code || "";
          return fail(code === "same_password" ? "Choose a password you haven't used for this account."
                    : code === "weak_password" ? "That password is too weak. Try a longer one."
                    : code === "insufficient_aal" ? "Your account uses 2-step verification. Sign in to RenderLab to change your password."
                    : "Couldn't save the password. Request a new reset email and try again.");
        }
      } catch {
        save.disabled = false; save.textContent = "Save new password";
        return fail("Couldn't reach RenderLab. Check your connection and try again.");
      }
      $("p1").value = $("p2").value = "";
      await dropSession(token, "global");
      form.hidden = true;
      say("Password changed", "Your password has been changed and you've been signed out everywhere. You can close this tab.");
    });
  }, { once: false });
})();
