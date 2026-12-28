(function () {
  const form = document.getElementById("checkinForm");
  if (!form) return;

  const KEY = "su_device_uid";
  let uid = localStorage.getItem(KEY);
  if (!uid) {
    uid = (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random().toString(16).slice(2));
    localStorage.setItem(KEY, uid);
  }
  const devEl = document.getElementById("deviceIdField");
  if (devEl) devEl.value = uid;

  const hint = document.getElementById("selectedHint");
  document.querySelectorAll(".st-option input[type='radio']").forEach((radio) => {
    radio.addEventListener("change", () => {
      document.querySelectorAll(".st-option").forEach((el) => el.classList.remove("selected"));
      const label = radio.closest(".st-option");
      label.classList.add("selected");
      if (hint) {
        hint.innerHTML = "";
        const text = document.createTextNode("Checking in as ");
        const strong = document.createElement("strong");
        strong.textContent = `${label.dataset.name} (${label.dataset.roll})`;
        hint.append(text, strong);
      }
    });
  });

  document.getElementById("studentSearch")?.addEventListener("input", (e) => {
    const q = e.target.value.trim().toLowerCase();
    let shown = 0;
    document.querySelectorAll(".st-option").forEach((el) => {
      const ok = el.dataset.search.includes(q);
      el.style.display = ok ? "flex" : "none";
      if (ok) shown++;
    });
    let empty = document.getElementById("chkNoMatch");
    if (!shown && q) {
      if (!empty) {
        empty = document.createElement("div");
        empty.id = "chkNoMatch";
        empty.style.cssText = "padding:20px; text-align:center; color:var(--su-muted); font-size:13px;";
        document.getElementById("studentList").appendChild(empty);
      }
      empty.textContent = `No student matches "${q}".`;
      empty.style.display = "block";
    } else if (empty) empty.style.display = "none";
  });

  form.addEventListener("submit", () => {
    const btn = document.getElementById("checkinSubmitBtn");
    if (btn) { btn.disabled = true; btn.textContent = "Verifying check-in…"; }
  });

  // Live PIN lockout countdown in seconds
  const errBox = document.getElementById("checkinError");
  const errTxt = document.getElementById("checkinErrorText");
  const submitBtn = document.getElementById("checkinSubmitBtn");
  let left = Number(errBox?.dataset.lockout || 0);
  if (left > 0 && submitBtn) {
    const tick = () => {
      if (left <= 0) {
        submitBtn.disabled = false;
        submitBtn.textContent = "Confirm My Attendance";
        if (errTxt) errTxt.textContent = "You can try entering the classroom PIN again now.";
        return;
      }
      submitBtn.disabled = true;
      submitBtn.textContent = `Try again in ${left}s`;
      if (errTxt) errTxt.textContent = `Too many incorrect PIN attempts. Wait ${left}s before trying again.`;
      left -= 1;
      setTimeout(tick, 1000);
    };
    tick();
  }

  // Transparent GPS states
  if (form.dataset.geoEnabled === "true") {
    const GPS_MAX_ACC = Number(form.dataset.gpsMaxAcc || 50);
    const requestGps = () => {
      const dot = document.getElementById("geoDot");
      const txt = document.getElementById("geoText");
      const help = document.getElementById("geoHelp");
      if (help) help.style.display = "none";
      if (!navigator.geolocation) {
        if (dot) dot.className = "geo-dot denied";
        if (txt) txt.textContent = "Your browser does not share location. Try opening this link in Chrome or Safari.";
        return;
      }
      if (dot) dot.className = "geo-dot";
      if (txt) txt.textContent = "Requesting location...";
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          const acc = Math.round(pos.coords.accuracy);
          document.getElementById("latField").value = pos.coords.latitude;
          document.getElementById("lonField").value = pos.coords.longitude;
          document.getElementById("accField").value = pos.coords.accuracy;
          const strong = acc <= GPS_MAX_ACC;
          if (dot) dot.className = strong ? "geo-dot ready" : "geo-dot weak";
          if (txt) {
            txt.textContent = strong
              ? `Good signal (±${acc} m accuracy)`
              : `Weak signal (±${acc} m) — step near a window and retry for better accuracy.`;
          }
        },
        (err) => {
          if (err && err.code === 1) {
            if (dot) dot.className = "geo-dot denied";
            if (txt) txt.textContent = "Permission denied — location is needed to confirm you are in class.";
            if (help) help.style.display = "block";
          } else {
            if (dot) dot.className = "geo-dot weak";
            if (txt) txt.textContent = "Weak or unavailable signal — move near a window and tap Retry Location.";
            if (help) help.style.display = "block";
          }
        },
        { enableHighAccuracy: true, timeout: 8000 }
      );
    };
    document.getElementById("geoRetryBtn")?.addEventListener("click", requestGps);
    requestGps();
  }
})();
