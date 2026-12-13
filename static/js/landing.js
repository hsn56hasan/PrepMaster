// PrepKampüs — girişsiz ziyaretçinin gördüğü premium tanıtım sayfası (#pk-landing).
// Okul şeridi ve okul seçici /api/universities verisinden kurulur; bağlantı yoksa yerleşik liste kullanılır.
// Giriş paneli app.js'deki landingGo()/closeAuthSheet() ile açılıp kapanır.
(function () {
  "use strict";

  const FALLBACK = [
    ["itu", "İTÜ", "İTÜ Proficiency Sınavı", 60, 255, 53], ["metu", "ODTÜ", "İYS / EPE (İngilizce Yeterlik Sınavı)", 60, 145, 46],
    ["boun", "Boğaziçi", "BUEPT", 60, 210, 35], ["bilkent", "Bilkent", "PAE (Proficiency in Academic English)", 60, 180, 55],
    ["ytu", "YTÜ", "YTÜ İYS (İngilizce Yeterlik Sınavı)", 60, 150, 55], ["hacettepe", "Hacettepe", "YDYO Muafiyet ve Düzey Belirleme Sınavı", 65, 160, 70],
    ["koc", "Koç Üni", "KUEPE (Koç University English Proficiency Exam)", 60, 180, 45], ["sabanci", "Sabancı", "ELAE (English Language Assessment Exam)", 70, 190, 35],
  ];

  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  let schools = FALLBACK;

  function renderMarquee() {
    const track = $("pk-marquee");
    if (!track) return;
    const names = schools.map((s) => s[1]);
    track.innerHTML = [...names, ...names]
      .map((n, i) => `<span${i >= names.length ? ' aria-hidden="true"' : ""}>${esc(n)}</span>`).join("");
  }

  function showSchool(i) {
    const s = schools[i];
    if (!s) return;
    const list = $("pk-school-list");
    if (list) list.querySelectorAll(".pk-school-chip").forEach((b) => b.setAttribute("aria-pressed", String(Number(b.dataset.i) === i)));
    $("pk-sc-short").textContent = s[1];
    $("pk-sc-exam").textContent = s[2];
    $("pk-sc-q").textContent = s[5];
    $("pk-sc-d").textContent = s[4];
    $("pk-sc-p").textContent = s[3];
    const secWrap = $("pk-sc-sections");
    if (secWrap) {
      const secs = Array.isArray(s[6]) ? s[6] : [];
      secWrap.innerHTML = secs
        .slice(0, 5)
        .map((sec) => `<span>${esc(String(sec.name || "").replace(/\s*\([^)]*\)/g, ""))}</span>`)
        .join("");
    }
    const cta = $("pk-sc-cta");
    if (cta && cta.firstChild) cta.firstChild.textContent = `${s[1]} hazırlığına başla `;
    window.dispatchEvent(new CustomEvent("pk:school-selected", { detail: { index: i, shortName: s[1] } }));
  }

  function renderSchools() {
    const list = $("pk-school-list");
    if (!list) return;
    list.innerHTML = schools
      .map((s, i) => `<button type="button" class="pk-school-chip" data-i="${i}" aria-pressed="${i === 0}">${esc(s[1])}</button>`).join("");
    showSchool(0);
    window.dispatchEvent(new CustomEvent("pk:school-rendered"));
  }

  async function loadSchools() {
    try {
      const res = await fetch("/api/universities");
      if (!res.ok) return;
      const data = await res.json();
      const list = (Array.isArray(data) ? data : data.universities || [])
        .filter((u) => u && u.id && u.id !== "general")
        // Kısaltma ile sınav adı alt alta yazılıyor; "Ankara Üni / Ankara Üniversitesi
        // Hazırlık Muafiyet Sınavı" gibi tekrarı app.js'teki ortak yardımcı atar.
        .map((u) => {
          const kisa = u.short_name || u.name;
          const sinav = u.exam_name || u.name;
          const etiket = typeof window.sinavEtiketi === "function" ? window.sinavEtiketi(kisa, sinav) : sinav;
          return [u.id, kisa, etiket, u.passing_label || u.passing_score, u.duration_minutes, u.total_questions, u.sections || []];
        });
      if (list.length) {
        schools = list;
        renderMarquee();
        renderSchools();
      }
    } catch (_) { /* yerleşik liste kalır */ }
  }

  function formatTr(n) {
    return typeof n === "number" && Number.isFinite(n) ? n.toLocaleString("tr-TR") : null;
  }

  async function loadCounts() {
    try {
      const res = await fetch("/api/public/counts");
      if (!res.ok) return;
      const d = await res.json();
      const map = [
        ["pk-stat-unis", d.universities],
        ["pk-stat-questions", d.questions],
        ["pk-stat-vocab", d.vocabulary],
        ["pk-stat-lessons", d.lessons],
      ];
      map.forEach(([id, val]) => {
        const el = $(id);
        const formatted = formatTr(val);
        if (el && formatted) el.textContent = formatted;
      });
      window.dispatchEvent(new CustomEvent("pk:counts-loaded", { detail: d }));
    } catch (_) { /* HTML'deki yerleşik rakamlar kalır */ }
  }

  function initReveal(root) {
    // İlk ekran (hero) gözlemci beklemeden görünür; gerisi kaydırdıkça belirir
    root.querySelectorAll(".pk-hero .pk-reveal").forEach((el) => el.classList.add("is-in"));
    const els = root.querySelectorAll(".pk-reveal:not(.is-in)");
    if (!("IntersectionObserver" in window)) { els.forEach((el) => el.classList.add("is-in")); return; }
    const scroller = $("auth-modal");
    const io = new IntersectionObserver((entries) => {
      entries.forEach((en) => { if (en.isIntersecting) { en.target.classList.add("is-in"); io.unobserve(en.target); } });
    }, { root: scroller, rootMargin: "0px 0px -8% 0px" });
    els.forEach((el) => io.observe(el));
  }

  function init() {
    const root = $("pk-landing");
    if (!root) return;
    renderMarquee();
    renderSchools();
    loadSchools();
    loadCounts();
    initReveal(root);

    const modal = $("auth-modal");
    const nav = $("pk-nav");
    if (modal && nav) {
      const onScroll = () => nav.classList.toggle("is-scrolled", modal.scrollTop > 8);
      modal.addEventListener("scroll", onScroll, { passive: true });
      onScroll();
    }

    root.addEventListener("click", (e) => {
      const chip = e.target.closest(".pk-school-chip");
      if (chip) { showSchool(Number(chip.dataset.i)); return; }
      const link = e.target.closest("a[data-pk-scroll]");
      if (link) {
        const target = document.querySelector(link.getAttribute("href"));
        if (target) { e.preventDefault(); target.scrollIntoView({ behavior: "smooth", block: "start" }); }
      }
    });

    if (window.lucide) window.lucide.createIcons();
  }

  // Çerez/yerel depolama bilgilendirmesi: yalnızca zorunlu depolama kullanıldığı için tek düğmeli bilgi bandı
  const COOKIE_NOTICE_VERSION = "2026-11-25";
  function initCookieNotice() {
    const box = $("cookie-notice");
    if (!box) return;
    let seen = null;
    try { seen = localStorage.getItem("pk_cookie_notice"); } catch (_) {}
    if (seen === COOKIE_NOTICE_VERSION) return;
    box.classList.remove("hidden");
    const ok = $("cookie-notice-ok");
    if (ok) ok.addEventListener("click", () => {
      try { localStorage.setItem("pk_cookie_notice", COOKIE_NOTICE_VERSION); } catch (_) {}
      box.classList.add("hidden");
    });
  }

  function boot() { init(); initCookieNotice(); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
