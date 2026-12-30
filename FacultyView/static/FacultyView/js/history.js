(function () {
  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  const trendEl = document.getElementById("historyTrendJson");
  let TREND = [];
  if (trendEl) {
    try { TREND = JSON.parse(trendEl.textContent || "[]"); } catch (_) { TREND = []; }
  }
  const svg = document.getElementById("svgTrendChart");
  const THRESHOLD = Number(svg?.dataset.threshold || 75);
  const chart = document.getElementById("trendChart");

  if (chart) {
    if (!TREND.length) {
      chart.innerHTML = `<div style="margin:auto; color:var(--su-muted);">No session data yet.</div>`;
    } else {
      chart.innerHTML = TREND.map((pt) => `
        <div class="bar-col" title="${escapeHtml(pt.label)} on ${escapeHtml(pt.date)}: ${pt.present}/${pt.eligible} (${pt.percentage}%)">
          <div class="bar-pct">${pt.percentage}%</div>
          <div class="bar-track">
            <div class="bar-fill ${pt.percentage < THRESHOLD ? "gold" : ""}" style="height: ${Math.max(4, Math.min(100, pt.percentage))}%"></div>
          </div>
          <div class="bar-label">${escapeHtml(pt.label)}</div>
          <div class="bar-date">${escapeHtml(pt.date)}</div>
        </div>
      `).join("");
    }
  }

  const tip = document.getElementById("trendTooltip");
  if (svg) {
    if (!TREND.length) {
      svg.innerHTML = `<text x="440" y="130" text-anchor="middle" fill="#94A3B8" font-size="14">No session data yet.</text>`;
    } else {
      const W = 880, H = 250, PL = 46, PR = 28, PT = 26, PB = 42;
      const plotW = W - PL - PR, plotH = H - PT - PB;
      const xOf = (i) => TREND.length === 1 ? PL + plotW / 2 : PL + (i * plotW) / (TREND.length - 1);
      const yOf = (v) => PT + plotH - (Math.max(0, Math.min(100, v)) / 100) * plotH;
      const pts = TREND.map((d, i) => ({ x: xOf(i), y: yOf(d.percentage), d }));

      let lineD = `M ${pts[0].x.toFixed(1)} ${pts[0].y.toFixed(1)}`;
      for (let i = 1; i < pts.length; i++) {
        const prev = pts[i - 1], cur = pts[i];
        const cx = ((prev.x + cur.x) / 2).toFixed(1);
        lineD += ` C ${cx} ${prev.y.toFixed(1)}, ${cx} ${cur.y.toFixed(1)}, ${cur.x.toFixed(1)} ${cur.y.toFixed(1)}`;
      }
      const areaD = `${lineD} L ${pts[pts.length - 1].x.toFixed(1)} ${PT + plotH} L ${pts[0].x.toFixed(1)} ${PT + plotH} Z`;
      const threshY = yOf(THRESHOLD).toFixed(1);

      const gridLines = [0, 25, 50, 75, 100].map((v) => {
        const y = yOf(v).toFixed(1);
        return `<line x1="${PL}" y1="${y}" x2="${W - PR}" y2="${y}" stroke="currentColor" stroke-opacity="0.09" />
                <text x="${PL - 10}" y="${Number(y) + 4}" text-anchor="end" fill="#94A3B8" font-size="11" font-family="JetBrains Mono, monospace">${v}%</text>`;
      }).join("");

      const nodes = pts.map((p, i) => {
        const color = p.d.percentage >= THRESHOLD ? "var(--su-success)" : "var(--su-gold-bright)";
        return `
          <g class="trend-pt" data-idx="${i}" tabindex="0" role="button" aria-label="${escapeHtml(p.d.label)} on ${escapeHtml(p.d.date)}: ${p.d.percentage}%" style="cursor:pointer; outline:none;">
            <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="16" fill="transparent" />
            <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="6" fill="${color}" stroke="var(--su-surface)" stroke-width="2.5" />
            <text x="${p.x.toFixed(1)}" y="${(p.y - 12).toFixed(1)}" text-anchor="middle" fill="var(--su-ink)" font-size="11" font-weight="700" font-family="JetBrains Mono, monospace">${p.d.percentage}%</text>
            <text x="${p.x.toFixed(1)}" y="${H - 18}" text-anchor="middle" fill="var(--su-muted)" font-size="11" font-weight="600">${escapeHtml(p.d.label)}</text>
            <text x="${p.x.toFixed(1)}" y="${H - 4}" text-anchor="middle" fill="var(--su-muted)" fill-opacity="0.75" font-size="10">${escapeHtml(p.d.date)}</text>
          </g>`;
      }).join("");

      svg.innerHTML = `
        <defs>
          <linearGradient id="suAreaGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#DFA839" stop-opacity="0.3" />
            <stop offset="100%" stop-color="#134074" stop-opacity="0.02" />
          </linearGradient>
        </defs>
        ${gridLines}
        <line x1="${PL}" y1="${threshY}" x2="${W - PR}" y2="${threshY}" stroke="var(--su-gold)" stroke-width="1.5" stroke-dasharray="5 5" stroke-opacity="0.8" />
        <rect x="${PL + 4}" y="${Number(threshY) - 18}" width="72" height="16" rx="4" fill="var(--su-navy)" fill-opacity="0.92" stroke="var(--su-gold)" stroke-opacity="0.55" />
        <text x="${PL + 40}" y="${Number(threshY) - 6.5}" text-anchor="middle" fill="#FDE68A" font-size="10" font-weight="700">${THRESHOLD}% Target</text>
        <path d="${areaD}" fill="url(#suAreaGrad)" />
        <path d="${lineD}" fill="none" stroke="var(--su-gold)" stroke-width="3" stroke-linecap="round" />
        ${nodes}
      `;

      svg.querySelectorAll(".trend-pt").forEach((g) => {
        const showTip = () => {
          const p = pts[Number(g.dataset.idx)];
          tip.innerHTML = `<strong>${escapeHtml(p.d.label)}</strong> &bull; ${escapeHtml(p.d.date)}<br/>${p.d.present}/${p.d.eligible} students (<strong>${p.d.percentage}%</strong>)`;
          tip.style.left = `${(p.x / W) * 100}%`;
          tip.style.top = `${(p.y / H) * 100}%`;
          tip.classList.add("show");
        };
        const hideTip = () => tip.classList.remove("show");
        g.addEventListener("mouseenter", showTip);
        g.addEventListener("focus", showTip);
        g.addEventListener("mouseleave", hideTip);
        g.addEventListener("blur", hideTip);
      });
    }
  }

  const areaBtn = document.getElementById("modeAreaBtn");
  const barBtn = document.getElementById("modeBarBtn");
  const areaWrap = document.getElementById("svgTrendWrap");
  const barWrap = document.getElementById("barTrendWrap");
  let toggleTimer = null;
  areaBtn?.addEventListener("click", () => {
    clearTimeout(toggleTimer);
    areaBtn.classList.add("active"); barBtn.classList.remove("active");
    areaBtn.setAttribute("aria-pressed", "true"); barBtn.setAttribute("aria-pressed", "false");
    barWrap.style.opacity = "0";
    toggleTimer = setTimeout(() => { barWrap.style.display = "none"; areaWrap.style.display = "block"; requestAnimationFrame(() => areaWrap.style.opacity = "1"); }, 120);
  });
  barBtn?.addEventListener("click", () => {
    clearTimeout(toggleTimer);
    barBtn.classList.add("active"); areaBtn.classList.remove("active");
    barBtn.setAttribute("aria-pressed", "true"); areaBtn.setAttribute("aria-pressed", "false");
    areaWrap.style.opacity = "0";
    toggleTimer = setTimeout(() => { areaWrap.style.display = "none"; barWrap.style.display = "block"; requestAnimationFrame(() => barWrap.style.opacity = "1"); }, 120);
  });

  document.querySelectorAll("[data-delete-session]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!confirm("Archive this session? Attendance records stay preserved in the Audit Log.")) return;
      window.SU.withLoading(btn, async () => {
        const csrf = window.SU.getCookie("csrftoken") || document.querySelector('input[name="csrfmiddlewaretoken"]')?.value || "";
        const res = await fetch(`/api/sessions/${btn.dataset.deleteSession}/delete/`, {
          method: "POST",
          headers: { "X-CSRFToken": csrf },
        });
        if (res.ok) window.location.reload();
        else {
          let msg = "Archive failed.";
          try { const d = await res.json(); if (d.error) msg = d.error; } catch (_) {}
          window.SU.toast(msg, "error");
        }
      });
    });
  });
  // Row overflow menu (accessible without hover, keyboard-operable)
  function closeAllRowMenus() {
    document.querySelectorAll(".row-menu-pop.open").forEach((m) => m.classList.remove("open"));
    document.querySelectorAll(".row-menu-btn[aria-expanded='true']").forEach((b) => b.setAttribute("aria-expanded", "false"));
  }
  document.addEventListener("click", (e) => {
    const btn = e.target.closest(".row-menu-btn");
    if (btn) {
      e.stopPropagation();
      const pop = btn.nextElementSibling;
      const willOpen = pop && !pop.classList.contains("open");
      closeAllRowMenus();
      if (willOpen) {
        pop.classList.add("open");
        btn.setAttribute("aria-expanded", "true");
        pop.querySelector("a, button")?.focus();
      }
      return;
    }
    if (!e.target.closest(".row-menu-pop")) closeAllRowMenus();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeAllRowMenus();
  });
})();
