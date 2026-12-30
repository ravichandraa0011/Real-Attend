(function () {
  const rawEl = document.getElementById("projectorStateJson");
  if (!rawEl) return;
  let state = JSON.parse(rawEl.textContent);
  let prevPresent = state.present_count;
  let lastToken = state.qr_version || state.qr_token || "";
  const shortAddress = state.short_address || "Open /scan/ in browser";
  let countdown = state.seconds_remaining;
  let chimeEnabled = false;
  const RING_CIRC = 251.33;

  function playChime() {
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(660, ctx.currentTime);
      osc.frequency.exponentialRampToValueAtTime(880, ctx.currentTime + 0.08);
      gain.gain.setValueAtTime(0.08, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.25);
      osc.connect(gain).connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.26);
    } catch (_) {}
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function renderPin(code) {
    const pinEl = document.getElementById("projPin");
    if (!pinEl || !code) return;
    pinEl.setAttribute("aria-label", `Classroom PIN ${code}`);
    pinEl.innerHTML = String(code).split("").map((d) => `<span class="pin-tile">${escapeHtml(d)}</span>`).join("");
  }

  function renderRoomGrid(presentCount, totalEligible) {
    const grid = document.getElementById("projRoomGrid");
    const countEl = document.getElementById("projGridCount");
    if (!grid) return;
    const total = Math.max(0, Number(totalEligible) || 0);
    const filled = Math.max(0, Math.min(total, Number(presentCount) || 0));
    if (countEl) countEl.textContent = `${filled} of ${total} seats`;
    grid.setAttribute("aria-label", `${filled} of ${total} seats filled (anonymous)`);

    const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const prevTotal = Number(grid.dataset.totalCount || -1);
    const prevFilled = Number(grid.dataset.filledCount || -1);
    if (prevTotal !== total) {
      grid.innerHTML = Array.from({ length: total }, (_, i) =>
        `<span class="proj-cell" data-filled="${i < filled ? "true" : "false"}" aria-hidden="true"></span>`
      ).join("");
    } else {
      const cells = grid.children;
      for (let i = 0; i < cells.length; i++) {
        const shouldFill = i < filled;
        const wasFill = cells[i].getAttribute("data-filled") === "true";
        if (shouldFill !== wasFill) {
          cells[i].setAttribute("data-filled", shouldFill ? "true" : "false");
          if (shouldFill && prevFilled >= 0 && !reduced) {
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

  function render() {
    document.getElementById("projPresent").textContent = `${state.present_count}/${state.total_eligible}`;
    const hasRoster = Number(state.total_eligible) > 0;
    document.getElementById("projPct").textContent = hasRoster ? `${state.percentage}%` : "—";
    const urlEl = document.getElementById("projUrl");
    if (urlEl) urlEl.textContent = shortAddress;
    const ring = document.getElementById("projRing");
    if (ring) {
      const ratio = hasRoster ? Math.max(0, Math.min(1, (state.percentage || 0) / 100)) : 0;
      ring.style.strokeDashoffset = RING_CIRC * (1 - ratio);
    }
    const pinBanner = document.getElementById("projPinBanner");
    if (pinBanner) pinBanner.hidden = !state.is_active;
    if (state.is_active && state.pin_code) renderPin(state.pin_code);

    const bar = document.getElementById("projBar");
    const timer = document.getElementById("projTimer");
    const liveText = document.getElementById("projLiveText");
    if (liveText) liveText.textContent = state.is_active ? "Live Session" : "Session Closed";

    if (!state.is_active) {
      bar.style.transform = "scaleX(0)";
      timer.textContent = "Session closed";
    } else if (state.rotate_interval_sec === 0) {
      bar.style.transform = "scaleX(1)";
      timer.textContent = "Static QR";
    } else {
      const ratio = Math.max(0, Math.min(1, countdown / state.rotate_interval_sec));
      bar.style.transform = `scaleX(${ratio})`;
      timer.textContent = `QR refreshes in ${Math.max(0, countdown)}s`;
    }

    renderRoomGrid(state.present_count, state.total_eligible);

    const nextVer = state.qr_token || state.qr_version || "";
    if (nextVer && nextVer !== lastToken) {
      lastToken = nextVer;
      const img = document.getElementById("projQr");
      const nextSrc = `/api/sessions/${state.session_id}/qr/?v=${encodeURIComponent(nextVer)}`;
      const preload = new Image();
      preload.onload = () => {
        if (lastToken === nextVer) img.src = nextSrc;
      };
      preload.src = nextSrc;
    }
  }

  async function poll() {
    if (document.hidden) return;
    const liveText = document.getElementById("projLiveText");
    try {
      const res = await fetch(`/api/sessions/${state.session_id}/state/`, { cache: "no-store" });
      if (!res.ok) throw new Error();
      const next = await res.json();
      if (chimeEnabled && next.present_count > prevPresent) playChime();
      prevPresent = next.present_count;
      state = next;
      countdown = next.seconds_remaining;
      render();
    } catch (_) {
      if (liveText) liveText.textContent = "Reconnecting…";
    }
  }

  function toggleChime() {
    const btn = document.getElementById("chimeToggle");
    chimeEnabled = !chimeEnabled;
    btn.textContent = `Sound: ${chimeEnabled ? "On" : "Off"}`;
    btn.classList.toggle("active", chimeEnabled);
    if (chimeEnabled) playChime();
  }
  function toggleFullscreen() {
    if (!document.fullscreenElement) document.documentElement.requestFullscreen?.();
    else document.exitFullscreen?.();
  }

  document.getElementById("chimeToggle")?.addEventListener("click", toggleChime);
  document.getElementById("fullscreenBtn")?.addEventListener("click", toggleFullscreen);

  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "Escape" && !document.fullscreenElement) {
      window.location.href = `/?session=${encodeURIComponent(state.session_id)}`;
    } else if (e.key.toLowerCase() === "f") {
      toggleFullscreen();
    } else if (e.key.toLowerCase() === "s") {
      toggleChime();
    }
  });

  render();
  setInterval(() => {
    if (state.is_active && state.rotate_interval_sec > 0 && countdown > 0) {
      countdown -= 1;
      render();
    }
  }, 1000);
  setInterval(poll, 2000);
})();
