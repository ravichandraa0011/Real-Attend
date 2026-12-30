if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").catch(() => {});
}

// Shared UI/UX Utilities (Google M3 + Sonner + Linear patterns)
const _numRafs = new WeakMap();
window.SU = {
  reducedMotion() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  },
  getCookie(name) {
    const match = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
    return match ? decodeURIComponent(match[2]) : "";
  },
  toast(message, type = "default", { duration = 3400, actionLabel = "", onAction = null } = {}) {
    const wrap = document.getElementById("toastContainer");
    if (!wrap) return;
    const el = document.createElement("div");
    el.className = "toast" + (type !== "default" ? " " + type : "");
    el.style.setProperty("--toast-ms", `${duration}ms`);
    el.setAttribute("role", type === "error" ? "alert" : "status");

    const msg = document.createElement("span");
    msg.style.flex = "1";
    msg.textContent = message;
    el.appendChild(msg);
    let done = false;
    const layout = () => {
      const items = [...wrap.querySelectorAll(".toast:not(.leaving)")].reverse();
      let y = 0;
      items.forEach((t, i) => {
        t.style.setProperty("--idx", i);
        t.style.setProperty("--stack-y", `${y}px`);
        t.style.zIndex = String(100 - i);
        y += t.offsetHeight + 8;
        if (i >= 4) t.remove();
      });
    };
    const dismiss = () => {
      if (done) return;
      done = true;
      el.classList.add("leaving");
      el.classList.remove("show");
      el.style.transform = "translateX(24px) scale(0.96)";
      layout();
      setTimeout(() => { el.remove(); layout(); }, 240);
    };

    if (actionLabel && typeof onAction === "function") {
      const act = document.createElement("button");
      act.type = "button";
      act.className = "btn btn-sm";
      act.style.cssText = "background:rgba(255,255,255,0.16); color:#FFFFFF; border:1px solid rgba(255,255,255,0.28); padding:4px 10px; font-size:12px; min-height:28px; flex-shrink:0;";
      act.textContent = actionLabel;
      act.addEventListener("click", (e) => {
        e.stopPropagation();
        if (done) return;
        onAction();
        dismiss();
      });
      el.appendChild(act);
    }

    const close = document.createElement("button");
    close.type = "button";
    close.className = "toast-close";
    close.setAttribute("aria-label", "Dismiss");
    close.textContent = "\u00D7";
    const bar = document.createElement("span");
    bar.className = "toast-progress";
    el.append(close, bar);
    wrap.appendChild(el);

    close.addEventListener("click", (e) => { e.stopPropagation(); dismiss(); });
    el.addEventListener("click", dismiss);
    bar.addEventListener("animationend", dismiss, { once: true });

    let sx = 0, dx = 0, dragging = false;
    el.addEventListener("pointerdown", (e) => {
      dragging = true; sx = e.clientX; dx = 0;
      try { el.setPointerCapture(e.pointerId); } catch (_) {}
    });
    el.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      dx = Math.max(-24, e.clientX - sx);
      el.style.setProperty("--drag-x", `${dx}px`);
      el.style.opacity = String(Math.max(0.25, 1 - Math.abs(dx) / 140));
    });
    el.addEventListener("pointerup", () => {
      if (!dragging) return;
      dragging = false;
      if (dx > 64) dismiss();
      else { el.style.setProperty("--drag-x", "0px"); el.style.opacity = ""; }
    });

    layout();
    requestAnimationFrame(() => el.classList.add("show"));
    return dismiss;
  },
  tweenNumber(el, target, { duration = 420, decimals = 0, suffix = "" } = {}) {
    if (!el || !Number.isFinite(target)) return;
    const prev = _numRafs.get(el);
    if (prev) cancelAnimationFrame(prev);
    const fmt = (n) => `${decimals > 0 ? n.toFixed(decimals) : Math.round(n)}${suffix}`;
    const startVal = parseFloat((el.dataset.numVal ?? el.textContent).replace(/[^\d.-]/g, ""));
    el.dataset.numVal = String(target);
    if (this.reducedMotion() || !Number.isFinite(startVal) || startVal === target) {
      el.textContent = fmt(target);
      return;
    }
    const t0 = performance.now();
    const tick = (now) => {
      const p = Math.min(1, (now - t0) / duration);
      const eased = 1 - Math.pow(1 - p, 3);
      el.textContent = fmt(startVal + (target - startVal) * eased);
      if (p < 1) _numRafs.set(el, requestAnimationFrame(tick));
      else { el.textContent = fmt(target); _numRafs.delete(el); }
    };
    _numRafs.set(el, requestAnimationFrame(tick));
  },
  async withLoading(btn, fn) {
    if (!btn || btn.classList.contains("is-loading")) return;
    btn.classList.add("is-loading");
    btn.disabled = true;
    btn.setAttribute("aria-busy", "true");
    try { return await fn(); }
    finally {
      btn.classList.remove("is-loading");
      btn.disabled = false;
      btn.removeAttribute("aria-busy");
    }
  },
  initSegmentedControls() {
    document.querySelectorAll('.filter-pills[role="group"], .filter-pills[role="tablist"]').forEach((group) => {
      if (group.classList.contains("has-seg-thumb")) return;
      const thumb = document.createElement("span");
      thumb.className = "seg-thumb";
      thumb.setAttribute("aria-hidden", "true");
      group.prepend(thumb);
      group.classList.add("has-seg-thumb");
      const move = (instant) => {
        const active = group.querySelector(".filter-pill.active");
        if (!active) return;
        const gr = group.getBoundingClientRect();
        const ar = active.getBoundingClientRect();
        if (instant) thumb.style.transition = "none";
        thumb.style.width = `${ar.width}px`;
        thumb.style.transform = `translateX(${ar.left - gr.left - group.clientLeft}px)`;
        if (instant) { thumb.getBoundingClientRect(); thumb.style.transition = ""; }
      };
      group.addEventListener("click", (e) => {
        if (e.target.closest(".filter-pill")) requestAnimationFrame(() => move(false));
      });
      if (window.ResizeObserver) new ResizeObserver(() => move(true)).observe(group);
      if (window.MutationObserver) {
        new MutationObserver(() => requestAnimationFrame(() => move(false)))
          .observe(group, { subtree: true, characterData: true, childList: true });
      }
      move(true);
    });
  },
};

// Delegated CSP-safe handlers (replaces inline onchange/onclick/onsubmit)
document.addEventListener("change", (e) => {
  const el = e.target.closest("[data-auto-submit]");
  if (el && el.form) el.form.submit();
});
document.addEventListener("click", (e) => {
  const segBtn = e.target.closest(".pill-seg-btn");
  if (segBtn) {
    const group = segBtn.closest("[data-seg-input]");
    if (group) {
      const targetInput = document.getElementById(group.dataset.segInput);
      if (targetInput) targetInput.value = segBtn.dataset.value || "";
      group.querySelectorAll(".pill-seg-btn").forEach((b) => {
        const active = b === segBtn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-pressed", String(active));
      });
    }
    return;
  }
  if (e.target.closest("[data-print-page]")) {
    window.print();
  }
});
document.addEventListener("submit", (e) => {
  const msg = e.target.dataset?.confirmSubmit;
  if (msg && !window.confirm(msg)) {
    e.preventDefault();
  }
});

// Gold NProgress top bar
(function () {
  const bar = document.getElementById("navProgress");
  const fill = bar?.firstElementChild;
  if (!bar || !fill) return;
  let pct = 0, timer = null, inflight = 0;
  const set = (v) => { pct = v; fill.style.transform = `scaleX(${v})`; };
  const start = () => {
    clearInterval(timer);
    bar.classList.add("active");
    set(Math.max(pct, 0.14));
    timer = setInterval(() => {
      if (pct < 0.88) set(pct + (0.9 - pct) * 0.18);
    }, 220);
  };
  const done = () => {
    clearInterval(timer);
    set(1);
    setTimeout(() => {
      bar.classList.remove("active");
      setTimeout(() => set(0), 200);
    }, 150);
  };
  window.SU.progress = { start, done };

  document.addEventListener("click", (e) => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const a = e.target.closest("a[href]");
    if (!a || a.target === "_blank" || a.hasAttribute("download")) return;
    const url = new URL(a.href, location.href);
    if (url.origin === location.origin && url.href !== location.href && !url.href.startsWith(location.href.split("#")[0] + "#")) {
      start();
    }
  });
  document.addEventListener("submit", (e) => {
    if (e.defaultPrevented) return;
    start();
    const submitter = e.submitter || e.target.querySelector('button[type="submit"]');
    if (submitter && !e.target.hasAttribute("data-no-auto-loading")) {
      submitter.classList.add("is-loading");
      submitter.setAttribute("aria-busy", "true");
    }
  });
  window.addEventListener("pageshow", () => { if (pct > 0) done(); });

  const _fetch = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    const url = typeof input === "string" ? input : input?.url || "";
    const silent = /\/api\/sessions\/[^/]+\/state\/|\/api\/command-search\//.test(url);
    if (!silent && ++inflight === 1) start();
    try { return await _fetch(input, init); }
    finally { if (!silent && --inflight === 0) done(); }
  };
})();

// Tactile M3 ripple
document.addEventListener("pointerdown", (e) => {
  if (e.button !== 0 || window.SU.reducedMotion()) return;
  const btn = e.target.closest(".btn-primary, .btn-gold, .btn-outline, .toggle-btn");
  if (!btn || btn.disabled || btn.classList.contains("is-loading")) return;
  const r = btn.getBoundingClientRect();
  const size = Math.max(r.width, r.height) * 2.1;
  const dot = document.createElement("span");
  dot.className = "su-ripple";
  dot.style.cssText = `width:${size}px;height:${size}px;left:${e.clientX - r.left - size / 2}px;top:${e.clientY - r.top - size / 2}px`;
  btn.appendChild(dot);
  dot.addEventListener("animationend", () => dot.remove(), { once: true });
}, { passive: true });

// Sliding Upper-Dock Pill Indicator
(function () {
  const dock = document.querySelector(".unav-dock");
  if (!dock) return;
  const active = dock.querySelector(".unav-link.active");
  if (!active) return;
  const thumb = document.createElement("span");
  thumb.className = "unav-pill-thumb";
  thumb.setAttribute("aria-hidden", "true");
  dock.prepend(thumb);
  dock.classList.add("has-thumb");

  const KEY = "su_nav_pill_rect";
  const measure = (el) => {
    const dr = dock.getBoundingClientRect();
    const er = el.getBoundingClientRect();
    return { x: er.left - dr.left - dock.clientLeft, w: er.width };
  };
  const place = (r, instant) => {
    if (instant) thumb.style.transition = "none";
    thumb.style.width = `${r.w}px`;
    thumb.style.transform = `translateX(${r.x}px)`;
    if (instant) { thumb.getBoundingClientRect(); thumb.style.transition = ""; }
  };

  const next = measure(active);
  let prev = null;
  try { prev = JSON.parse(sessionStorage.getItem(KEY) || "null"); } catch (_) {}
  if (prev && !window.SU.reducedMotion()) {
    place(prev, true);
    requestAnimationFrame(() => place(next, false));
  } else {
    place(next, true);
  }
  try { sessionStorage.setItem(KEY, JSON.stringify(next)); } catch (_) {}

  dock.querySelectorAll("a.unav-link").forEach((link) => {
    link.addEventListener("click", () => place(measure(link), false));
  });
  const sync = () => {
    if (!dock.offsetParent) return;
    const r = measure(active);
    place(r, true);
    try { sessionStorage.setItem(KEY, JSON.stringify(r)); } catch (_) {}
  };
  window.addEventListener("resize", sync, { passive: true });
  document.fonts?.ready.then(sync);
})();

document.addEventListener("DOMContentLoaded", () => {
  window.SU.initSegmentedControls();
  window.SU.portalModals();
  window.SU.enhanceSelects();
  // Hydrate CSP- and VS-Code-safe data-width / data-left / data-flex styles
  document.querySelectorAll("[data-width]").forEach((el) => {
    const v = Math.max(0, Math.min(100, parseFloat(el.dataset.width || "0") || 0));
    el.style.width = `${v}%`;
  });
  document.querySelectorAll("[data-left]").forEach((el) => {
    const v = Math.max(0, Math.min(100, parseFloat(el.dataset.left || "0") || 0));
    el.style.left = `${v}%`;
  });
  document.querySelectorAll("[data-flex]").forEach((el) => {
    const v = Math.max(0, parseFloat(el.dataset.flex || "0") || 0);
    el.style.flex = String(v);
  });
  // Subtle GPU-composited 3D tilt on .tilt-card elements (respects reduced motion)
  if (!window.SU.reducedMotion() && window.matchMedia("(pointer: fine)").matches) {
    document.querySelectorAll(".tilt-card").forEach((card) => {
      card.addEventListener("pointermove", (e) => {
        const r = card.getBoundingClientRect();
        const px = (e.clientX - r.left) / r.width - 0.5;
        const py = (e.clientY - r.top) / r.height - 0.5;
        card.style.transform = `perspective(900px) rotateX(${(-py * 3).toFixed(2)}deg) rotateY(${(px * 3).toFixed(2)}deg) translateY(-2px)`;
      });
      card.addEventListener("pointerleave", () => {
        card.style.transform = "";
      });
    });
  }
});

// Portal every .modal-backdrop to document.body & lock scroll when any modal is open
window.SU.portalModals = function () {
  const syncBodyLock = () => {
    const anyOpen = Boolean(document.querySelector(".modal-backdrop.open"));
    document.documentElement.classList.toggle("modal-open", anyOpen);
    document.body.classList.toggle("modal-open", anyOpen);
  };
  const mo = new MutationObserver(syncBodyLock);
  document.querySelectorAll(".modal-backdrop").forEach((m) => {
    if (m.parentElement !== document.body) {
      document.body.appendChild(m);
    }
    mo.observe(m, { attributes: true, attributeFilter: ["class"] });
  });
  syncBodyLock();
};

// Progressive-enhancement Custom Linear/Stripe Dropdown for native <select>
window.SU.enhanceSelects = function () {
  const selects = document.querySelectorAll("select.session-switcher, .modal-card select, select[data-custom-select]");
  let openEntry = null;

  const closeOpen = (restoreFocus = false) => {
    if (!openEntry) return;
    const { wrap, menu, trigger } = openEntry;
    wrap.classList.remove("open");
    menu.classList.remove("open", "flip-up");
    trigger.setAttribute("aria-expanded", "false");
    openEntry = null;
    if (restoreFocus) trigger.focus();
  };

  const positionMenu = (trigger, menu) => {
    const r = trigger.getBoundingClientRect();
    const menuH = Math.min(280, menu.scrollHeight || 220);
    const spaceBelow = window.innerHeight - r.bottom - 12;
    const flip = spaceBelow < Math.min(menuH, 180) && r.top > spaceBelow;
    menu.classList.toggle("flip-up", flip);
    menu.style.minWidth = `${Math.max(r.width, 200)}px`;
    menu.style.maxWidth = `${Math.min(window.innerWidth - 24, Math.max(r.width, 360))}px`;
    const left = Math.max(12, Math.min(r.left, window.innerWidth - Math.max(r.width, 220) - 12));
    menu.style.left = `${left}px`;
    if (flip) {
      menu.style.top = "auto";
      menu.style.bottom = `${window.innerHeight - r.top + 6}px`;
    } else {
      menu.style.bottom = "auto";
      menu.style.top = `${r.bottom + 6}px`;
    }
  };

  selects.forEach((sel) => {
    if (sel.dataset.suEnhanced === "true") return;
    sel.dataset.suEnhanced = "true";

    const isSwitcher = sel.classList.contains("session-switcher");
    const wrap = document.createElement("div");
    wrap.className = "su-select-wrap" + (isSwitcher ? " is-switcher" : "");
    sel.parentNode.insertBefore(wrap, sel);
    wrap.appendChild(sel);
    sel.classList.add("su-select-native");
    sel.setAttribute("tabindex", "-1");
    sel.setAttribute("aria-hidden", "true");

    const trigger = document.createElement("button");
    trigger.type = "button";
    trigger.className = "su-select-trigger";
    trigger.setAttribute("aria-haspopup", "listbox");
    trigger.setAttribute("aria-expanded", "false");
    const labelText = sel.getAttribute("aria-label") || (sel.id ? document.querySelector(`label[for="${sel.id}"]`)?.textContent?.trim() : "") || "Select option";
    trigger.setAttribute("aria-label", labelText);

    const lblSpan = document.createElement("span");
    lblSpan.className = "su-select-label";
    const chev = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    chev.setAttribute("viewBox", "0 0 24 24");
    chev.setAttribute("fill", "none");
    chev.setAttribute("stroke", "currentColor");
    chev.setAttribute("stroke-width", "2.2");
    chev.setAttribute("class", "su-select-chevron");
    chev.setAttribute("aria-hidden", "true");
    const chevPath = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
    chevPath.setAttribute("points", "6 9 12 15 18 9");
    chev.appendChild(chevPath);
    trigger.append(lblSpan, chev);
    wrap.appendChild(trigger);

    const menu = document.createElement("div");
    menu.className = "su-select-menu";
    menu.setAttribute("role", "listbox");
    menu.setAttribute("aria-label", labelText);
    document.body.appendChild(menu);

    const parseOpt = (raw) => {
      const hasLive = /\s*★\s*LIVE\s*$/i.test(raw);
      const clean = raw.replace(/\s*★\s*LIVE\s*$/i, "").trim();
      return { clean, hasLive };
    };

    const syncTrigger = () => {
      const cur = sel.options[sel.selectedIndex] || sel.options[0];
      const existingPill = trigger.querySelector(".su-select-live-pill");
      if (existingPill) existingPill.remove();
      if (!cur) { lblSpan.textContent = "—"; return; }
      const { clean, hasLive } = parseOpt(cur.textContent || "");
      lblSpan.textContent = clean;
      if (hasLive) {
        const pill = document.createElement("span");
        pill.className = "su-select-live-pill";
        const dot = document.createElement("span");
        dot.className = "su-select-live-dot";
        dot.setAttribute("aria-hidden", "true");
        pill.append(dot, document.createTextNode("LIVE"));
        trigger.insertBefore(pill, chev);
      }
    };

    let activeIdx = Math.max(0, sel.selectedIndex);

    const renderOptions = () => {
      menu.innerHTML = "";
      Array.from(sel.options).forEach((opt, idx) => {
        const { clean, hasLive } = parseOpt(opt.textContent || "");
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "su-select-option" + (opt.selected ? " is-selected" : "") + (idx === activeIdx ? " is-active" : "");
        btn.setAttribute("role", "option");
        btn.setAttribute("aria-selected", String(Boolean(opt.selected)));
        btn.dataset.idx = String(idx);

        const main = document.createElement("span");
        main.className = "su-select-opt-main";
        const txt = document.createElement("span");
        txt.className = "su-select-opt-text";
        txt.textContent = clean;
        main.appendChild(txt);
        if (hasLive) {
          const pill = document.createElement("span");
          pill.className = "su-select-live-pill";
          const dot = document.createElement("span");
          dot.className = "su-select-live-dot";
          dot.setAttribute("aria-hidden", "true");
          pill.append(dot, document.createTextNode("LIVE"));
          main.appendChild(pill);
        }

        const chk = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        chk.setAttribute("viewBox", "0 0 24 24");
        chk.setAttribute("fill", "none");
        chk.setAttribute("stroke", "currentColor");
        chk.setAttribute("stroke-width", "2.6");
        chk.setAttribute("class", "su-select-check");
        chk.setAttribute("aria-hidden", "true");
        const p = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
        p.setAttribute("points", "20 6 9 17 4 12");
        chk.appendChild(p);

        btn.append(main, chk);
        btn.addEventListener("mouseenter", () => {
          activeIdx = idx;
          menu.querySelectorAll(".su-select-option").forEach((el, i) => el.classList.toggle("is-active", i === idx));
        });
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          selectIndex(idx);
        });
        menu.appendChild(btn);
      });
    };

    const selectIndex = (idx) => {
      const changed = sel.selectedIndex !== idx;
      sel.selectedIndex = idx;
      syncTrigger();
      closeOpen(true);
      if (changed) {
        sel.dispatchEvent(new Event("change", { bubbles: true }));
      }
    };

    const openMenu = () => {
      if (openEntry && openEntry.wrap === wrap) { closeOpen(true); return; }
      closeOpen(false);
      activeIdx = Math.max(0, sel.selectedIndex);
      renderOptions();
      positionMenu(trigger, menu);
      wrap.classList.add("open");
      menu.classList.add("open");
      trigger.setAttribute("aria-expanded", "true");
      openEntry = { wrap, menu, trigger };
      const cur = menu.querySelector(".su-select-option.is-selected");
      cur?.scrollIntoView({ block: "nearest" });
    };

    trigger.addEventListener("click", (e) => {
      e.stopPropagation();
      openMenu();
    });

    trigger.addEventListener("keydown", (e) => {
      const len = sel.options.length;
      if (!len) return;
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        if (!openEntry || openEntry.wrap !== wrap) { openMenu(); return; }
        activeIdx = e.key === "ArrowDown" ? (activeIdx + 1) % len : (activeIdx - 1 + len) % len;
        menu.querySelectorAll(".su-select-option").forEach((el, i) => el.classList.toggle("is-active", i === activeIdx));
        menu.children[activeIdx]?.scrollIntoView({ block: "nearest" });
      } else if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        if (!openEntry || openEntry.wrap !== wrap) openMenu();
        else selectIndex(activeIdx);
      } else if (e.key === "Escape" && openEntry && openEntry.wrap === wrap) {
        e.preventDefault();
        e.stopPropagation();
        closeOpen(true);
      }
    });

    sel.addEventListener("change", syncTrigger);
    syncTrigger();
  });

  document.addEventListener("click", (e) => {
    if (openEntry && !openEntry.menu.contains(e.target) && !openEntry.trigger.contains(e.target)) {
      closeOpen(false);
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && openEntry) {
      e.stopPropagation();
      closeOpen(true);
    }
  }, true);
  window.addEventListener("resize", () => { if (openEntry) positionMenu(openEntry.trigger, openEntry.menu); }, { passive: true });
};

// Topbar scroll elevation
(function () {
  const bar = document.getElementById("appTopbar");
  if (!bar) return;
  const syncScroll = () => bar.classList.toggle("scrolled", window.scrollY > 8);
  window.addEventListener("scroll", syncScroll, { passive: true });
  syncScroll();
})();

// Dropdown popovers & mobile sheet
(function () {
  function bindPopover(btnId, popId) {
    const btn = document.getElementById(btnId);
    const pop = document.getElementById(popId);
    if (!btn || !pop) return;
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const willOpen = !pop.classList.contains("open");
      document.querySelectorAll(".unav-popover.open").forEach((p) => p.classList.remove("open"));
      document.querySelectorAll(".unav-menu-wrap [aria-expanded='true']").forEach((b) => b.setAttribute("aria-expanded", "false"));
      pop.classList.toggle("open", willOpen);
      btn.setAttribute("aria-expanded", String(willOpen));
    });
  }
  bindPopover("moreMenuBtn", "morePopover");
  bindPopover("classesMenuBtn", "classesPopover");
  bindPopover("settingsMenuBtn", "settingsPopover");
  bindPopover("userMenuBtn", "userPopover");

  const mobBtn = document.getElementById("mobileNavBtn");
  const mobSheet = document.getElementById("mobileNavSheet");
  const mobBottomSettings = document.getElementById("mobileBottomSettingsBtn");
  const toggleMobileSheet = (e) => {
    e.stopPropagation();
    const open = mobSheet?.classList.toggle("open");
    mobBtn?.setAttribute("aria-expanded", String(Boolean(open)));
    mobBottomSettings?.setAttribute("aria-expanded", String(Boolean(open)));
    if (open) window.scrollTo({ top: 0, behavior: "smooth" });
  };
  mobBtn?.addEventListener("click", toggleMobileSheet);
  mobBottomSettings?.addEventListener("click", toggleMobileSheet);

  // Offline / Online status banner
  const offlineBanner = document.getElementById("offlineBanner");
  const syncOnline = () => {
    if (!offlineBanner) return;
    offlineBanner.hidden = navigator.onLine !== false;
  };
  window.addEventListener("online", syncOnline);
  window.addEventListener("offline", syncOnline);
  syncOnline();

  document.addEventListener("click", (e) => {
    if (!e.target.closest(".unav-menu-wrap")) {
      document.querySelectorAll(".unav-popover.open").forEach((p) => p.classList.remove("open"));
      document.querySelectorAll(".unav-menu-wrap [aria-expanded='true']").forEach((b) => b.setAttribute("aria-expanded", "false"));
    }
    if (!e.target.closest("#appTopbar")) {
      mobSheet?.classList.remove("open");
      mobBtn?.setAttribute("aria-expanded", "false");
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      document.querySelectorAll(".unav-popover.open").forEach((p) => p.classList.remove("open"));
      mobSheet?.classList.remove("open");
      mobBtn?.setAttribute("aria-expanded", "false");
    }
  });
})();

// Light / Dark theme toggle
(function () {
  const btn = document.getElementById("themeToggleBtn");
  const icon = document.getElementById("themeIcon");
  const meta = document.getElementById("metaThemeColor");
  function sync() {
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    if (icon) icon.textContent = isDark ? "\u2600" : "\u263E";
    if (meta) meta.setAttribute("content", isDark ? "#060D1A" : "#F5F7FB");
  }
  sync();
  btn?.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("su_theme", next);
    sync();
  });
})();

// Global Ctrl+K / Cmd+K Command Palette
(function () {
  const modal = document.getElementById("cmdPaletteModal");
  const input = document.getElementById("cmdSearchInput");
  const list = document.getElementById("cmdResults");
  const trigger = document.getElementById("openCmdPaletteBtn");
  if (!modal || !input || !list) return;
  let selectedIdx = 0;
  let activeCtrl = null;
  let lastFocus = null;

  function esc(s) {
    return String(s ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
  }
  function updateSelection() {
    const items = list.querySelectorAll(".cmd-item");
    items.forEach((el, i) => el.classList.toggle("active", i === selectedIdx));
    items[selectedIdx]?.scrollIntoView({ block: "nearest" });
  }
  async function query(q) {
    activeCtrl?.abort();
    activeCtrl = new AbortController();
    try {
      const res = await fetch(`/api/command-search/?q=${encodeURIComponent(q)}`, { signal: activeCtrl.signal });
      if (!res.ok) throw new Error();
      const data = await res.json();
      selectedIdx = 0;
      list.innerHTML = data.results.length
        ? data.results.map((r, i) => `
            <a href="${esc(r.url)}" class="cmd-item ${i === 0 ? "active" : ""}">
              <div>
                <div style="font-weight:700;">${esc(r.title)}</div>
                <div style="font-size:12px; color:var(--su-muted);">${esc(r.subtitle)}</div>
              </div>
              <span style="font-size:10.5px; font-weight:700; color:var(--su-muted); text-transform:uppercase;">${esc(r.type)}</span>
            </a>
          `).join("")
        : `<div style="padding:20px; text-align:center; color:var(--su-muted); font-size:13px;">No matches found.</div>`;
    } catch (err) {
      if (err.name === "AbortError") return;
      list.innerHTML = `<div style="padding:20px; text-align:center; color:var(--su-danger); font-size:13px;">Search unavailable. Please retry.</div>`;
    }
  }
  function open() {
    lastFocus = document.activeElement;
    modal.classList.add("open");
    input.value = "";
    list.innerHTML = `<div style="padding:18px; text-align:center; color:var(--su-muted); font-size:12.5px;">Searching…</div>`;
    query("");
    input.focus();
  }
  function close() {
    modal.classList.remove("open");
    activeCtrl?.abort();
    (lastFocus || trigger)?.focus?.();
  }
  trigger?.addEventListener("click", open);
  modal.addEventListener("click", (e) => { if (e.target === modal) close(); });
  let timer;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => query(input.value.trim()), 90);
  });
  input.addEventListener("keydown", (e) => {
    const items = list.querySelectorAll(".cmd-item");
    if (!items.length) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      selectedIdx = (selectedIdx + 1) % items.length;
      updateSelection();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      selectedIdx = (selectedIdx - 1 + items.length) % items.length;
      updateSelection();
    } else if (e.key === "Enter" && items[selectedIdx]) {
      e.preventDefault();
      window.location.href = items[selectedIdx].href;
    }
  });
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      modal.classList.contains("open") ? close() : open();
    } else if (e.key === "Escape" && modal.classList.contains("open")) {
      close();
    }
  });
})();
