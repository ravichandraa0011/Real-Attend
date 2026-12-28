(function () {
  const statusEl = document.getElementById("scanStatus");
  const video = document.getElementById("cam");
  if (!statusEl || !video) return;

  function setStatus(text, kind = "") {
    statusEl.textContent = text;
    statusEl.className = "status-text" + (kind ? " " + kind : "");
  }

  function safeNavigateCheckin(raw) {
    try {
      const parsed = new URL(raw, window.location.origin);
      const sameOrigin = parsed.origin === window.location.origin;
      const validPath = /^\/checkin\/[A-Za-z0-9_-]{6,64}\/?$/.test(parsed.pathname);
      if (sameOrigin && validPath) {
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
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
      video.srcObject = stream;
      await video.play();
      setStatus("Point your camera at the classroom screen.");
      if ("BarcodeDetector" in window) {
        const detector = new BarcodeDetector({ formats: ["qr_code"] });
        const poll = async () => {
          if (!document.hidden) {
            try {
              const codes = await detector.detect(video);
              if (codes.length && codes[0].rawValue && safeNavigateCheckin(codes[0].rawValue)) {
                stream.getTracks().forEach((t) => t.stop());
                return;
              }
            } catch (_) {}
          }
          setTimeout(poll, 200);
        };
        setTimeout(poll, 200);
      } else {
        setStatus("Camera ready. On browsers without built-in scanning, use your phone's camera app.");
      }
    } catch (_) {
      setStatus("Camera permission was blocked. Allow camera access in your browser or paste the link below.", "error");
    }
  }
  startScanner();
})();
