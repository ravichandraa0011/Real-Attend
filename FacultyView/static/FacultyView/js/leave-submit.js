(function () {
  const CAT_HELP = {
    medical: "Illness or hospital visit. Attach a doctor's note or prescription (PDF, JPG, or PNG, max 5 MB).",
    od_event: "Representing the university in hackathons, workshops, seminars, or placements. Mention the event name below.",
    od_sports: "Official inter-college or university sports tournament participation. Attach coordinator approval if available.",
    personal: "Family emergency or personal reason. Add brief context so your coordinator can follow up.",
  };

  function bindLeaveForm() {
    const cat = document.getElementById("category");
    const catDesc = document.getElementById("catDesc");
    const doc = document.getElementById("supporting_document");
    const docLabel = document.getElementById("docLabel");
    const hint = document.getElementById("fileHint");
    const form = document.getElementById("leaveForm");
    if (!form) return;

    const syncReq = () => {
      if (!cat || !doc) return;
      const isMed = cat.value === "medical";
      doc.required = isMed;
      if (docLabel) docLabel.textContent = isMed ? "Supporting Document (required for Medical)" : "Supporting Document (optional)";
      if (catDesc) catDesc.textContent = CAT_HELP[cat.value] || "Add clear details so faculty can review your request quickly.";
    };
    cat?.addEventListener("change", syncReq);
    syncReq();

    doc?.addEventListener("change", () => {
      const f = doc.files?.[0];
      if (!f) { if (hint) hint.textContent = ""; return; }
      const mb = f.size / (1024 * 1024);
      if (hint) {
        hint.textContent = mb > 5 ? `File is ${mb.toFixed(1)} MB — max allowed is 5 MB.` : `Ready to upload: ${f.name} (${mb.toFixed(2)} MB)`;
        hint.style.color = mb > 5 ? "var(--err-ink)" : "var(--muted)";
      }
    });

    form.addEventListener("submit", (e) => {
      const b = document.getElementById("leaveSubmitBtn");
      const prog = document.getElementById("uploadProgress");
      const fill = document.getElementById("uploadProgressFill");
      const lbl = document.getElementById("uploadProgressLbl");
      if (doc?.files?.length && window.XMLHttpRequest) {
        e.preventDefault();
        b.disabled = true; b.textContent = "Uploading…";
        if (prog) prog.style.display = "block";
        const xhr = new XMLHttpRequest();
        xhr.open("POST", window.location.href, true);
        xhr.upload.addEventListener("progress", (ev) => {
          if (ev.lengthComputable && fill && lbl) {
            const pct = Math.min(100, Math.round((ev.loaded / ev.total) * 100));
            fill.style.width = `${pct}%`;
            lbl.textContent = `Uploading document… ${pct}%`;
          }
        });
        xhr.addEventListener("load", () => {
          if (xhr.status >= 200 && xhr.status < 400) {
            const docObj = new DOMParser().parseFromString(xhr.responseText, "text/html");
            const nextMain = docObj.querySelector("main");
            const curMain = document.querySelector("main");
            if (nextMain && curMain) {
              curMain.innerHTML = nextMain.innerHTML;
              bindLeaveForm(); // Re-bind listeners if server returned validation errors
            } else {
              window.location.reload();
            }
          } else {
            b.disabled = false; b.textContent = "Submit Request for Approval";
            if (lbl) lbl.textContent = "Upload failed. Check the file and try again.";
          }
        });
        xhr.addEventListener("error", () => {
          b.disabled = false; b.textContent = "Submit Request for Approval";
          if (lbl) lbl.textContent = "Network error while uploading. Please try again.";
        });
        xhr.send(new FormData(e.target));
      } else if (b) {
        b.disabled = true; b.textContent = "Submitting…";
      }
    });
  }

  bindLeaveForm();
})();
