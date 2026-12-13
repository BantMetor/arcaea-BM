const gravityCanvas = document.querySelector("#gravity-canvas");
const particleCanvas = document.querySelector("#particle-canvas");
const enterLink = document.querySelector(".enter-site");
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const gravityContext = gravityCanvas?.getContext("2d");
const particleContext = particleCanvas?.getContext("2d");

const pointer = {
  x: 0,
  y: 0,
  targetX: 0,
  targetY: 0,
  lastX: 0,
  lastY: 0,
  dragging: false,
};

let width = window.innerWidth;
let height = window.innerHeight;
let dpr = 1;
let centerX = 0;
let centerY = 0;
let lastFrame = performance.now();
let startTime = performance.now();
let warp = 0;
let warpTarget = 0;
let animationFrame = 0;
let stars = [];
let diskParticles = [];
let pointerParticles = [];
let currentTheme =
  document.documentElement.dataset.theme === "light" ? "light" : "dark";

function randomBetween(min, max) {
  return min + Math.random() * (max - min);
}

function particleColor(radiusRatio) {
  if (currentTheme === "light") {
    if (radiusRatio < 0.18) {
      return "255, 244, 190";
    }

    if (radiusRatio < 0.52) {
      return "255, 184, 56";
    }

    if (radiusRatio < 0.78) {
      return "244, 124, 28";
    }

    return "218, 95, 21";
  }

  if (radiusRatio < 0.18) {
    return "255, 239, 207";
  }

  if (radiusRatio < 0.52) {
    return "255, 132, 61";
  }

  if (radiusRatio < 0.78) {
    return Math.random() < 0.72 ? "198, 89, 190" : "255, 183, 107";
  }

  return Math.random() < 0.72 ? "212, 93, 175" : "105, 190, 255";
}

function buildStars() {
  const count = width < 700 ? 220 : 420;
  stars = Array.from({ length: count }, () => ({
    x: Math.random() * width,
    y: Math.random() * height,
    size: Math.random() < 0.9 ? randomBetween(0.35, 1) : randomBetween(1, 1.9),
    alpha: randomBetween(0.2, 0.9),
    phase: Math.random() * Math.PI * 2,
    cold: Math.random() < 0.28,
  }));
}

function buildDisk() {
  const count = width < 700 ? 440 : Math.min(1100, Math.round(width * 0.78));
  const minimumDimension = Math.min(width, height);
  diskParticles = Array.from({ length: count }, () => {
    const radiusRatio = Math.pow(Math.random(), 0.58);
    return {
      radius: minimumDimension * (0.13 + radiusRatio * 0.39),
      angle: Math.random() * Math.PI * 2,
      speed: 0.00008 + (1 - radiusRatio) * 0.00042,
      size: 0.45 + Math.random() * 1.5,
      alpha: 0.18 + Math.random() * 0.72,
      color: particleColor(radiusRatio),
      wobble: randomBetween(-0.035, 0.035),
    };
  });
}

function resize() {
  width = window.innerWidth;
  height = window.innerHeight;
  dpr = Math.min(window.devicePixelRatio || 1, width < 700 ? 1.35 : 1.75);
  const portrait = width / height <= 1.12;
  centerX = width * (portrait ? 0.5 : 0.66);
  centerY = height * (portrait ? 0.36 : 0.53);

  for (const canvas of [gravityCanvas, particleCanvas]) {
    if (!canvas) {
      continue;
    }

    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    canvas.style.width = `${width}px`;
    canvas.style.height = `${height}px`;
  }

  gravityContext?.setTransform(dpr, 0, 0, dpr, 0, 0);
  particleContext?.setTransform(dpr, 0, 0, dpr, 0, 0);
  buildStars();
  buildDisk();
}

function drawBackground(time) {
  if (!gravityContext) {
    return;
  }

  const isLight = currentTheme === "light";
  gravityContext.globalCompositeOperation = "source-over";
  gravityContext.fillStyle = isLight ? "#f7f2e9" : "#050506";
  gravityContext.fillRect(0, 0, width, height);

  const warmNebula = gravityContext.createRadialGradient(
    centerX - width * 0.13,
    centerY + height * 0.12,
    0,
    centerX - width * 0.13,
    centerY + height * 0.12,
    Math.max(width, height) * 0.58,
  );
  warmNebula.addColorStop(
    0,
    isLight ? "rgba(255, 187, 55, 0.19)" : "rgba(95, 25, 18, 0.18)",
  );
  warmNebula.addColorStop(
    0.46,
    isLight ? "rgba(245, 211, 142, 0.08)" : "rgba(35, 10, 18, 0.08)",
  );
  warmNebula.addColorStop(
    1,
    isLight ? "rgba(247, 242, 233, 0)" : "rgba(5, 5, 6, 0)",
  );
  gravityContext.fillStyle = warmNebula;
  gravityContext.fillRect(0, 0, width, height);

  const coldNebula = gravityContext.createRadialGradient(
    width * 0.82,
    height * 0.24,
    0,
    width * 0.82,
    height * 0.24,
    Math.max(width, height) * 0.36,
  );
  coldNebula.addColorStop(
    0,
    isLight ? "rgba(74, 151, 167, 0.06)" : "rgba(38, 74, 102, 0.1)",
  );
  coldNebula.addColorStop(
    1,
    isLight ? "rgba(247, 242, 233, 0)" : "rgba(5, 5, 6, 0)",
  );
  gravityContext.fillStyle = coldNebula;
  gravityContext.fillRect(0, 0, width, height);

  for (const star of stars) {
    const twinkle = 0.65 + 0.35 * Math.sin(time * 0.0007 + star.phase);
    gravityContext.fillStyle = isLight
      ? star.cold
        ? `rgba(92, 139, 145, ${star.alpha * twinkle * 0.5})`
        : `rgba(174, 105, 32, ${star.alpha * twinkle * 0.55})`
      : star.cold
        ? `rgba(136, 205, 255, ${star.alpha * twinkle})`
        : `rgba(255, 237, 211, ${star.alpha * twinkle})`;
    gravityContext.fillRect(star.x, star.y, star.size, star.size);
  }
}

function drawDisk(time) {
  if (!gravityContext) {
    return;
  }

  const isLight = currentTheme === "light";
  const tilt = 0.215 + pointer.y * 0.055;
  const spin = pointer.x * 0.18 + time * 0.000012;
  const rotationCosine = Math.cos(spin);
  const rotationSine = Math.sin(spin);

  const halo = gravityContext.createRadialGradient(
    centerX,
    centerY,
    Math.min(width, height) * 0.07,
    centerX,
    centerY,
    Math.min(width, height) * 0.52,
  );
  halo.addColorStop(
    0,
    isLight ? "rgba(255, 215, 102, 0.36)" : "rgba(255, 161, 91, 0.2)",
  );
  halo.addColorStop(
    0.28,
    isLight ? "rgba(255, 159, 43, 0.2)" : "rgba(197, 51, 48, 0.1)",
  );
  halo.addColorStop(
    0.72,
    isLight ? "rgba(244, 124, 28, 0.05)" : "rgba(96, 31, 94, 0.035)",
  );
  halo.addColorStop(
    1,
    isLight ? "rgba(247, 242, 233, 0)" : "rgba(5, 5, 6, 0)",
  );
  gravityContext.fillStyle = halo;
  gravityContext.fillRect(0, 0, width, height);

  gravityContext.globalCompositeOperation = "lighter";

  for (const particle of diskParticles) {
    particle.angle += particle.speed * (16.7 + 4 * Math.abs(pointer.x)) + warp * 0.006;
    const wobble = pointer.x * particle.wobble;
    const angle = particle.angle;
    const previousAngle = angle - 0.016 / (particle.radius / 100 + 0.2);
    const ux = Math.cos(angle) * particle.radius;
    const uy = Math.sin(angle) * particle.radius;
    const previousX = Math.cos(previousAngle) * particle.radius;
    const previousY = Math.sin(previousAngle) * particle.radius;

    const x =
      centerX + ux * rotationCosine - uy * rotationSine * tilt + wobble * particle.radius;
    const y = centerY + ux * rotationSine + uy * rotationCosine * tilt;
    const oldX =
      centerX +
      previousX * rotationCosine -
      previousY * rotationSine * tilt +
      wobble * particle.radius;
    const oldY = centerY + previousX * rotationSine + previousY * rotationCosine * tilt;
    const distanceFromCenter = Math.hypot(x - centerX, y - centerY);
    const shadowMask = distanceFromCenter < Math.min(width, height) * 0.115 ? 0.18 : 1;

    gravityContext.beginPath();
    gravityContext.moveTo(oldX, oldY);
    gravityContext.lineTo(x, y);
    gravityContext.lineWidth = particle.size;
    gravityContext.strokeStyle = `rgba(${particle.color}, ${particle.alpha * shadowMask})`;
    gravityContext.stroke();
  }

  const diskGlow = gravityContext.createRadialGradient(
    centerX,
    centerY,
    Math.min(width, height) * 0.12,
    centerX,
    centerY,
    Math.min(width, height) * 0.29,
  );
  diskGlow.addColorStop(
    0,
    isLight ? "rgba(255, 251, 217, 0.78)" : "rgba(255, 235, 202, 0.54)",
  );
  diskGlow.addColorStop(
    0.35,
    isLight ? "rgba(255, 179, 42, 0.44)" : "rgba(255, 109, 43, 0.32)",
  );
  diskGlow.addColorStop(
    0.72,
    isLight ? "rgba(231, 104, 23, 0.12)" : "rgba(145, 42, 114, 0.12)",
  );
  diskGlow.addColorStop(
    1,
    isLight ? "rgba(247, 242, 233, 0)" : "rgba(5, 5, 6, 0)",
  );
  gravityContext.fillStyle = diskGlow;
  gravityContext.fillRect(0, 0, width, height);

  gravityContext.globalCompositeOperation = "source-over";
  const coreRadius = Math.min(width, height) * (0.105 + 0.005 * Math.sin(time * 0.001));
  gravityContext.beginPath();
  gravityContext.arc(centerX, centerY, coreRadius * 0.95, 0, Math.PI * 2);

  if (isLight) {
    const sunCore = gravityContext.createRadialGradient(
      centerX - coreRadius * 0.28,
      centerY - coreRadius * 0.3,
      coreRadius * 0.08,
      centerX,
      centerY,
      coreRadius,
    );
    sunCore.addColorStop(0, "#fffbe1");
    sunCore.addColorStop(0.42, "#ffe08a");
    sunCore.addColorStop(0.76, "#f7a72a");
    sunCore.addColorStop(1, "#df6818");
    gravityContext.fillStyle = sunCore;
  } else {
    gravityContext.fillStyle = "#010102";
  }

  gravityContext.fill();

  gravityContext.globalCompositeOperation = "lighter";
  gravityContext.save();
  gravityContext.shadowColor = isLight
    ? "rgba(242, 125, 25, 0.65)"
    : "rgba(255, 154, 91, 0.9)";
  gravityContext.shadowBlur = 22;
  gravityContext.beginPath();
  gravityContext.ellipse(
    centerX,
    centerY,
    coreRadius * 1.06,
    coreRadius * 0.92,
    -0.05 + pointer.y * 0.04,
    0,
    Math.PI * 2,
  );
  gravityContext.strokeStyle = isLight
    ? "rgba(224, 106, 21, 0.62)"
    : "rgba(255, 224, 184, 0.9)";
  gravityContext.lineWidth = 1.4;
  gravityContext.stroke();
  gravityContext.restore();

  gravityContext.save();
  gravityContext.shadowColor = isLight
    ? "rgba(235, 118, 24, 0.55)"
    : "rgba(255, 100, 51, 0.8)";
  gravityContext.shadowBlur = 36;
  gravityContext.beginPath();
  gravityContext.ellipse(
    centerX + pointer.x * 8,
    centerY - coreRadius * 0.06,
    coreRadius * 1.46,
    coreRadius * 0.15,
    0,
    Math.PI * 1.04,
    Math.PI * 1.96,
  );
  gravityContext.strokeStyle = isLight
    ? "rgba(216, 94, 18, 0.58)"
    : "rgba(255, 158, 92, 0.7)";
  gravityContext.lineWidth = 2.1;
  gravityContext.stroke();
  gravityContext.restore();

  gravityContext.globalCompositeOperation = "source-over";
}

function spawnPointerParticle(event, speed) {
  const cold = Math.random() < 0.28;
  const life = randomBetween(0.55, 1.2);
  pointerParticles.push({
    x: event.clientX + randomBetween(-8, 8),
    y: event.clientY + randomBetween(-8, 8),
    previousX: event.clientX,
    previousY: event.clientY,
    vx: randomBetween(-0.4, 0.4) + speed.x * 0.03,
    vy: randomBetween(-0.4, 0.4) + speed.y * 0.03,
    size: randomBetween(0.6, 1.8),
    color:
      currentTheme === "light"
        ? cold
          ? "233, 159, 33"
          : "255, 190, 66"
        : cold
          ? "115, 205, 255"
          : "255, 147, 85",
    life,
    maxLife: life,
  });
}

function updatePointerParticles(delta) {
  if (!particleContext) {
    return;
  }

  particleContext.clearRect(0, 0, width, height);
  particleContext.globalCompositeOperation = "lighter";
  const horizon = Math.min(width, height) * 0.125;
  const frameScale = Math.min(2, delta / 16.7);

  for (let index = pointerParticles.length - 1; index >= 0; index -= 1) {
    const particle = pointerParticles[index];
    const dx = centerX - particle.x;
    const dy = centerY - particle.y;
    const distance = Math.max(20, Math.hypot(dx, dy));
    const gravity = 0.0006 + 0.055 / (distance * 0.45);
    const tangentX = -dy / distance;
    const tangentY = dx / distance;

    particle.previousX = particle.x;
    particle.previousY = particle.y;
    particle.vx += (dx / distance) * gravity * frameScale + tangentX * 0.012;
    particle.vy += (dy / distance) * gravity * frameScale + tangentY * 0.012;
    particle.vx *= 0.994;
    particle.vy *= 0.994;
    particle.x += particle.vx * frameScale;
    particle.y += particle.vy * frameScale;
    particle.life -= 0.006 * frameScale;

    if (particle.life <= 0 || distance < horizon) {
      pointerParticles.splice(index, 1);
      continue;
    }

    const opacity = Math.max(0, particle.life / particle.maxLife) * 0.72;
    particleContext.beginPath();
    particleContext.moveTo(particle.previousX, particle.previousY);
    particleContext.lineTo(particle.x, particle.y);
    particleContext.strokeStyle = `rgba(${particle.color}, ${opacity})`;
    particleContext.lineWidth = particle.size;
    particleContext.stroke();
  }

  if (pointerParticles.length > 320) {
    pointerParticles.splice(0, pointerParticles.length - 320);
  }
}

function render(time) {
  const delta = Math.min(40, time - lastFrame);
  lastFrame = time;
  pointer.x += (pointer.targetX - pointer.x) * 0.065;
  pointer.y += (pointer.targetY - pointer.y) * 0.065;
  warp += (warpTarget - warp) * 0.045;
  drawBackground(time);
  drawDisk(time);
  updatePointerParticles(delta);

  if (!reducedMotion.matches) {
    animationFrame = requestAnimationFrame(render);
  }
}

function normalizedPointer(event) {
  return {
    x: Math.max(-1, Math.min(1, (event.clientX - centerX) / (width * 0.5))),
    y: Math.max(-1, Math.min(1, (event.clientY - centerY) / (height * 0.5))),
  };
}

function onPointerDown(event) {
  pointer.dragging = true;
  pointer.lastX = event.clientX;
  pointer.lastY = event.clientY;
  gravityCanvas.style.cursor = "grabbing";
}

function onPointerMove(event) {
  const normalized = normalizedPointer(event);
  pointer.targetX = normalized.x;
  pointer.targetY = normalized.y;

  if (!pointer.dragging) {
    return;
  }

  const deltaX = event.clientX - pointer.lastX;
  const deltaY = event.clientY - pointer.lastY;
  const speed = Math.hypot(deltaX, deltaY);

  if (speed > 0.4) {
    const count = speed > 12 ? 4 : 2;
    for (let index = 0; index < count; index += 1) {
      spawnPointerParticle(event, { x: deltaX, y: deltaY });
    }
  }

  pointer.lastX = event.clientX;
  pointer.lastY = event.clientY;
}

function onPointerUp() {
  pointer.dragging = false;
  pointer.targetX *= 0.5;
  pointer.targetY *= 0.5;
  gravityCanvas.style.cursor = "grab";
}

function setupInteraction() {
  gravityCanvas.style.cursor = "grab";
  gravityCanvas.addEventListener("pointerdown", onPointerDown);
  window.addEventListener("pointermove", onPointerMove, { passive: true });
  window.addEventListener("pointerup", onPointerUp);
  window.addEventListener("pointercancel", onPointerUp);
  window.addEventListener("resize", resize);

  enterLink?.addEventListener("click", (event) => {
    if (reducedMotion.matches) {
      return;
    }

    event.preventDefault();
    document.body.classList.add("is-departing");
    warpTarget = 1;
    window.setTimeout(() => {
      window.location.assign(enterLink.href);
    }, 820);
  });
}

function boot() {
  if (!gravityContext || !particleContext) {
    document.body.classList.add("no-canvas");
    return;
  }

  resize();
  setupInteraction();
  startTime = performance.now();
  lastFrame = startTime;
  render(startTime);

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      cancelAnimationFrame(animationFrame);
      return;
    }

    if (!reducedMotion.matches) {
      lastFrame = performance.now();
      animationFrame = requestAnimationFrame(render);
    }
  });

  document.addEventListener("themechange", (event) => {
    currentTheme = event.detail.theme === "light" ? "light" : "dark";
    buildDisk();

    if (reducedMotion.matches) {
      render(performance.now());
    }
  });
}

boot();
