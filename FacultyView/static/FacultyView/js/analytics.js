const m = document.getElementById("noteModal");
document.querySelectorAll("[data-log-roll]").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.getElementById("noteRollLbl").textContent = btn.dataset.logRoll;
    document.getElementById("noteRollInput").value = btn.dataset.logRoll;
    m?.classList.add("open");
  });
});
["closeNoteModal", "cancelNoteModal"].forEach((id) => {
  document.getElementById(id)?.addEventListener("click", () => m?.classList.remove("open"));
});
m?.addEventListener("click", (e) => { if (e.target === m) m.classList.remove("open"); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") m?.classList.remove("open"); });
