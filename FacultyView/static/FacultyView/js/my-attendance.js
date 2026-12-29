(function () {
  const ring = document.getElementById("overallRing");
  if (ring) {
    const pct = Math.max(0, Math.min(100, Number(ring.dataset.pct || 0)));
    ring.style.strokeDashoffset = 194.78 * (1 - pct / 100);
  }
  document.querySelectorAll("[data-width]").forEach((el) => {
    const v = Math.max(0, Math.min(100, parseFloat(el.dataset.width || "0") || 0));
    el.style.width = `${v}%`;
  });
  document.querySelectorAll("[data-left]").forEach((el) => {
    const v = Math.max(0, Math.min(100, parseFloat(el.dataset.left || "0") || 0));
    el.style.left = `${v}%`;
  });
})();
