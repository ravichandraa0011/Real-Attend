(function () {
  const rawEl = document.getElementById("initialStateJson");
  const INITIAL_STATE = rawEl ? JSON.parse(rawEl.textContent) : null;
  let state = INITIAL_STATE;
  let activeFilter = "all";
  let searchQuery = "";
  let lastQrToken = state ? state.qr_token : null;
  let lastStateEtag = null;
  let localCountdown = state ? state.seconds_remaining : 0;
  let localExpirySec = state ? Number(state.seconds_until_expiry || 0) : 0;

  function formatMmSs(totalSec) {
    const s = Math.max(0, Math.floor(Number(totalSec) || 0));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const rem = s % 60;
    const pad = (n) => String(n).padStart(2, "0");
    return h > 0 ? `${h}:${pad(m)}:${pad(rem)} left` : `${pad(m)}:${pad(rem)} left`;
  }

  function renderExpiryCountdown() {
    const el = document.getElementById("sessionTimeLeft");
    if (!el || !state) return;
    el.textContent = state.is_active ? formatMmSs(localExpirySec) : "Session closed";
  }

  function renderArrivalCurve(curve) {
    const svg = document.getElementById("arrivalSvg");
    const meta = document.getElementById("arrivalMeta");
    if (!svg) return;
    const pts = Array.isArray(curve) ? curve : [];
    const total = pts.reduce((acc, p) => acc + (Number(p.count) || 0), 0);
    if (meta) {
      meta.textContent = pts.length ? `${total} across ${pts.length} min` : "Waiting for arrivals";
    }
    svg.innerHTML = "";
    const ns = "http://www.w3.org/2000/svg";
    if (!pts.length) {
      const line = document.createElementNS(ns, "line");
      line.setAttribute("x1", "0");
      line.setAttribute("y1", "46");
      line.setAttribute("x2", "240");
      line.setAttribute("y2", "46");
      line.setAttribute("stroke", "currentColor");
      line.setAttribute("stroke-opacity", "0.22");
      line.setAttribute("stroke-dasharray", "4 4");
      svg.appendChild(line);
      return;
    }
    const maxC = Math.max(1, ...pts.map((p) => Number(p.count) || 0));
    const coords = pts.map((p, i) => {
      const x = pts.length === 1 ? 120 : (i / (pts.length - 1)) * 232 + 4;
      const y = 48 - ((Number(p.count) || 0) / maxC) * 40;
      return [x, y];
    });
    const lineD = coords.map((c, i) => `${i === 0 ? "M" : "L"}${c[0].toFixed(1)},${c[1].toFixed(1)}`).join(" ");
    const areaD = `${lineD} L${coords[coords.length - 1][0].toFixed(1)},52 L${coords[0][0].toFixed(1)},52 Z`;
    const area = document.createElementNS(ns, "path");
    area.setAttribute("d", areaD);
    area.setAttribute("class", "arrival-area");
    const path = document.createElementNS(ns, "path");
    path.setAttribute("d", lineD);
    path.setAttribute("class", "arrival-line");
    svg.appendChild(area);
    svg.appendChild(path);
  }

  function renderFlagsCard() {
    const card = document.getElementById("flagsReviewCard");
    const list = document.getElementById("flagsReviewList");
    const cnt = document.getElementById("flagsReviewCount");
    if (!card || !list || !state) return;
    const flagged = (state.roster || []).filter((r) => r.status === "pending" || r.is_flagged);
    if (cnt) cnt.textContent = String(flagged.length);
    if (!flagged.length) {
      card.hidden = true;
      list.innerHTML = "";
      return;
    }
    card.hidden = false;
    list.innerHTML = flagged.map((r) => `
      <div class="flags-review-row">
        <div class="flags-review-meta">
          <strong><span class="mono">${escapeHtml(r.roll)}</span> — ${escapeHtml(r.name)}</strong>
          <span class="text-xs text-muted">${escapeHtml(r.flag_reason || "Flagged for manual review")}${r.marked_at ? " • " + escapeHtml(r.marked_at) : ""}</span>
        </div>
        <div class="flags-review-actions">
          <button type="button" class="btn btn-success-soft btn-sm" data-card-confirm="${escapeHtml(r.roll)}">Confirm</button>
          <button type="button" class="btn btn-danger-outline btn-sm" data-card-reject="${escapeHtml(r.roll)}">Reject</button>
        </div>
      </div>
    `).join("");
    list.querySelectorAll("[data-card-confirm]").forEach((btn) => {
      btn.addEventListener("click", () => openConfirmFlagModal(btn.dataset.cardConfirm));
    });
    list.querySelectorAll("[data-card-reject]").forEach((btn) => {
      btn.addEventListener("click", () => openRejectFlagModal(btn.dataset.cardReject));
    });
  }

  const CIRCUMFERENCE = 56.55;
  const prevRowMap = new Map();
  const activeFlashes = new Map();
  let hasInitialSnapshot = false;

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function renderRoomGrid(presentCount, totalEligible) {
    const grid = document.getElementById("dashRoomGrid");
    const countEl = document.getElementById("dashRoomCount");
    if (!grid) return;
    const total = Math.max(0, Number(totalEligible) || 0);
    const filled = Math.max(0, Math.min(total, Number(presentCount) || 0));
    if (countEl) countEl.textContent = `${filled}/${total}`;
    grid.setAttribute("aria-label", `${filled} of ${total} seats filled (anonymous)`);

    const prevFilled = Number(grid.dataset.filledCount || -1);
    const prevTotal = Number(grid.dataset.totalCount || -1);
    if (prevTotal !== total) {
      grid.innerHTML = Array.from({ length: total }, (_, i) =>
        `<span class="room-cell" data-filled="${i < filled ? "true" : "false"}" aria-hidden="true"></span>`
      ).join("");
    } else {
      const cells = grid.children;
      for (let i = 0; i < cells.length; i++) {
        const shouldFill = i < filled;
        const wasFill = cells[i].getAttribute("data-filled") === "true";
        if (shouldFill !== wasFill) {
          cells[i].setAttribute("data-filled", shouldFill ? "true" : "false");
          if (shouldFill && prevFilled >= 0 && !window.SU.reducedMotion()) {
            cells[i].classList.remove("just-filled");
            void cells[i].offsetWidth;
            cells[i].classList.add("just-filled");
          }
        }
      }
    }
    grid.dataset.filledCount = String(filled);
    grid.dataset.totalCount = String(total);
  }

  function renderTimer() {
    if (!state) return;
    const label = document.getElementById("timerLabel");
    const arc = document.getElementById("timerArc");
    if (!label || !arc) return;

    if (!state.is_active) {
      label.textContent = "Session closed";
      arc.style.strokeDashoffset = CIRCUMFERENCE;
      return;
    }
    if (state.rotate_interval_sec === 0) {
      label.textContent = "Static QR";
      arc.style.strokeDashoffset = 0;
      return;
    }
    label.textContent = `Refreshes in ${Math.max(0, localCountdown)}s`;
    const ratio = Math.max(0, Math.min(1, localCountdown / state.rotate_interval_sec));
    arc.style.strokeDashoffset = CIRCUMFERENCE * (1 - ratio);
  }

  function renderPinKeycaps(code) {
    const el = document.getElementById("pinDigits");
    if (!el || !code) return;
    el.setAttribute("aria-label", `Classroom PIN ${code}`);
    el.innerHTML = String(code).split("").map((d) => `<span class="pin-key">${escapeHtml(d)}</span>`).join("");
  }

  function avatarChipHtml(name) {
    const parts = String(name || "?").trim().split(/\s+/);
    const initials = ((parts[0]?.[0] || "") + (parts[1]?.[0] || parts[0]?.[1] || "")).toUpperCase();
    let sum = 0;
    for (let i = 0; i < String(name || "").length; i++) sum += name.charCodeAt(i);
    return `<span class="avatar-chip av-${sum % 5}" aria-hidden="true">${escapeHtml(initials)}</span>`;
  }

  function statusBadgeHtml(kind, text, titleAttr = "") {
    const icons = {
      present: `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M3 8.5l3.2 3.2L13 4.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
      late: `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="8" cy="8" r="6"/><path d="M8 4.8V8l2.2 1.4" stroke-linecap="round"/></svg>`,
      flagged: `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M8 2.2L14 13H2L8 2.2z" stroke-linejoin="round"/><path d="M8 6.5v3M8 11.2h.01" stroke-linecap="round"/></svg>`,
      excused: `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="2.5" y="3" width="11" height="10.5" rx="1.8"/><path d="M5.5 1.8v2.4M10.5 1.8v2.4M2.5 6.5h11" stroke-linecap="round"/></svg>`,
      neutral: `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="8" cy="8" r="5.5"/></svg>`,
    };
    const t = titleAttr ? ` title="${escapeHtml(titleAttr)}"` : "";
    return `<span class="status-badge sb-${kind}"${t}>${icons[kind] || icons.neutral}<span>${escapeHtml(text)}</span></span>`;
  }

  function renderRoster() {
    const tbody = document.getElementById("rosterBody");
    if (!tbody || !state) return;

    const cAll = document.getElementById("countAll");
    const cPre = document.getElementById("countPresent");
    const cAbs = document.getElementById("countAbsent");
    const cFlg = document.getElementById("countFlagged");
    if (cAll) cAll.textContent = state.roster.length;
    if (cPre) cPre.textContent = state.present_count;
    if (cAbs) cAbs.textContent = state.absent_count;
    if (cFlg) cFlg.textContent = state.flagged_count;

    const q = searchQuery.trim().toLowerCase();
    const filtered = state.roster.filter((row) => {
      if (activeFilter === "present" && !row.present) return false;
      if (activeFilter === "absent" && row.present) return false;
      if (activeFilter === "flagged" && !row.is_flagged) return false;
      if (q && !row.roll.toLowerCase().includes(q) && !row.name.toLowerCase().includes(q)) return false;
      return true;
    });

    if (!filtered.length) {
      tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding:38px 24px; color:var(--su-muted);">No students match the current filter. Try clearing the search box.</td></tr>`;
      return;
    }

    tbody.innerHTML = filtered.map((row) => {
      let statusBadge = statusBadgeHtml("neutral", "Absent");
      if (row.status === "pending") {
        statusBadge = statusBadgeHtml("late", "Pending");
      } else if (row.present) {
        statusBadge = row.status === "late"
          ? statusBadgeHtml("late", "Late")
          : row.status === "excused"
            ? statusBadgeHtml("excused", "OD/Leave")
            : statusBadgeHtml("present", "Present");
      }
      if (row.is_flagged) {
        statusBadge += ` ` + statusBadgeHtml("flagged", "Needs Review", row.flag_reason);
      }

      const methodBadge = row.method
        ? `<span class="tag-subtle">${row.method === "qr" ? "QR" : "Manual"}</span>`
        : `<span class="student-meta">—</span>`;

      const confirmBtn = row.status === "pending"
        ? `<button type="button" class="btn btn-success-soft btn-sm" data-confirm-roll="${escapeHtml(row.roll)}" style="margin-right:4px; padding:4px 9px; font-size:11.5px;">Confirm</button><button type="button" class="btn btn-danger-outline btn-sm" data-reject-roll="${escapeHtml(row.roll)}" style="margin-right:4px; padding:4px 9px; font-size:11.5px;">Reject</button>`
        : "";
      const photoBtn = (row.has_photo || row.has_selfie)
        ? `<button type="button" class="btn btn-outline btn-sm" data-photo-roll="${escapeHtml(row.roll)}" title="Compare reference & check-in photo" style="margin-right:4px; padding:4px 9px; font-size:11.5px;">Photo</button>`
        : "";

      const flash = activeFlashes.get(row.roll);
      const flashCls = flash && flash.expires > Date.now() ? flash.cls : "";
      if (flash && flash.expires <= Date.now()) activeFlashes.delete(row.roll);

      return `
        <tr data-roll="${escapeHtml(row.roll)}" class="${row.is_flagged ? "row-flagged" : ""} ${flashCls}">
          <td class="mono" style="font-weight:700; color:var(--su-navy);">${escapeHtml(row.roll)}</td>
          <td>
            <div style="display:flex; align-items:center; gap:10px;">
              ${avatarChipHtml(row.name)}
              <div>
                <div class="student-name-cell">${escapeHtml(row.name)}</div>
                <div class="student-meta">${escapeHtml(row.branch)} &bull; Year ${row.year}${escapeHtml(row.section)}${row.flag_reason ? " &bull; " + escapeHtml(row.flag_reason) : ""}</div>
              </div>
            </div>
          </td>
          <td>${statusBadge}</td>
          <td class="mono student-meta">${row.marked_at ? escapeHtml(row.marked_at) : "—"}</td>
          <td>${methodBadge}</td>
          <td style="text-align:right; white-space:nowrap;">
            ${photoBtn}
            ${confirmBtn}
            <button type="button" class="btn btn-outline btn-sm" data-late-roll="${escapeHtml(row.roll)}" title="Mark as Late" style="margin-right:4px; padding:4px 9px; font-size:11.5px;">Late</button>
            <button type="button" class="toggle-btn ${row.present ? "is-present" : ""}" data-toggle-roll="${escapeHtml(row.roll)}">${row.present ? "Marked" : "Mark Present"}</button>
          </td>
        </tr>
      `;
    }).join("");

    tbody.querySelectorAll("[data-toggle-roll]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const isPresent = btn.classList.contains("is-present");
        setStudentStatus(btn.dataset.toggleRoll, isPresent ? "absent" : "present", isPresent ? "Manual removal via console" : "Marked present in class");
      });
    });
    tbody.querySelectorAll("[data-late-roll]").forEach((btn) => {
      btn.addEventListener("click", () => setStudentStatus(btn.dataset.lateRoll, "late", "Arrived late to class"));
    });
    tbody.querySelectorAll("[data-confirm-roll]").forEach((btn) => {
      btn.addEventListener("click", () => openConfirmFlagModal(btn.dataset.confirmRoll));
    });
    tbody.querySelectorAll("[data-reject-roll]").forEach((btn) => {
      btn.addEventListener("click", () => openRejectFlagModal(btn.dataset.rejectRoll));
    });
    tbody.querySelectorAll("[data-photo-roll]").forEach((btn) => {
      btn.addEventListener("click", () => openPhotoCompare(btn.dataset.photoRoll));
    });
  }

  function applyState(nextState) {
    const wasActive = state ? state.is_active : true;
    const now = Date.now();
    const qrArrivals = [];
    if (hasInitialSnapshot && nextState.roster) {
      nextState.roster.forEach((row) => {
        const prev = prevRowMap.get(row.roll);
        if (!prev?.is_flagged && row.is_flagged) {
          activeFlashes.set(row.roll, { cls: "row-flash-flagged", expires: now + 2600 });
        } else if ((!prev?.present || prev.marked_at !== row.marked_at) && row.present && row.method === "qr") {
          activeFlashes.set(row.roll, { cls: "row-flash-qr", expires: now + 2600 });
          qrArrivals.push(row);
        }
      });
    }
    hasInitialSnapshot = true;
    prevRowMap.clear();
    (nextState.roster || []).forEach((r) => prevRowMap.set(r.roll, {
      present: r.present, is_flagged: r.is_flagged, marked_at: r.marked_at,
    }));
    if (qrArrivals.length === 1) window.SU.toast(`${qrArrivals[0].name} checked in via QR`, "success");
    else if (qrArrivals.length > 1) window.SU.toast(`${qrArrivals.length} students checked in via QR`, "success");

    state = nextState;
    localCountdown = state.seconds_remaining;
    localExpirySec = Number(state.seconds_until_expiry || 0);
    if (wasActive && !state.is_active) {
      window.SU.toast("Session has closed or expired.");
    }

    const hasRoster = Number(state.total_eligible) > 0;
    const pctDecimals = Number.isInteger(Number(state.percentage)) ? 0 : 1;
    window.SU.tweenNumber(document.getElementById("kpiPresent"), Number(state.present_count));
    document.getElementById("kpiPresentMeta").textContent = hasRoster
      ? `of ${state.total_eligible} enrolled students`
      : "No roster enrolled";
    window.SU.tweenNumber(document.getElementById("kpiAbsent"), Number(state.absent_count));
    const pctEl = document.getElementById("kpiPct");
    const progress = document.getElementById("kpiProgress");
    if (!hasRoster) {
      if (pctEl) pctEl.textContent = "—";
      if (progress) {
        progress.style.width = "0%";
        progress.className = "progress-fill";
      }
    } else {
      window.SU.tweenNumber(pctEl, Number(state.percentage), { decimals: pctDecimals, suffix: "%" });
      if (progress) {
        progress.style.width = `${state.percentage}%`;
        progress.className = "progress-fill" + (state.percentage < 60 ? " danger" : state.percentage < 75 ? " warning" : "");
      }
    }

    const flaggedEl = document.getElementById("kpiFlagged");
    window.SU.tweenNumber(flaggedEl, Number(state.flagged_count));
    flaggedEl.className = "kpi-value" + (state.flagged_count > 0 ? " danger" : "");

    const topPill = document.getElementById("topbarStatusPill");
    const topText = document.getElementById("topbarStatusText");
    if (topPill && topText) {
      topPill.classList.toggle("ended", !state.is_active);
      topText.textContent = state.is_active ? "Live Session" : "Session Closed";
    }

    const lifeBtn = document.getElementById("sessionLifecycleBtn");
    if (lifeBtn) {
      lifeBtn.textContent = state.is_active ? "End Session" : "Reopen";
      lifeBtn.className = "btn btn-sm " + (state.is_active ? "btn-danger-outline" : "btn-success-soft");
    }
    const ringShell = document.getElementById("dashQrViewfinder");
    if (ringShell) ringShell.classList.toggle("is-closed", !state.is_active);
    const closedOverlay = document.getElementById("qrClosedOverlay");
    if (closedOverlay) closedOverlay.hidden = Boolean(state.is_active);
    const pinBox = document.getElementById("pinBox");
    if (pinBox) pinBox.hidden = !state.is_active;

    const rotBtn = document.getElementById("rotateQrBtn");
    if (rotBtn) rotBtn.disabled = !state.is_active;

    const extBtn = document.getElementById("extendSessionBtn");
    if (extBtn) extBtn.disabled = !state.is_active;

    const regenPinBtn = document.getElementById("regenPinBtn");
    if (regenPinBtn) regenPinBtn.disabled = !state.is_active;
    if (state.pin_code) renderPinKeycaps(state.pin_code);

    const urlEl = document.getElementById("checkinUrlText");
    const previewEl = document.getElementById("openStudentPreview");
    if (urlEl) urlEl.textContent = state.checkin_url;
    if (previewEl) previewEl.href = `/checkin/${encodeURIComponent(state.qr_token)}/`;

    const clearFlagsBtn = document.getElementById("clearFlagsBtn");
    if (clearFlagsBtn) clearFlagsBtn.style.display = state.flagged_count > 0 ? "flex" : "none";

    if (state.qr_token !== lastQrToken) {
      lastQrToken = state.qr_token;
      const qrImg = document.getElementById("qrImage");
      if (qrImg) {
        const nextSrc = `/api/sessions/${state.session_id}/qr/?t=${encodeURIComponent(state.qr_token)}`;
        const preload = new Image();
        preload.onload = () => {
          if (lastQrToken === state.qr_token) qrImg.src = nextSrc;
        };
        preload.src = nextSrc;
      }
    }

    renderTimer();
    renderExpiryCountdown();
    renderRoomGrid(state.present_count, state.total_eligible);
    renderArrivalCurve(state.arrival_curve);
    renderFlagsCard();
    renderRoster();
  }

  let consecutivePollErrors = 0;
  async function pollState() {
    if (!state || document.hidden) return;
    const errBanner = document.getElementById("rosterErrorBanner");
    try {
      const headers = lastStateEtag ? { "If-None-Match": lastStateEtag } : {};
      const res = await fetch(`/api/sessions/${state.session_id}/state/`, { cache: "no-cache", headers });
      if (res.status === 304) {
        consecutivePollErrors = 0;
        if (errBanner) errBanner.hidden = true;
        return;
      }
      if (!res.ok) throw new Error("poll failed");
      consecutivePollErrors = 0;
      if (errBanner) errBanner.hidden = true;
      const etag = res.headers.get("ETag");
      if (etag) lastStateEtag = etag;
      const next = await res.json();
      applyState(next);
    } catch (_) {
      consecutivePollErrors += 1;
      if (errBanner && consecutivePollErrors >= 2) errBanner.hidden = false;
    }
  }

  async function toggleStudent(roll, btn) {
    const wasPresent = btn?.classList.contains("is-present");
    if (btn) {
      btn.classList.toggle("is-present", !wasPresent);
      btn.textContent = !wasPresent ? "Marked" : "Mark Present";
    }
    try {
      const res = await fetch(`/api/sessions/${state.session_id}/toggle/`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": window.SU.getCookie("csrftoken") },
        body: JSON.stringify({ roll }),
      });
      if (!res.ok) throw new Error();
      const data = await res.json();
      if (data.ok) {
        applyState(data.state);
        window.SU.toast(data.action === "marked" ? `Marked ${roll} present` : `Removed ${roll}`, "success");
      } else {
        throw new Error(data.error || "Update failed");
      }
    } catch (_) {
      renderRoster();
      window.SU.toast("Could not update student status.", "error");
    }
  }

  async function setStudentStatus(roll, status, reason = "") {
    try {
      const payload = reason ? { roll, status, reason } : { roll, status };
      const res = await fetch(`/api/sessions/${state.session_id}/toggle/`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": window.SU.getCookie("csrftoken") },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (data.ok) {
        applyState(data.state);
        window.SU.toast(status === "reject_flag" ? `Rejected flagged check-in for ${roll}` : `Marked ${roll} as ${status}`);
      } else {
        window.SU.toast(data.error || "Could not update student status.", "error");
      }
    } catch (_) {
      window.SU.toast("Could not update student status.", "error");
    }
  }

  document.getElementById("rosterSearch")?.addEventListener("input", (e) => {
    searchQuery = e.target.value;
    renderRoster();
  });

  document.querySelectorAll(".filter-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      document.querySelectorAll(".filter-pill").forEach((p) => {
        p.classList.remove("active");
        p.setAttribute("aria-pressed", "false");
      });
      pill.classList.add("active");
      pill.setAttribute("aria-pressed", "true");
      activeFilter = pill.dataset.filter;
      renderRoster();
    });
  });

  const bulkMenuBtn = document.getElementById("bulkMenuBtn");
  const bulkOverflowMenu = document.getElementById("bulkOverflowMenu");
  const bulkConfirmModal = document.getElementById("bulkConfirmModal");
  const bulkConfirmTitle = document.getElementById("bulkConfirmTitle");
  const bulkConfirmDesc = document.getElementById("bulkConfirmDesc");
  const bulkReasonWrap = document.getElementById("bulkReasonWrap");
  const bulkReasonInput = document.getElementById("bulkReasonInput");
  const submitBulkBtn = document.getElementById("submitBulkConfirmModal");
  let pendingBulkAction = null;

  bulkMenuBtn?.addEventListener("click", (e) => {
    e.stopPropagation();
    const isOpen = bulkOverflowMenu?.classList.toggle("open");
    bulkMenuBtn.setAttribute("aria-expanded", String(Boolean(isOpen)));
  });
  document.addEventListener("click", (e) => {
    if (!e.target.closest(".overflow-wrap")) {
      bulkOverflowMenu?.classList.remove("open");
      bulkMenuBtn?.setAttribute("aria-expanded", "false");
    }
  });

  function closeBulkModal() {
    bulkConfirmModal?.classList.remove("open");
    pendingBulkAction = null;
  }
  document.getElementById("closeBulkConfirmModal")?.addEventListener("click", closeBulkModal);
  document.getElementById("cancelBulkConfirmModal")?.addEventListener("click", closeBulkModal);
  bulkConfirmModal?.addEventListener("click", (e) => { if (e.target === bulkConfirmModal) closeBulkModal(); });

  const BULK_COPY = {
    mark_all_present: { title: "Mark All Present?", desc: "This marks every enrolled student in this session as present.", btn: "Mark All Present", danger: false, needsReason: false },
    clear_flags: { title: "Clear Needs-Review Flags?", desc: "All pending review flags on this session will be resolved and recorded in the audit log.", btn: "Clear Flags", danger: false, needsReason: true },
    clear_all: { title: "Reset Session Marks?", desc: "This clears all attendance marks for this session. You will have 10 seconds to undo.", btn: "Reset Marks", danger: true, needsReason: false },
  };

  document.querySelectorAll("[data-bulk]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const action = btn.dataset.bulk;
      const meta = BULK_COPY[action];
      if (!meta) return;
      bulkOverflowMenu?.classList.remove("open");
      bulkMenuBtn?.setAttribute("aria-expanded", "false");
      pendingBulkAction = action;
      bulkConfirmTitle.textContent = meta.title;
      bulkConfirmDesc.textContent = meta.desc;
      submitBulkBtn.textContent = meta.btn;
      submitBulkBtn.className = "btn " + (meta.danger ? "btn-danger-outline" : "btn-primary");
      bulkReasonWrap.style.display = meta.needsReason ? "block" : "none";
      bulkReasonInput.value = "";
      bulkConfirmModal?.classList.add("open");
      if (meta.needsReason) bulkReasonInput.focus();
      else submitBulkBtn.focus();
    });
  });

  submitBulkBtn?.addEventListener("click", async () => {
    const action = pendingBulkAction;
    if (!action || !state) return;
    const reason = bulkReasonInput.value.trim();
    if (action === "clear_flags" && !reason) {
      window.SU.toast("Please enter a reason to resolve flags.", "error");
      bulkReasonInput.focus();
      return;
    }
    const prevSnapshot = (state.roster || []).map((r) => ({ roll: r.roll, present: r.present, status: r.status }));
    closeBulkModal();

    const res = await fetch(`/api/sessions/${state.session_id}/bulk/`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": window.SU.getCookie("csrftoken") },
      body: JSON.stringify({ action, reason }),
    });
    const data = await res.json();
    if (!data.ok) {
      window.SU.toast(data.error || "Action failed.", "error");
      return;
    }
    applyState(data.state);

    if (action === "mark_all_present" || action === "clear_all") {
      const restore = async () => {
        const changed = prevSnapshot.filter((p) => {
          const cur = (state.roster || []).find((r) => r.roll === p.roll);
          return cur && cur.present !== p.present;
        });
        for (const item of changed) {
          await fetch(`/api/sessions/${state.session_id}/toggle/`, {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-CSRFToken": window.SU.getCookie("csrftoken") },
            body: JSON.stringify({ roll: item.roll, status: item.present ? (item.status || "present") : "absent", reason: "Undo bulk action" }),
          });
        }
        await pollState();
        window.SU.toast("Previous attendance marks restored.", "success");
      };
      window.SU.toast(
        action === "mark_all_present" ? "Marked all students present." : "Session marks cleared.",
        "default",
        { duration: 10000, actionLabel: "Undo", onAction: restore }
      );
    } else {
      window.SU.toast("Review flags cleared and logged.", "success");
    }
  });

  document.getElementById("rotateQrBtn")?.addEventListener("click", (e) => {
    window.SU.withLoading(e.currentTarget, async () => {
      try {
        const res = await fetch(`/api/sessions/${state.session_id}/rotate/`, {
          method: "POST",
          headers: { "X-CSRFToken": window.SU.getCookie("csrftoken") },
        });
        if (!res.ok) throw new Error();
        const data = await res.json();
        if (data.ok) {
          applyState(data.state);
          window.SU.toast("QR refreshed.", "success");
        }
      } catch (_) { window.SU.toast("Could not refresh QR.", "error"); }
    });
  });

  document.getElementById("regenPinBtn")?.addEventListener("click", (e) => {
    window.SU.withLoading(e.currentTarget, async () => {
      try {
        const res = await fetch(`/api/sessions/${state.session_id}/pin/regenerate/`, {
          method: "POST",
          headers: { "X-CSRFToken": window.SU.getCookie("csrftoken") },
        });
        if (!res.ok) throw new Error();
        const data = await res.json();
        if (data.ok) {
          applyState(data.state);
          window.SU.toast(`New classroom PIN: ${data.state.pin_code}`, "success");
        }
      } catch (_) { window.SU.toast("Could not regenerate PIN.", "error"); }
    });
  });

  document.getElementById("cloneSessionBtn")?.addEventListener("click", (e) => {
    if (!state) return;
    window.SU.withLoading(e.currentTarget, async () => {
      try {
        const res = await fetch(`/api/sessions/${state.session_id}/clone/`, {
          method: "POST",
          headers: { "X-CSRFToken": window.SU.getCookie("csrftoken") },
        });
        const data = await res.json();
        if (data.ok) window.location.href = `/?session=${encodeURIComponent(data.state.session_id)}`;
        else window.SU.toast(data.error || "Could not clone session.", "error");
      } catch (_) { window.SU.toast("Could not clone session.", "error"); }
    });
  });

  document.getElementById("extendSessionBtn")?.addEventListener("click", (e) => {
    window.SU.withLoading(e.currentTarget, async () => {
      try {
        const res = await fetch(`/api/sessions/${state.session_id}/extend/`, {
          method: "POST",
          headers: { "X-CSRFToken": window.SU.getCookie("csrftoken") },
        });
        if (!res.ok) throw new Error();
        const data = await res.json();
        if (data.ok) {
          applyState(data.state);
          window.SU.toast("Session extended by 15 minutes.", "success");
        }
      } catch (_) { window.SU.toast("Could not extend session.", "error"); }
    });
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      document.getElementById("newSessionModal")?.classList.remove("open");
      document.getElementById("bulkConfirmModal")?.classList.remove("open");
      closeRejectFlagModal();
      bulkOverflowMenu?.classList.remove("open");
      bulkMenuBtn?.setAttribute("aria-expanded", "false");
      return;
    }
    const tag = (e.target.tagName || "").toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select" || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "/") {
      e.preventDefault();
      document.getElementById("rosterSearch")?.focus();
    } else if (e.key === "r" || e.key === "R") {
      document.getElementById("rotateQrBtn")?.click();
    } else if (e.key === "p" || e.key === "P") {
      if (state) window.location.href = `/projector/${state.session_id}/`;
    } else if (e.key === "n" || e.key === "N") {
      document.getElementById("openNewSessionModal")?.click();
    }
  });

  // Reject Flagged Check-In Modal
  const rejectModal = document.getElementById("rejectFlagModal");
  const rejectForm = document.getElementById("rejectFlagForm");
  const rejectInput = document.getElementById("rejectFlagReason");
  const rejectDesc = document.getElementById("rejectFlagDesc");
  let pendingRejectRoll = null;

  function openRejectFlagModal(roll) {
    pendingRejectRoll = roll;
    if (rejectDesc) rejectDesc.textContent = `Reject the flagged pending check-in for ${roll}. This action and reason are permanently recorded in the Audit Log.`;
    if (rejectInput) rejectInput.value = "";
    rejectModal?.classList.add("open");
    setTimeout(() => rejectInput?.focus(), 60);
  }
  function closeRejectFlagModal() {
    rejectModal?.classList.remove("open");
    pendingRejectRoll = null;
  }
  document.getElementById("closeRejectFlagModal")?.addEventListener("click", closeRejectFlagModal);
  document.getElementById("cancelRejectFlagModal")?.addEventListener("click", closeRejectFlagModal);
  rejectModal?.addEventListener("click", (e) => { if (e.target === rejectModal) closeRejectFlagModal(); });
  rejectForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const reason = (rejectInput?.value || "").trim();
    if (!reason || !pendingRejectRoll) {
      window.SU.toast("Please enter a reason to reject this flagged check-in.", "error");
      rejectInput?.focus();
      return;
    }
    const roll = pendingRejectRoll;
    closeRejectFlagModal();
    await setStudentStatus(roll, "reject_flag", reason);
  });

  // Confirm Flagged Check-In Modal (requires reason -> AuditLog)
  const confirmModal = document.getElementById("confirmFlagModal");
  const confirmForm = document.getElementById("confirmFlagForm");
  const confirmInput = document.getElementById("confirmFlagReason");
  const confirmDesc = document.getElementById("confirmFlagDesc");
  let pendingConfirmRoll = null;
  function openConfirmFlagModal(roll) {
    pendingConfirmRoll = roll;
    if (confirmDesc) {
      confirmDesc.textContent = `Confirming ${roll} counts them as Present and saves your reason permanently in the Audit Log.`;
    }
    if (confirmInput) confirmInput.value = "";
    confirmModal?.classList.add("open");
    setTimeout(() => confirmInput?.focus(), 60);
  }
  const closeConfirmFlagModal = () => {
    pendingConfirmRoll = null;
    confirmModal?.classList.remove("open");
  };
  document.getElementById("closeConfirmFlagModal")?.addEventListener("click", closeConfirmFlagModal);
  document.getElementById("cancelConfirmFlagModal")?.addEventListener("click", closeConfirmFlagModal);
  confirmModal?.addEventListener("click", (e) => { if (e.target === confirmModal) closeConfirmFlagModal(); });
  confirmForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const reason = (confirmInput?.value || "").trim();
    if (!reason || !pendingConfirmRoll) {
      window.SU.toast("Please enter a reason to confirm this flagged check-in.", "error");
      confirmInput?.focus();
      return;
    }
    const roll = pendingConfirmRoll;
    closeConfirmFlagModal();
    await setStudentStatus(roll, "confirm", reason);
  });

  // Photo Verification Compare Modal
  const photoModal = document.getElementById("photoCompareModal");
  function openPhotoCompare(roll) {
    const row = (state?.roster || []).find((r) => r.roll === roll);
    if (!row || !photoModal) return;
    const title = document.getElementById("photoCompareTitle");
    const refImg = document.getElementById("compareRefImg");
    const refEmpty = document.getElementById("compareRefEmpty");
    const liveImg = document.getElementById("compareLiveImg");
    const liveEmpty = document.getElementById("compareLiveEmpty");
    const meta = document.getElementById("compareMeta");
    if (title) title.textContent = `${row.roll} — ${row.name}`;
    if (row.photo_url) { refImg.src = row.photo_url; refImg.hidden = false; refEmpty.hidden = true; }
    else { refImg.hidden = true; refEmpty.hidden = false; }
    if (row.selfie_url) { liveImg.src = row.selfie_url; liveImg.hidden = false; liveEmpty.hidden = true; }
    else { liveImg.hidden = true; liveEmpty.hidden = false; }
    if (meta) meta.textContent = `Status: ${row.status.toUpperCase()}${row.marked_at ? " • Marked at " + row.marked_at : ""}${row.flag_reason ? " • " + row.flag_reason : ""}`;
    photoModal.classList.add("open");
  }
  document.getElementById("closePhotoCompareModal")?.addEventListener("click", () => photoModal?.classList.remove("open"));
  photoModal?.addEventListener("click", (e) => { if (e.target === photoModal) photoModal.classList.remove("open"); });

  // Demo Simulator Actions (DEBUG / superuser only)
  document.querySelectorAll("[data-simulate]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      bulkOverflowMenu?.classList.remove("open");
      bulkMenuBtn?.setAttribute("aria-expanded", "false");
      if (!state) return;
      const mode = btn.dataset.simulate;
      try {
        const res = await fetch(`/api/sessions/${state.session_id}/simulate/`, {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-CSRFToken": window.SU.getCookie("csrftoken") },
          body: JSON.stringify({ mode }),
        });
        const data = await res.json();
        if (data.ok) {
          applyState(data.state);
          window.SU.toast(
            mode === "proxy"
              ? `Simulated proxy alert: ${data.simulated_roll} (pending review)`
              : `Simulated QR check-in: ${data.simulated_name} (${data.simulated_roll})`,
            mode === "proxy" ? "default" : "success"
          );
        } else {
          window.SU.toast(data.error || "Simulation failed.", "error");
        }
      } catch (_) {
        window.SU.toast("Could not run simulator.", "error");
      }
    });
  });

  // Reopen Session Modal (API requires a reason on same calendar day)
  const reopenModal = document.getElementById("reopenSessionModal");
  const reopenForm = document.getElementById("reopenSessionForm");
  const reopenInput = document.getElementById("reopenReasonInput");
  const closeReopenModal = () => reopenModal?.classList.remove("open");
  document.getElementById("closeReopenModal")?.addEventListener("click", closeReopenModal);
  document.getElementById("cancelReopenModal")?.addEventListener("click", closeReopenModal);
  reopenModal?.addEventListener("click", (e) => { if (e.target === reopenModal) closeReopenModal(); });

  reopenForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const reason = (reopenInput?.value || "").trim();
    if (!reason) return;
    try {
      const res = await fetch(`/api/sessions/${state.session_id}/reopen/`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": window.SU.getCookie("csrftoken") },
        body: JSON.stringify({ reason }),
      });
      const data = await res.json();
      if (data.ok) {
        closeReopenModal();
        reopenInput.value = "";
        applyState(data.state);
        window.SU.toast("Session reopened and logged.", "success");
      } else {
        window.SU.toast(data.error || "Could not reopen session.", "error");
      }
    } catch (_) {
      window.SU.toast("Could not reopen session.", "error");
    }
  });

  document.getElementById("sessionLifecycleBtn")?.addEventListener("click", async () => {
    if (!state.is_active) {
      reopenModal?.classList.add("open");
      setTimeout(() => reopenInput?.focus(), 60);
      return;
    }
    if (!confirm("End this attendance session? Students will no longer be able to scan in.")) return;
    const res = await fetch(`/api/sessions/${state.session_id}/end/`, {
      method: "POST",
      headers: { "X-CSRFToken": window.SU.getCookie("csrftoken") },
    });
    const data = await res.json();
    if (data.ok) {
      applyState(data.state);
      window.SU.toast("Session closed.");
    } else {
      window.SU.toast(data.error || "Could not close session.", "error");
    }
  });

  document.getElementById("copyUrlBtn")?.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(state.checkin_url);
      window.SU.toast("Check-in link copied.");
    } catch (_) {
      window.SU.toast("Copy failed — select the link manually.", "error");
    }
  });

  document.getElementById("sessionSwitcher")?.addEventListener("change", (e) => {
    window.location.href = `/?session=${encodeURIComponent(e.target.value)}`;
  });

  const modal = document.getElementById("newSessionModal");
  const openModal = () => modal?.classList.add("open");
  const closeModal = () => modal?.classList.remove("open");
  document.getElementById("openNewSessionModal")?.addEventListener("click", openModal);
  document.getElementById("closeNewSessionModal")?.addEventListener("click", closeModal);
  document.getElementById("cancelNewSessionModal")?.addEventListener("click", closeModal);
  modal?.addEventListener("click", (e) => { if (e.target === modal) closeModal(); });

  document.getElementById("enableGeoCheck")?.addEventListener("change", (e) => {
    document.getElementById("geoFields").style.display = e.target.checked ? "flex" : "none";
  });

  document.getElementById("captureGpsBtn")?.addEventListener("click", () => {
    if (!navigator.geolocation) {
      window.SU.toast("GPS not supported in this browser.", "error");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        document.getElementById("geoLat").value = pos.coords.latitude.toFixed(6);
        document.getElementById("geoLon").value = pos.coords.longitude.toFixed(6);
        window.SU.toast(`Captured classroom GPS (±${Math.round(pos.coords.accuracy)}m)`);
      },
      () => window.SU.toast("Could not capture GPS location. Enter coordinates manually.", "error"),
      { enableHighAccuracy: true, timeout: 8000 }
    );
  });

  document.getElementById("newSessionForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.target;
    const payload = {
      course_id: form.course_id.value,
      room: form.room.value,
      rotate_interval_sec: Number(form.rotate_interval_sec.value),
      duration_minutes: Number(form.duration_minutes.value),
      notes: form.notes.value,
      require_pin: form.require_pin.checked,
      block_duplicate_device: form.block_duplicate_device.checked,
      require_selfie: Boolean(form.require_selfie?.checked),
      enable_geofence: form.enable_geofence.checked,
      enforce_geofence: form.enforce_geofence.checked,
      latitude: form.latitude.value,
      longitude: form.longitude.value,
      geofence_radius_m: Number(form.geofence_radius_m.value),
    };
    const res = await fetch("/api/sessions/start/", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": window.SU.getCookie("csrftoken") },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (data.ok) {
      window.location.href = `/?session=${encodeURIComponent(data.state.session_id)}`;
    } else {
      window.SU.toast(data.error || "Could not start session.", "error");
    }
  });

  if (state) {
    applyState(state);
    setInterval(() => {
      if (state.is_active && state.rotate_interval_sec > 0 && localCountdown > 0) {
        localCountdown -= 1;
        renderTimer();
      }
      if (state.is_active && localExpirySec > 0) {
        localExpirySec -= 1;
        renderExpiryCountdown();
      }
    }, 1000);
    setInterval(pollState, 2500);
  }
})();
