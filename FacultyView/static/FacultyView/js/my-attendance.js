(function () {
  const ring = document.getElementById("overallRing");
  if (!ring) return;
  const pct = Math.max(0, Math.min(100, Number(ring.dataset.pct || 0)));
  ring.style.strokeDashoffset = 194.78 * (1 - pct / 100);
})();
