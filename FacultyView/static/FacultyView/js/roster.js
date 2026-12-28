document.getElementById("openImportModal")?.addEventListener("click", () => document.getElementById("importModal").classList.add("open"));
document.getElementById("openStudentModal")?.addEventListener("click", () => document.getElementById("studentModal").classList.add("open"));
document.getElementById("openCourseModal")?.addEventListener("click", () => document.getElementById("courseModal").classList.add("open"));
document.querySelectorAll("[data-edit-student]").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.getElementById("editRollLabel").textContent = btn.dataset.roll;
    document.getElementById("editRollInput").value = btn.dataset.roll;
    document.getElementById("editFname").value = btn.dataset.fname;
    document.getElementById("editLname").value = btn.dataset.lname;
    document.getElementById("editEmail").value = btn.dataset.email;
    document.getElementById("editBranch").value = btn.dataset.branch;
    document.getElementById("editYear").value = btn.dataset.year;
    document.getElementById("editSection").value = btn.dataset.section;
    document.getElementById("editStudentModal").classList.add("open");
  });
});
document.querySelectorAll("[data-close]").forEach((btn) => {
  btn.addEventListener("click", () => document.getElementById(btn.dataset.close).classList.remove("open"));
});
document.querySelectorAll(".modal-backdrop:not(#cmdPaletteModal)").forEach((m) => {
  m.addEventListener("click", (e) => { if (e.target === m) m.classList.remove("open"); });
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    document.querySelectorAll(".modal-backdrop.open:not(#cmdPaletteModal)").forEach((m) => m.classList.remove("open"));
  }
});
document.getElementById("studentSearch")?.addEventListener("input", (e) => {
  const q = e.target.value.trim().toLowerCase();
  let shown = 0;
  document.querySelectorAll("#studentsTable tbody tr[data-search]").forEach((tr) => {
    const ok = tr.dataset.search.includes(q);
    tr.style.display = ok ? "" : "none";
    if (ok) shown++;
  });
  let emptyRow = document.getElementById("rosterNoMatchRow");
  if (!shown && q) {
    if (!emptyRow) {
      emptyRow = document.createElement("tr");
      emptyRow.id = "rosterNoMatchRow";
      const td = document.createElement("td");
      td.colSpan = 6;
      td.style.cssText = "text-align:center; padding:32px; color:var(--su-muted);";
      td.textContent = `No students match "${q}".`;
      emptyRow.appendChild(td);
      document.querySelector("#studentsTable tbody").appendChild(emptyRow);
    } else {
      emptyRow.querySelector("td").textContent = `No students match "${q}".`;
      emptyRow.style.display = "";
    }
  } else if (emptyRow) {
    emptyRow.style.display = "none";
  }
});
