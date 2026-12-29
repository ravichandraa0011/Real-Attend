(function () {
  const statusEl = document.getElementById("scanStatus");
  const video = document.getElementById("cam");
  if (!statusEl || !video) return;
  let activeStream = null;

  function setStatus(text, kind = "") {
    statusEl.textContent = text;
    statusEl.className = "status-text" + (kind ? " " + kind : "");
  }

  function stopStream() {
    if (activeStream) {
      activeStream.getTracks().forEach((t) => t.stop());
      activeStream = null;
    }
    video.srcObject = null;
  }

  function safeNavigateCheckin(raw) {
    const cleaned = String(raw || "").trim();
    if (!cleaned) return false;
    // Allow pasting a raw token (e.g. abcdef123456...) as well as full or relative URLs
    const candidate = /^[A-Za-z0-9_-]{8,64}$/.test(cleaned)
      ? `/checkin/${cleaned}/`
      : cleaned;
    try {
      const parsed = new URL(candidate, window.location.origin);
      const sameOrigin = parsed.origin === window.location.origin;
      const validPath = /^\/checkin\/[A-Za-z0-9_-]{6,64}\/?$/.test(parsed.pathname);
      if (sameOrigin && validPath) {
        stopStream();
        setStatus("QR recognized — opening check-in...", "success");
        window.location.href = parsed.pathname;
        return true;
      }
    } catch (_) {}
    setStatus("That link is not a classroom attendance code. Scan the QR on the projector screen.", "error");
    return false;
  }

  document.getElementById("manualForm")?.addEventListener("submit", (e) => {
    e.preventDefault();
    const url = document.getElementById("manualUrl").value.trim();
    if (url) safeNavigateCheckin(url);
  });

  async function startScanner() {
    if (!("mediaDevices" in navigator) || !navigator.mediaDevices.getUserMedia) {
      setStatus("Live camera scanning needs HTTPS or localhost. Use your phone camera app or paste the link below.");
      return;
    }
    if (!("BarcodeDetector" in window)) {
      setStatus("Built-in browser QR detection isn't available here. Open your phone's Camera app or paste the check-in link below.");
      return;
    }
    try {
      activeStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
      video.srcObject = activeStream;
      await video.play();
      setStatus("Point your camera at the classroom screen.");
      const detector = new BarcodeDetector({ formats: ["qr_code"] });
      const poll = async () => {
        if (!activeStream) return;
        if (!document.hidden) {
          try {
            const codes = await detector.detect(video);
            if (codes.length && codes[0].rawValue && safeNavigateCheckin(codes[0].rawValue)) {
              return;
            }
          } catch (_) {}
        }
        setTimeout(poll, 200);
      };
      setTimeout(poll, 200);
    } catch (_) {
      stopStream();
      setStatus("Camera permission was blocked. Allow camera access in your browser or paste the link below.", "error");
    }
  }
  window.addEventListener("pagehide", stopStream);
  startScanner();
})();
