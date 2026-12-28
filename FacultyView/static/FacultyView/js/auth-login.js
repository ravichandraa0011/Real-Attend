(function () {
  const pw = document.querySelector("[data-pw-input]") || document.getElementById("id_password") || document.getElementById("p");
  const btn = document.getElementById("pwToggle");
  const caps = document.getElementById("capsHint") || document.getElementById("caps");
  btn?.addEventListener("click", () => {
    if (!pw) return;
    const showing = pw.type === "text";
    pw.type = showing ? "password" : "text";
    btn.setAttribute("aria-label", showing ? "Show password" : "Hide password");
    btn.setAttribute("title", showing ? "Show password" : "Hide password");
    pw.focus();
  });
  function checkCaps(e) {
    if (!caps || !e.getModifierState) return;
    caps.style.display = e.getModifierState("CapsLock") ? "inline" : "none";
  }
  pw?.addEventListener("keydown", checkCaps);
  pw?.addEventListener("keyup", checkCaps);

  const form = document.getElementById("stuLoginForm");
  form?.addEventListener("submit", () => {
    const b = document.getElementById("stuLoginBtn");
    if (b) { b.disabled = true; b.textContent = "Signing in…"; }
  });
})();
