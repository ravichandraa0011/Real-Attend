/*
 * Free, zero-dependency, CSP-safe Live Selfie / Photo Verification Capture
 * Uses browser-native getUserMedia + <canvas> with clean file-upload fallback.
 * Never uses paid cloud APIs or fake biometric claims.
 */
(function () {
  function initWidget(root) {
    const startBtn = root.querySelector("[data-selfie-start]");
    const snapBtn = root.querySelector("[data-selfie-snap]");
    const retakeBtn = root.querySelector("[data-selfie-retake]");
    const flipBtn = root.querySelector("[data-selfie-flip]");
    const fileInput = root.querySelector("[data-selfie-file]");
    const video = root.querySelector("[data-selfie-video]");
    const canvas = root.querySelector("[data-selfie-canvas]");
    const preview = root.querySelector("[data-selfie-preview]");
    const hidden = root.querySelector("[data-selfie-data]");
    const status = root.querySelector("[data-selfie-status]");
    const placeholder = root.querySelector("[data-selfie-placeholder]");
    const required = root.dataset.required === "true";

    let stream = null;
    let facing = "user";

    function setStatus(msg, kind) {
      if (!status) return;
      status.textContent = msg;
      status.dataset.kind = kind || "";
    }

    function stopStream() {
      if (stream) {
        stream.getTracks().forEach((t) => t.stop());
        stream = null;
      }
      if (video) {
        video.srcObject = null;
        video.hidden = true;
      }
    }

    async function startCamera() {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        setStatus("Camera unavailable on this device or connection — upload a photo below instead.", "warn");
        return;
      }
      stopStream();
      setStatus("Starting camera...", "");
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: facing, width: { ideal: 640 }, height: { ideal: 480 } },
          audio: false,
        });
        video.srcObject = stream;
        video.hidden = false;
        if (preview) preview.hidden = true;
        if (placeholder) placeholder.hidden = true;
        await video.play();
        if (snapBtn) snapBtn.hidden = false;
        if (retakeBtn) retakeBtn.hidden = true;
        if (flipBtn) flipBtn.hidden = false;
        if (startBtn) startBtn.hidden = true;
        setStatus("Center your face in the frame, then tap Capture Photo.", "ok");
      } catch (err) {
        setStatus("Camera permission denied or no camera found. Use 'Upload Photo' instead.", "warn");
      }
    }

    function capturePhoto() {
      if (!video || !canvas || !video.videoWidth) return;
      const maxDim = 640;
      const scale = Math.min(1, maxDim / Math.max(video.videoWidth, video.videoHeight));
      canvas.width = Math.round(video.videoWidth * scale);
      canvas.height = Math.round(video.videoHeight * scale);
      const ctx = canvas.getContext("2d");
      if (facing === "user") {
        ctx.translate(canvas.width, 0);
        ctx.scale(-1, 1);
      }
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      const dataUrl = canvas.toDataURL("image/jpeg", 0.82);
      if (hidden) hidden.value = dataUrl;
      if (fileInput) fileInput.value = "";
      if (preview) {
        preview.src = dataUrl;
        preview.hidden = false;
      }
      if (placeholder) placeholder.hidden = true;
      stopStream();
      if (snapBtn) snapBtn.hidden = true;
      if (flipBtn) flipBtn.hidden = true;
      if (retakeBtn) retakeBtn.hidden = false;
      if (startBtn) startBtn.hidden = true;
      setStatus("Photo captured cleanly — ready to submit.", "ok");
    }

    function retake() {
      if (hidden) hidden.value = "";
      if (preview) preview.hidden = true;
      startCamera();
    }

    startBtn?.addEventListener("click", startCamera);
    snapBtn?.addEventListener("click", capturePhoto);
    retakeBtn?.addEventListener("click", retake);
    flipBtn?.addEventListener("click", () => {
      facing = facing === "user" ? "environment" : "user";
      startCamera();
    });

    fileInput?.addEventListener("change", () => {
      const f = fileInput.files?.[0];
      if (!f) return;
      if (f.size > 2 * 1024 * 1024) {
        setStatus("Image is larger than 2 MB. Pick a smaller photo.", "err");
        fileInput.value = "";
        return;
      }
      stopStream();
      const reader = new FileReader();
      reader.onload = () => {
        if (hidden) hidden.value = "";
        if (preview) {
          preview.src = String(reader.result);
          preview.hidden = false;
        }
        if (placeholder) placeholder.hidden = true;
        if (snapBtn) snapBtn.hidden = true;
        if (flipBtn) flipBtn.hidden = true;
        if (startBtn) startBtn.hidden = true;
        if (retakeBtn) retakeBtn.hidden = false;
        setStatus(`Selected ${f.name} — ready to submit.`, "ok");
      };
      reader.readAsDataURL(f);
    });

    // Guard parent form if photo is required by session
    const form = root.closest("form");
    if (form && required) {
      form.addEventListener("submit", (e) => {
        const hasCaptured = Boolean(hidden && hidden.value);
        const hasFile = Boolean(fileInput && fileInput.files && fileInput.files.length);
        if (!hasCaptured && !hasFile) {
          e.preventDefault();
          setStatus("Please capture or upload a verification photo before confirming.", "err");
          root.scrollIntoView({ behavior: "smooth", block: "center" });
        }
      });
    }

    window.addEventListener("pagehide", stopStream);
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-selfie-widget]").forEach(initWidget);
  });
})();
