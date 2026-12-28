document.querySelectorAll("[data-copy-msg]").forEach((btn) => {
  btn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(btn.dataset.copyMsg);
      const orig = btn.textContent;
      btn.textContent = "Copied!";
      window.SU.toast("Warning message copied for SMS / WhatsApp.", "success");
      setTimeout(() => { btn.textContent = orig; }, 1600);
    } catch (_) {
      window.SU.toast("Copy failed.", "error");
    }
  });
});

const alertModal = document.getElementById("sendAlertModal");
document.querySelectorAll("[data-confirm-email]").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.getElementById("alertRollInput").value = btn.dataset.roll;
    document.getElementById("alertMsgInput").value = btn.dataset.msg;
    document.getElementById("alertNameLbl").textContent = `${btn.dataset.name} (${btn.dataset.roll})`;
    document.getElementById("alertEmailLbl").textContent = btn.dataset.email || "no email";
    document.getElementById("alertMsgPreview").textContent = btn.dataset.msg;
    alertModal?.classList.add("open");
  });
});
["closeSendAlertModal", "cancelSendAlertModal"].forEach((id) => {
  document.getElementById(id)?.addEventListener("click", () => alertModal?.classList.remove("open"));
});
alertModal?.addEventListener("click", (e) => { if (e.target === alertModal) alertModal.classList.remove("open"); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") alertModal?.classList.remove("open"); });
