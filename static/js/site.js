(() => {
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const finePointer = window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  const canvas = document.querySelector(".ambient-canvas");
  const ctx = canvas?.getContext("2d", { alpha: true });
  const dot = document.querySelector(".cursor-dot");
  const ring = document.querySelector(".cursor-ring");
  const pointer = { x: -100, y: -100, ringX: -100, ringY: -100, inside: false };
  let particles = [];
  let width = 0;
  let height = 0;
  let lastFrame = 0;
  let animationFrame = 0;

  const resizeCanvas = () => {
    if (!canvas || !ctx) return;
    const ratio = Math.min(window.devicePixelRatio || 1, 1.25);
    width = window.innerWidth;
    height = window.innerHeight;
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    canvas.style.width = `${width}px`;
    canvas.style.height = `${height}px`;
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    const count = Math.min(20, Math.max(8, Math.round((width * height) / 80000)));
    particles = Array.from({ length: count }, () => ({
      x: Math.random() * width,
      y: Math.random() * height,
      vx: (Math.random() - .5) * 7,
      vy: (Math.random() - .5) * 7,
    }));
  };

  const drawAmbient = (time) => {
    if (!ctx) return;
    ctx.clearRect(0, 0, width, height);
    const step = Math.min((time - lastFrame) / 1000 || 0, .04);
    lastFrame = time;

    particles.forEach((particle, index) => {
      particle.x += particle.vx * step;
      particle.y += particle.vy * step;
      if (particle.x < 0 || particle.x > width) particle.vx *= -1;
      if (particle.y < 0 || particle.y > height) particle.vy *= -1;

      ctx.fillStyle = index % 4 === 0 ? "rgba(255, 96, 61, .4)" : "rgba(245, 242, 238, .2)";
      ctx.fillRect(particle.x, particle.y, 2, 2);

      for (let next = index + 1; next < particles.length; next += 1) {
        const other = particles[next];
        const dx = particle.x - other.x;
        const dy = particle.y - other.y;
        const distance = Math.sqrt(dx * dx + dy * dy);
        if (distance < 105) {
          ctx.strokeStyle = `rgba(255, 96, 61, ${(1 - distance / 105) * .09})`;
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(particle.x, particle.y);
          ctx.lineTo(other.x, other.y);
          ctx.stroke();
        }
      }
    });
  };

  const animate = (time) => {
    if (document.hidden) {
      animationFrame = 0;
      return;
    }

    if (ctx) drawAmbient(time);
    if (pointer.inside && ring && dot) {
      pointer.ringX += (pointer.x - pointer.ringX) * .16;
      pointer.ringY += (pointer.y - pointer.ringY) * .16;
      ring.style.transform = `translate3d(${pointer.ringX}px, ${pointer.ringY}px, 0) translate(-50%, -50%)`;
      dot.style.transform = `translate3d(${pointer.x}px, ${pointer.y}px, 0) translate(-50%, -50%)`;
    }
    animationFrame = window.requestAnimationFrame(animate);
  };

  const startAnimation = () => {
    if (!animationFrame && !document.hidden) animationFrame = window.requestAnimationFrame(animate);
  };

  const progressBar = document.querySelector(".scroll-progress");
  let scrollFrame = 0;
  const updateScrollProgress = () => {
    if (!progressBar || scrollFrame) return;
    scrollFrame = window.requestAnimationFrame(() => {
      const scrollable = document.documentElement.scrollHeight - window.innerHeight;
      const progress = scrollable > 0 ? window.scrollY / scrollable : 0;
      progressBar.style.transform = `scaleX(${progress})`;
      scrollFrame = 0;
    });
  };
  window.addEventListener("scroll", updateScrollProgress, { passive: true });

  if (!reducedMotion && ctx) {
    resizeCanvas();
    window.addEventListener("resize", resizeCanvas, { passive: true });
    startAnimation();
  }

  if (!reducedMotion && finePointer && dot && ring) {
    document.body.classList.add("custom-cursor-ready");
    window.addEventListener("pointermove", (event) => {
      pointer.x = event.clientX;
      pointer.y = event.clientY;
      pointer.inside = true;
      startAnimation();
    }, { passive: true });
    document.documentElement.addEventListener("pointerleave", () => {
      pointer.inside = false;
      ring.style.opacity = "0";
      dot.style.opacity = "0";
    });
    document.documentElement.addEventListener("pointerenter", () => {
      ring.style.opacity = "1";
      dot.style.opacity = "1";
    });
    document.addEventListener("pointerover", (event) => {
      const target = event.target instanceof Element ? event.target.closest("a, button, [role='button'], .prod-card, .cat-chip") : null;
      ring.classList.toggle("is-hover", Boolean(target));
    });
  }

  if (!reducedMotion && "IntersectionObserver" in window) {
    const targets = document.querySelectorAll(
      "main :is(h1, h2, h3, h4, .card, .cat-chip, .prod-card, .table-responsive, .list-group-item, .form-control, .form-select, .form-check, .btn, .alert, .badge, .hero-visual, .hero-copy > *), footer"
    );
    if (targets.length) {
      const revealTargets = Array.from(targets);
      let revealFrame = 0;
      const updateReveals = (immediate = false) => {
        if (revealFrame) return;
        const update = () => {
          revealTargets.forEach((target) => {
            const bounds = target.getBoundingClientRect();
            const visible = bounds.top < window.innerHeight * .92 && bounds.bottom > 0;
            target.classList.toggle("is-visible", visible);
          });
          revealFrame = 0;
        };
        if (immediate) {
          update();
        } else {
          revealFrame = window.requestAnimationFrame(update);
        }
      };
      const observer = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          entry.target.classList.toggle("is-visible", entry.isIntersecting);
        });
      }, { threshold: .08, rootMargin: "0px 0px -20px 0px" });

      document.body.classList.add("reveal-ready");
      revealTargets.forEach((target) => {
        target.classList.add("reveal-on-scroll");
        observer.observe(target);
      });
      updateReveals(true);
      window.addEventListener("scroll", updateReveals, { passive: true });
      window.addEventListener("resize", updateReveals, { passive: true });
    }
  }

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      if (animationFrame) window.cancelAnimationFrame(animationFrame);
      animationFrame = 0;
    } else {
      lastFrame = performance.now();
      startAnimation();
    }
  });
})();
