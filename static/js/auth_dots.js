(() => {
  const canvas = document.getElementById("auth-dot-canvas");
  if (!canvas) return;

  const context = canvas.getContext("2d");
  const motionPreference = window.matchMedia("(prefers-reduced-motion: reduce)");
  const spacing = 10;
  const dots = [];
  let width = 0;
  let height = 0;
  let frame = 0;

  function resize() {
    const ratio = window.devicePixelRatio || 1;
    width = window.innerWidth;
    height = window.innerHeight;
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    context.setTransform(ratio, 0, 0, ratio, 0, 0);

    dots.length = 0;
    const columns = Math.ceil(width / spacing);
    const rows = Math.ceil(height / spacing);
    for (let row = 0; row <= rows; row += 1) {
      for (let column = 0; column <= columns; column += 1) {
        const colorChance = Math.random();
        const color = colorChance > 0.96
          ? "196, 181, 253"
          : colorChance > 0.68 ? "196, 181, 253" : "139, 92, 246";
        dots.push({
          x: column * spacing,
          y: row * spacing,
          color,
          targetOpacity: color === "196, 181, 253" ? 0.85 : 0.65,
          phase: Math.random() * Math.PI * 2,
          speed: 0.00035 + Math.random() * 0.00035,
        });
      }
    }
    draw(performance.now());
  }

  function draw(time) {
    context.clearRect(0, 0, width, height);
    for (const dot of dots) {
      const size = 1.75;
      const pulse = motionPreference.matches ? 0.68 : (Math.sin(time * dot.speed + dot.phase) + 1) / 2;
      const opacity = 0.15 + (dot.targetOpacity - 0.15) * pulse;
      context.fillStyle = `rgba(${dot.color}, ${opacity})`;
      context.fillRect(dot.x - size / 2, dot.y - size / 2, size, size);
    }
    if (!motionPreference.matches) frame = window.requestAnimationFrame(draw);
  }

  window.addEventListener("resize", () => {
    window.cancelAnimationFrame(frame);
    resize();
  }, { passive: true });
  motionPreference.addEventListener?.("change", () => {
    window.cancelAnimationFrame(frame);
    draw(performance.now());
  });
  resize();
})();
