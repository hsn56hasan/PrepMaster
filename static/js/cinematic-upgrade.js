/* ============================================================================
   PrepKampüs — Sinematik Tanıtım Yükseltme Betiği (Vanilla JS + Lenis + GSAP)
   ----------------------------------------------------------------------------
   Sıfır React bağımlılığı. Canlı landing.js, app.js ve #auth-modal kaydırma
   kapsayıcısıyla tam uyumlu çalışır; öğrenci giriş yapınca otomatik durur.
   ============================================================================ */
(function () {
  "use strict";

  const root = document.documentElement;
  const reducedMotion =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  let lenisInstance = null;
  let gsapTickerCb = null;

  function isLandingActive() {
    const modal = document.getElementById("auth-modal");
    return (
      !!modal &&
      modal.classList.contains("landing-shell") &&
      !modal.classList.contains("hidden") &&
      !modal.classList.contains("sheet-open")
    );
  }

  /* --------------------------------------------------------------------------
     1. Lenis + GSAP ScrollTrigger Tek-Saat (Single RAF) — #auth-modal uyumlu
     -------------------------------------------------------------------------- */
  function startSmoothScroll() {
    if (reducedMotion || lenisInstance || !isLandingActive()) return;
    if (typeof window.Lenis === "undefined") return;

    const modal = document.getElementById("auth-modal");
    const landing = document.getElementById("pk-landing");
    if (!modal || !landing) return;

    lenisInstance = new window.Lenis({
      wrapper: modal,
      content: landing,
      duration: 1.05,
      easing: (t) => Math.min(1, 1.001 - Math.pow(2, -10 * t)),
      smoothWheel: true,
      touchMultiplier: 1.4,
    });

    if (window.gsap && window.ScrollTrigger) {
      window.gsap.registerPlugin(window.ScrollTrigger);
      lenisInstance.on("scroll", window.ScrollTrigger.update);
      gsapTickerCb = (time) => {
        if (lenisInstance) lenisInstance.raf(time * 1000);
      };
      window.gsap.ticker.add(gsapTickerCb);
      window.gsap.ticker.lagSmoothing(0);
    } else {
      const raf = (time) => {
        if (!lenisInstance) return;
        lenisInstance.raf(time);
        requestAnimationFrame(raf);
      };
      requestAnimationFrame(raf);
    }
  }

  function stopSmoothScroll() {
    if (!lenisInstance) return;
    if (window.gsap && gsapTickerCb) {
      window.gsap.ticker.remove(gsapTickerCb);
      gsapTickerCb = null;
    }
    lenisInstance.destroy();
    lenisInstance = null;
  }

  function syncLandingLifecycle() {
    const modal = document.getElementById("auth-modal");
    if (!modal) return;

    const refresh = () => {
      if (isLandingActive()) {
        startSmoothScroll();
      } else {
        stopSmoothScroll();
      }
    };

    refresh();
    if ("MutationObserver" in window) {
      const mo = new MutationObserver(refresh);
      mo.observe(modal, { attributes: true, attributeFilter: ["class", "style"] });
    }
  }

  /* --------------------------------------------------------------------------
     2. Üst İlerleme Çubuğu (#auth-modal kaydırmasına bağlı)
     -------------------------------------------------------------------------- */
  function initScrollProgress() {
    const bar = document.getElementById("pk-scroll-progress");
    const modal = document.getElementById("auth-modal");
    if (!bar || !modal) return;

    const update = () => {
      const maxScroll = modal.scrollHeight - modal.clientHeight;
      const progress =
        maxScroll > 0 ? Math.min(1, Math.max(0, modal.scrollTop / maxScroll)) : 0;
      bar.style.transform = `scaleX(${progress.toFixed(4)})`;
    };

    modal.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update, { passive: true });
    update();
  }

  /* --------------------------------------------------------------------------
     3. Blur-Fade Kinetic Hero Başlık (Kelime bazlı gecikmeli beliriş)
     -------------------------------------------------------------------------- */
  function initHeroKineticWords() {
    const h1 = document.querySelector(".pk-hero .pk-display");
    if (!h1 || h1.dataset.wordsReady === "1") return;
    h1.dataset.wordsReady = "1";

    let wordIndex = 0;
    const wrapTextNodes = (parent) => {
      const nodes = Array.from(parent.childNodes);
      nodes.forEach((node) => {
        if (node.nodeType === Node.TEXT_NODE) {
          const parts = node.textContent.split(/(\s+)/);
          const frag = document.createDocumentFragment();
          parts.forEach((part) => {
            if (!part) return;
            if (/^\s+$/.test(part)) {
              frag.appendChild(document.createTextNode(part));
            } else {
              const span = document.createElement("span");
              span.className = "pk-word";
              span.style.setProperty("--wi", `${wordIndex * 65}ms`);
              span.textContent = part;
              wordIndex += 1;
              frag.appendChild(span);
            }
          });
          parent.replaceChild(frag, node);
        } else if (node.nodeType === Node.ELEMENT_NODE) {
          wrapTextNodes(node);
        }
      });
    };

    wrapTextNodes(h1);
    requestAnimationFrame(() => {
      requestAnimationFrame(() => h1.classList.add("is-words-in"));
    });
  }

  /* --------------------------------------------------------------------------
     4. 3B Eğimli Ürün Önizlemesi + İkili Derinlikli Paralaks + Canlı Görevler
     -------------------------------------------------------------------------- */
  function initHeroPreview3D() {
    const preview = document.querySelector("#pk-landing .pk-preview");
    const win = preview && preview.querySelector(".pk-window");
    if (!preview || !win) return;

    if (!win.querySelector(".pk-window-sheen")) {
      const sheen = document.createElement("div");
      sheen.className = "pk-window-sheen";
      sheen.setAttribute("aria-hidden", "true");
      win.appendChild(sheen);
    }

    let targetX = 3;
    let targetY = -5;
    let currentX = 3;
    let currentY = -5;

    const tick = () => {
      if (isLandingActive() && root.classList.contains("pk-cine") && !reducedMotion) {
        currentX += (targetX - currentX) * 0.1;
        currentY += (targetY - currentY) * 0.1;
        win.style.setProperty("--tilt-x", `${currentX.toFixed(2)}deg`);
        win.style.setProperty("--tilt-y", `${currentY.toFixed(2)}deg`);
        preview.style.setProperty("--px-a", `${(-currentY * 1.15).toFixed(1)}px`);
        preview.style.setProperty("--py-a", `${(currentX * 1.1).toFixed(1)}px`);
        preview.style.setProperty("--px-b", `${(-currentY * 1.85).toFixed(1)}px`);
        preview.style.setProperty("--py-b", `${(currentX * 1.75).toFixed(1)}px`);
      }
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);

    preview.addEventListener("pointermove", (e) => {
      if (!isLandingActive() || !root.classList.contains("pk-cine") || reducedMotion) return;
      const r = preview.getBoundingClientRect();
      const nx = (e.clientX - r.left) / r.width - 0.5;
      const ny = (e.clientY - r.top) / r.height - 0.5;
      targetY = nx * 11;
      targetX = -ny * 9;
      win.style.setProperty("--mx", `${((e.clientX - r.left) / r.width) * 100}%`);
      win.style.setProperty("--my", `${((e.clientY - r.top) / r.height) * 100}%`);
    });

    preview.addEventListener("pointerleave", () => {
      targetX = 3;
      targetY = -5;
    });

    const syncProgress = () => {
      const allTasks = preview.querySelectorAll(".pk-wtask[data-interactive-task]");
      const done = preview.querySelectorAll('.pk-wtask[data-interactive-task][data-done="true"]').length;
      const total = allTasks.length || 3;
      const pct = Math.round(48 + (done / total) * 28);
      const xp = done * 15;
      const bar = document.getElementById("pk-hero-bar");
      const pctLabel = document.getElementById("pk-hero-pct");
      const xpBadge = document.getElementById("pk-hero-xp");
      if (bar) bar.style.width = `${pct}%`;
      if (pctLabel) pctLabel.textContent = `%${pct} doğru`;
      if (xpBadge) xpBadge.textContent = `+${xp} XP`;
    };

    preview.addEventListener("click", (e) => {
      const row = e.target.closest(".pk-wtask[data-interactive-task]");
      if (!row) return;
      const nextDone = row.getAttribute("data-done") !== "true";
      row.setAttribute("data-done", String(nextDone));
      const tickEl = row.querySelector(".pk-tick");
      if (tickEl) {
        tickEl.classList.toggle("pk-on", nextDone);
        tickEl.innerHTML = nextDone
          ? '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" style="width:10px;height:10px"><path d="M20 6 9 17l-5-5"/></svg>'
          : "";
      }
      syncProgress();
    });
  }

  /* --------------------------------------------------------------------------
     5. Canlı Sayaçlar (tabular-nums — landing.js API sayılarıyla uyumlu)
     -------------------------------------------------------------------------- */
  function parseTrNumber(str) {
    const cleaned = String(str || "").replace(/[^\d]/g, "");
    const n = Number(cleaned);
    return Number.isFinite(n) && n > 0 ? n : null;
  }

  function animateCounter(el, target) {
    if (!el || !Number.isFinite(target)) return;
    if (reducedMotion || !root.classList.contains("pk-cine")) {
      el.textContent = target.toLocaleString("tr-TR");
      return;
    }
    const startVal = Math.floor(target * 0.78);
    const duration = 1100;
    const startTime = performance.now();

    const step = (now) => {
      const t = Math.min(1, (now - startTime) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      const val = Math.round(startVal + (target - startVal) * eased);
      el.textContent = val.toLocaleString("tr-TR");
      if (t < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  function initLedgerCounters() {
    const ledger = document.querySelector("#pk-landing .pk-ledger");
    const modal = document.getElementById("auth-modal");
    if (!ledger) return;

    const ids = [
      "pk-stat-unis",
      "pk-stat-questions",
      "pk-stat-vocab",
      "pk-stat-lessons",
    ];

    let visible = false;
    let played = false;

    const run = () => {
      if (played) return;
      played = true;
      ids.forEach((id) => {
        const el = document.getElementById(id);
        const target = el && parseTrNumber(el.textContent);
        if (target) animateCounter(el, target);
      });
    };

    window.addEventListener("pk:counts-loaded", () => {
      if (visible && !played) run();
    });

    if ("IntersectionObserver" in window) {
      const io = new IntersectionObserver(
        (entries) => {
          if (entries.some((e) => e.isIntersecting)) {
            visible = true;
            run();
            io.disconnect();
          }
        },
        { root: modal || null, threshold: 0.2 }
      );
      io.observe(ledger);
    } else {
      visible = true;
      run();
    }
  }

  /* --------------------------------------------------------------------------
     6. NEXORA 5 Adımlı Parlayan Süreç Çubuğu (#pk-yontem)
     -------------------------------------------------------------------------- */
  function initStepsStepper() {
    const steps = Array.from(document.querySelectorAll("#pk-yontem .pk-step"));
    if (!steps.length) return;

    let activeIdx = 0;
    let paused = false;

    const render = (idx) => {
      activeIdx = idx;
      steps.forEach((el, i) => {
        el.classList.toggle("is-active", i === idx);
        el.classList.toggle("is-passed", i < idx);
      });
    };

    render(0);

    steps.forEach((el, i) => {
      el.addEventListener("mouseenter", () => {
        paused = true;
        render(i);
      });
      el.addEventListener("click", () => {
        paused = true;
        render(i);
      });
      el.addEventListener("mouseleave", () => {
        paused = false;
      });
    });

    if (!reducedMotion) {
      setInterval(() => {
        if (!paused && isLandingActive() && root.classList.contains("pk-cine")) {
          render((activeIdx + 1) % steps.length);
        }
      }, 2600);
    }
  }

  /* --------------------------------------------------------------------------
     7. Animated SVG Hub-to-Node Mimari Şeması (Unbbound deseni)
     -------------------------------------------------------------------------- */
  function initHubShowcase() {
    const nodes = Array.from(document.querySelectorAll(".pk-hub-node"));
    const statusText = document.getElementById("pk-hub-status-text");
    if (!nodes.length) return;

    const activate = (node) => {
      const beamId = node.dataset.beam;
      const msg = node.dataset.status;

      nodes.forEach((n) => n.classList.toggle("is-active", n === node));
      document.querySelectorAll(".pk-beam-flow").forEach((path) => {
        path.classList.toggle("is-hot", path.id === beamId);
      });
      if (statusText && msg) statusText.textContent = msg;
    };

    nodes.forEach((node) => {
      node.addEventListener("mouseenter", () => activate(node));
      node.addEventListener("click", () => activate(node));
    });

    activate(nodes[0]);
  }

  /* --------------------------------------------------------------------------
     8. Kayan Haplı Okul Seçici (landing.js olaylarıyla tam senkron)
     -------------------------------------------------------------------------- */
  function initSchoolSlidingPill() {
    const listEl = document.getElementById("pk-school-list");
    const cardEl = document.querySelector("#pk-okulun .pk-school-card");
    if (!listEl) return;

    const ensurePill = () => {
      let pill = listEl.querySelector(".pk-school-pill-bg");
      if (!pill) {
        pill = document.createElement("div");
        pill.className = "pk-school-pill-bg";
        pill.setAttribute("aria-hidden", "true");
        listEl.prepend(pill);
      }
      return pill;
    };

    const alignPill = () => {
      const active = listEl.querySelector('.pk-school-chip[aria-pressed="true"]');
      if (!active) return;
      const pill = ensurePill();
      pill.style.width = `${active.offsetWidth}px`;
      pill.style.height = `${active.offsetHeight}px`;
      pill.style.transform = `translate3d(${active.offsetLeft}px, ${active.offsetTop}px, 0)`;
      pill.style.opacity = "1";
    };

    window.addEventListener("pk:school-rendered", () => {
      requestAnimationFrame(alignPill);
    });

    window.addEventListener("pk:school-selected", () => {
      requestAnimationFrame(alignPill);
      if (cardEl && root.classList.contains("pk-cine")) {
        cardEl.classList.remove("is-switching");
        void cardEl.offsetWidth;
        cardEl.classList.add("is-switching");
      }
    });

    window.addEventListener("resize", () => requestAnimationFrame(alignPill), {
      passive: true,
    });

    requestAnimationFrame(alignPill);
  }

  /* --------------------------------------------------------------------------
     9. Tactile e-Devlet Öğrenci Belgesi Doğrulama Butonu (Upload Button v1)
     -------------------------------------------------------------------------- */
  function initTactileDocButton() {
    const btn = document.getElementById("pk-tactile-doc-btn");
    if (!btn) return;

    const fill = btn.querySelector(".pk-tactile-fill");
    const ring = btn.querySelector(".pk-ring-progress");
    const label = btn.querySelector(".pk-tactile-label");
    const meta = btn.querySelector(".pk-tactile-meta");
    const iconBox = btn.querySelector(".pk-tactile-icon");

    let busy = false;

    const setIdle = () => {
      btn.dataset.state = "idle";
      if (fill) fill.style.transform = "scaleX(0)";
      if (ring) ring.style.strokeDashoffset = "100";
      if (label) label.textContent = "Örnek öğrenci belgesi dene";
      if (meta) meta.textContent = "PDF · 1.8 MB";
      if (iconBox) {
        iconBox.innerHTML =
          '<svg class="pk-tactile-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5"/><path d="m5 12 7-7 7 7"/></svg>';
      }
    };

    setIdle();

    btn.addEventListener("click", () => {
      if (busy) return;
      if (btn.dataset.state === "done") {
        setIdle();
        return;
      }

      busy = true;
      btn.dataset.state = "uploading";
      const totalMb = 1.8;
      const duration = 1450;
      const t0 = performance.now();

      if (label) label.textContent = "Belge doğrulanıyor...";

      const frame = (now) => {
        const p = Math.min(1, (now - t0) / duration);
        const eased = 1 - Math.pow(1 - p, 2.2);

        if (fill) fill.style.transform = `scaleX(${eased.toFixed(3)})`;
        if (ring) ring.style.strokeDashoffset = String((100 - eased * 100).toFixed(1));
        if (meta) meta.textContent = `${(eased * totalMb).toFixed(1)} / 1.8 MB`;

        if (p < 1) {
          requestAnimationFrame(frame);
        } else {
          busy = false;
          btn.dataset.state = "done";
          const currentSchool =
            (document.getElementById("pk-sc-short") &&
              document.getElementById("pk-sc-short").textContent) ||
            "İTÜ";
          if (label) label.textContent = `${currentSchool} doğrulandı · 0 TL açıldı`;
          if (meta) meta.textContent = "Tekrar dene";
          if (iconBox) {
            iconBox.innerHTML =
              '<svg class="pk-tactile-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>';
          }
        }
      };

      requestAnimationFrame(frame);
    });
  }

  function boot() {
    if (!document.getElementById("pk-landing")) return;
    initScrollProgress();
    initHeroKineticWords();
    initHeroPreview3D();
    initLedgerCounters();
    initStepsStepper();
    initHubShowcase();
    initSchoolSlidingPill();
    initTactileDocButton();
    syncLandingLifecycle();
    if (window.lucide) window.lucide.createIcons();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
