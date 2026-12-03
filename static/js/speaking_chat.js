// PrepKampüs — KONUŞAN YAPAY ZEKA (konuşma alıştırması) v1.4 — kendi sekmesi, yalnız yazı
//
// Döngü: öğrenci mikrofona konuşur -> tarayıcı sesi metne çevirir (SpeechRecognition)
// -> sunucu -> EVREN -> tarayıcı robotun yanıtını seslendirir (speechSynthesis).
// SES KAYDI SUNUCUYA HİÇ GİTMİYOR: yalnızca metne çevrilmiş hali gidiyor.
//
// İKİ KİP: "exam" (robot sınav görevlisi, gerçek görevle) ve "chat" (serbest sohbet).
//
// TARAYICI DESTEĞİ: SpeechRecognition yalnızca Chrome ve Edge'de var. Olmayan tarayıcıda
// (Firefox, Safari) ekran ÇALIŞMAYA DEVAM EDER: öğrenci konuştuğunu yazarak gönderir.
// Özelliği tamamen kapatmak yerine bu yol seçildi, çünkü konuşma pratiğinin asıl değeri
// robotun soru sorup karşılık vermesi; sesi metne çevirmek yalnızca kolaylık.

const KC_ARALIK_MS = 1500;      // puanlama sorgusu aralığı
const KC_AZAMI_BEKLEME_MS = 90000;

const kcDurum = {
  oturum: null,       // session_id
  kip: "chat",
  gorev: null,
  tur: 0,
  azamiTur: 12,
  dinliyor: false,
  tanima: null,       // SpeechRecognition nesnesi
  biriken: "",        // o turda şimdiye kadar tanınan metin
  gonderiliyor: false,
  timer: null,
  bitis: 0,
  sesDestegi: false,
  tanimaDestegi: false,
};

function kcEsc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function kcEl(id) { return document.getElementById(id); }

// ---------------- tarayıcı yetenekleri ----------------

function kcTanimaSinifi() {
  return window.SpeechRecognition || window.webkitSpeechRecognition || null;
}

function kcYetenekleriOlc() {
  kcDurum.tanimaDestegi = !!kcTanimaSinifi();
  kcDurum.sesDestegi = typeof window.speechSynthesis !== "undefined";
}

// ---------------- yapay zekanın hali (yalnızca yazı) ----------------
//
// EKRANDA ROBOT YOK. Konuşan bir yüz (3B model ya da SVG silüeti) denendi ve kaldırıldı:
// Öğrencinin ekranda takip etmesi gereken şey kendi dökümü ve mikrofon düğmesi; hareketli
// bir yüz bunların ikisinden de dikkat alıyordu. Bilgi olarak taşıdığı tek şey SIRANIN
// KİMDE olduğuydu, o da aşağıdaki durum satırında yazıyor.

const KC_HAL_YAZISI = {
  konusuyor: "Yapay zeka konuşuyor",
  dinliyor: "Seni dinliyor",
  dusunuyor: "Düşünüyor",
  bos: "Hazır",
};

/// Panelin durum satırı: "bos" | "konusuyor" | "dinliyor" | "dusunuyor".
function kcHaliYaz(hal) {
  const el = kcEl("kc-hal");
  if (!el) return;
  const yazi = KC_HAL_YAZISI[hal] || KC_HAL_YAZISI.bos;
  el.dataset.hal = KC_HAL_YAZISI[hal] ? hal : "bos";
  el.innerText = yazi;
}

// Robotun konuşması. Öğrenci konuşmaya başlayınca kesilir: üst üste konuşmasınlar.
function kcSeslendir(metin) {
  if (!kcDurum.sesDestegi || !metin) return;
  try {
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(metin);
    u.lang = "en-US";
    u.rate = 0.95;
    u.onstart = () => kcHaliYaz("konusuyor");
    u.onend = () => kcHaliYaz("bos");
    u.onerror = () => kcHaliYaz("bos");
    window.speechSynthesis.speak(u);
  } catch (_) {
    kcHaliYaz("bos");
  }
}

function kcSesiKes() {
  if (!kcDurum.sesDestegi) return;
  try { window.speechSynthesis.cancel(); } catch (_) {}
}

// ---------------- ekran ----------------

// Konuşma KENDİ PANELİNDE açılıyor: sekmenin içine gömülü değil, tam ekran bir katman.
// Tam deneme sınavıyla aynı desen (static/js/full_exam.js): body'ye eklenen `fixed inset-0`
// katman + sayfa kaydırmasının kapatılması. Sebebi: konuşma sırasında ekranda dökümden,
// durum satırından ve mikrofon düğmesinden başka bir şey olmamalı; sekme menüsü ve kenar
// içerik dikkat dağıtıyor ve mikrofon düğmesi katlanan sayfada kayboluyordu.
// Katmanı açan yer artık KENDİ sekmesi: "Konuşma Pratiği" (tab-content-konusma).
const KC_KATMAN_ID = "konusma-overlay";

function kcKatman() { return kcEl(KC_KATMAN_ID); }

function kcGorunumAc() {
  kcGorunumKapat(false);
  const o = document.createElement("div");
  o.id = KC_KATMAN_ID;
  o.className = "fixed inset-0 z-50 bg-slate-50 dark:bg-slate-950 overflow-y-auto";
  document.body.appendChild(o);
  document.body.style.overflow = "hidden";
  return o;
}

function kcGorunumKapat(temizle = true) {
  if (temizle) {
    kcSesiKes();
    kcDinlemeyiDurdur();
    if (kcDurum.timer) clearTimeout(kcDurum.timer);
    kcDurum.timer = null;
    kcDurum.oturum = null;
  }
  const o = kcKatman();
  if (o) o.remove();
  document.body.style.overflow = "";
}

function kcIskelet() {
  const k = kcKatman() || kcGorunumAc();
  if (!k) return;
  const kipAdi = kcDurum.kip === "exam" ? "Sınav provası" : "Serbest sohbet";
  const gorevBaslik = kcDurum.gorev ? kcEsc(kcDurum.gorev.title || "") : "";
  k.innerHTML = `
    <div class="max-w-3xl mx-auto p-4 sm:p-6">
    <div class="bg-white dark:bg-slate-900 rounded-3xl p-6 sm:p-8 border border-slate-200 dark:border-slate-800 shadow-sm space-y-5">
      <div class="flex items-center justify-between pb-4 border-b border-slate-200 dark:border-slate-800 flex-wrap gap-2">
        <div>
          <span class="text-xs font-bold uppercase tracking-wider text-indigo-600">${kcEsc(kipAdi)}</span>
          <h3 class="text-lg font-extrabold text-slate-800 dark:text-white">Konuşan yapay zeka</h3>
          ${gorevBaslik ? `<p class="text-[11px] text-slate-500 mt-0.5">${gorevBaslik}</p>` : ""}
        </div>
        <div class="flex items-center gap-3">
          <span id="kc-tur-rozeti" class="px-3 py-1 bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-slate-800 rounded-full text-xs font-bold">
            0 / ${kcDurum.azamiTur} tur
          </span>
          <button type="button" onclick="kcCik()" class="p-2 text-slate-400 hover:text-slate-600 rounded-xl transition" title="Kapat">
            <i data-lucide="x" class="w-5 h-5"></i>
          </button>
        </div>
      </div>

      <div class="flex items-center justify-center">
        <span id="kc-hal" data-hal="bos" role="status" aria-live="polite"
              class="px-3 py-1 rounded-full bg-slate-100 dark:bg-slate-800 text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-300">Hazır</span>
      </div>

      ${kcDurum.gorev && kcDurum.gorev.instructions_tr ? `
      <div class="p-4 bg-indigo-50/50 dark:bg-slate-800 rounded-2xl border border-indigo-100 dark:border-slate-800">
        <span class="text-[11px] font-bold text-indigo-700 uppercase tracking-wider block mb-1">Görev</span>
        <p class="text-xs text-slate-700 dark:text-slate-200 leading-relaxed">${kcEsc(kcDurum.gorev.instructions_tr)}</p>
      </div>` : ""}

      <div id="kc-durum-satiri" role="status" aria-live="polite" class="hidden p-3 rounded-2xl text-xs font-bold"></div>

      <!-- Konuşma dökümü -->
      <div id="kc-dokum" class="space-y-3 max-h-80 overflow-y-auto p-1" aria-live="polite"></div>

      <!-- Öğrencinin o anda tanınan sözü -->
      <div id="kc-canli" class="hidden p-3 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-800 rounded-2xl text-xs text-slate-500 dark:text-slate-300 italic"></div>

      <!-- Konuşma tanıma yoksa yazarak gönderme -->
      <div id="kc-yazma" class="hidden space-y-2">
        <label for="kc-metin" class="text-[11px] font-bold text-slate-500 uppercase tracking-wider">Söylediğini yaz</label>
        <textarea id="kc-metin" rows="3" maxlength="2000" class="w-full p-3 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-2xl text-xs text-slate-800 dark:text-white focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500" placeholder="I think public transport in Istanbul..."></textarea>
      </div>

      <div class="flex items-center justify-between gap-3 flex-wrap pt-2">
        <button type="button" id="kc-mikrofon" onclick="kcMikrofon()" class="px-6 py-3 bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs rounded-xl shadow-lg shadow-indigo-500/25 transition flex items-center gap-2">
          <i data-lucide="mic" class="w-4 h-4"></i> <span id="kc-mikrofon-yazi">Konuşmaya başla</span>
        </button>
        <button type="button" id="kc-bitir" onclick="kcBitir()" class="px-5 py-3 bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 text-slate-700 dark:text-slate-200 font-bold text-xs rounded-xl transition flex items-center gap-2">
          <i data-lucide="square-check" class="w-4 h-4"></i> Bitir ve puanla
        </button>
      </div>

      <div id="kc-sonuc" class="hidden pt-6 border-t border-slate-200 dark:border-slate-800 space-y-4"></div>
    </div>
    </div>`;
  if (window.lucide) window.lucide.createIcons();
  if (!kcDurum.tanimaDestegi) {
    const y = kcEl("kc-yazma");
    if (y) y.classList.remove("hidden");
    const m = kcEl("kc-mikrofon-yazi");
    if (m) m.innerText = "Gönder";
    kcNot("info", "Bu tarayıcı sesi metne çeviremiyor (Chrome ve Edge'de çalışır). Söylediğini yazarak gönderebilirsin; robot yine sesli yanıt verir.");
  }
}

function kcNot(tur, metin) {
  const el = kcEl("kc-durum-satiri");
  if (!el) return;
  const stiller = {
    info: "bg-blue-50 border border-blue-200 text-blue-800",
    uyari: "bg-amber-50 border border-amber-200 text-amber-800",
    hata: "bg-rose-50 border border-rose-200 text-rose-700",
  };
  el.className = `p-3 rounded-2xl text-xs font-bold ${stiller[tur] || stiller.info}`;
  el.innerText = metin;
  el.classList.remove("hidden");
}

function kcNotuGizle() {
  const el = kcEl("kc-durum-satiri");
  if (el) el.classList.add("hidden");
}

function kcBalon(rol, metin) {
  const d = kcEl("kc-dokum");
  if (!d) return;
  const robot = rol === "robot";
  const div = document.createElement("div");
  div.className = robot ? "flex justify-start" : "flex justify-end";
  div.innerHTML = `
    <div class="max-w-md p-3 rounded-2xl text-xs leading-relaxed ${robot
      ? "bg-indigo-50 dark:bg-slate-800 border border-indigo-100 dark:border-slate-700 text-slate-800 dark:text-slate-100"
      : "bg-slate-800 dark:bg-indigo-600 text-white"}">
      <span class="block text-[10px] font-bold uppercase tracking-wider mb-1 ${robot ? "text-indigo-600 dark:text-indigo-300" : "text-slate-400 dark:text-indigo-100"}">${robot ? "Yapay zeka" : "Sen"}</span>
      ${kcEsc(metin)}
    </div>`;
  d.appendChild(div);
  d.scrollTop = d.scrollHeight;
}

function kcTurRozeti() {
  const el = kcEl("kc-tur-rozeti");
  if (el) el.innerText = `${kcDurum.tur} / ${kcDurum.azamiTur} tur`;
}

// ---------------- konuşma tanıma ----------------

function kcTanimaKur() {
  const Sinif = kcTanimaSinifi();
  if (!Sinif) return null;
  const t = new Sinif();
  t.lang = "en-US";
  t.continuous = true;
  t.interimResults = true;
  t.onresult = (e) => {
    let kesin = "", gecici = "";
    for (let i = e.resultIndex; i < e.results.length; i++) {
      const p = e.results[i][0].transcript;
      if (e.results[i].isFinal) kesin += p + " ";
      else gecici += p;
    }
    if (kesin) kcDurum.biriken = (kcDurum.biriken + " " + kesin).trim();
    const c = kcEl("kc-canli");
    if (c) {
      const hepsi = (kcDurum.biriken + " " + gecici).trim();
      c.innerText = hepsi || "Dinliyorum...";
      c.classList.remove("hidden");
    }
  };
  t.onerror = (e) => {
    const hata = (e && e.error) || "";
    // "no-speech" ve "aborted" olagan: kullanici konusmadi ya da biz durdurduk.
    if (!hata || ["no-speech", "aborted"].includes(hata)) return;
    // KALICI hatalar: mikrofon izni yok ya da ses yakalanamiyor. Bu durumda dinlemeyi
    // BIRAKMAK gerekiyor; yoksa robot "seni dinliyor" diyip bekliyor, dugme "Bitirdim,
    // gonder" yaziyor ve ogrenci bos bir mikrofona konusuyor.
    const kaliciHatalar = ["not-allowed", "service-not-allowed", "audio-capture"];
    if (kaliciHatalar.includes(hata)) {
      kcDinlemeyiDurdur();
      kcDurum.tanimaDestegi = false;
      const y = kcEl("kc-yazma");
      if (y) y.classList.remove("hidden");
      const m = kcEl("kc-mikrofon-yazi");
      if (m) m.innerText = "Gönder";
      kcNot("uyari", hata === "not-allowed" || hata === "service-not-allowed"
        ? "Mikrofon izni verilmedi. Tarayıcı adres çubuğundaki kilit simgesinden izni açabilir ya da söylediğini yazarak gönderebilirsin."
        : "Mikrofona ulaşılamadı. Başka bir uygulama kullanıyor olabilir; söylediğini yazarak da gönderebilirsin.");
      return;
    }
    kcNot("uyari", "Mikrofon dinlenemedi: " + hata + ". Tekrar deneyebilirsin.");
  };
  t.onend = () => {
    // continuous=true olsa bile tarayici kendiliginden bitirebiliyor; dinlemeye devam
    // ediyorsak yeniden baslat, yoksa dokun.
    if (kcDurum.dinliyor) {
      try { t.start(); } catch (_) {}
    }
  };
  return t;
}

function kcDinlemeyiBaslat() {
  if (!kcDurum.tanima) kcDurum.tanima = kcTanimaKur();
  if (!kcDurum.tanima) return false;
  kcDurum.biriken = "";
  kcDurum.dinliyor = true;
  kcSesiKes();  // robot konusuyorsa kesilsin, ustune konusmasinlar
  kcHaliYaz("dinliyor");
  try { kcDurum.tanima.start(); } catch (_) {}
  const b = kcEl("kc-mikrofon");
  const y = kcEl("kc-mikrofon-yazi");
  if (b) b.className = "px-6 py-3 bg-rose-600 hover:bg-rose-700 text-white font-bold text-xs rounded-xl shadow-lg shadow-rose-500/30 transition flex items-center gap-2";
  if (y) y.innerText = "Bitirdim, gönder";
  const c = kcEl("kc-canli");
  if (c) {
    c.innerText = "Dinliyorum...";
    c.classList.remove("hidden");
  }
  return true;
}

function kcDinlemeyiDurdur() {
  if (kcDurum.dinliyor) kcHaliYaz("bos");
  kcDurum.dinliyor = false;
  if (kcDurum.tanima) {
    try { kcDurum.tanima.stop(); } catch (_) {}
  }
  const b = kcEl("kc-mikrofon");
  const y = kcEl("kc-mikrofon-yazi");
  if (b) b.className = "px-6 py-3 bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs rounded-xl shadow-lg shadow-indigo-500/25 transition flex items-center gap-2";
  if (y) y.innerText = kcDurum.tanimaDestegi ? "Konuşmaya başla" : "Gönder";
  const c = kcEl("kc-canli");
  if (c) c.classList.add("hidden");
}

// ---------------- sunucu ----------------

async function kcBaslat(kip, taskId) {
  kcYetenekleriOlc();
  kcDurum.kip = kip === "exam" ? "exam" : "chat";
  kcDurum.gorev = null;
  kcDurum.tur = 0;
  kcDurum.oturum = null;
  kcGorunumAc();
  kcIskelet();
  kcNot("info", "Hazırlanıyor...");
  try {
    const res = await fetch("/api/speaking/chat/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        mode: kcDurum.kip,
        task_id: taskId || null,
        level: window.appState?.currentLevel || "B2",
        university_id: window.appState?.currentUniversity?.id || "general",
      }),
    });
    const d = await res.json().catch(() => ({}));
    if (!res.ok) {
      kcNot("hata", (d && typeof d.detail === "string") ? d.detail
        : (d && d.detail && d.detail.message) ? d.detail.message
          : "Konuşma başlatılamadı.");
      return;
    }
    kcDurum.oturum = d.session_id;
    kcDurum.gorev = d.task || null;
    kcDurum.azamiTur = d.max_turns || 12;
    kcIskelet();
    kcNotuGizle();
    if (!d.evren_connected) {
      kcNot("uyari", "Yapay zeka şu an bağlı değil; robot hazır cümlelerle devam eder.");
    }
    kcBalon("robot", d.robot_text);
    kcSeslendir(d.robot_text);
    kcTurRozeti();
  } catch (_) {
    kcNot("hata", "Bağlantı kurulamadı. İnternetini kontrol edip tekrar dene.");
  }
}

async function kcTurGonder(metin) {
  if (!kcDurum.oturum || kcDurum.gonderiliyor) return;
  const soz = (metin || "").trim();
  if (!soz) {
    kcNot("uyari", "Söylediğin anlaşılamadı. Mikrofona biraz daha yakın ve net konuşmayı dene.");
    return;
  }
  kcDurum.gonderiliyor = true;
  kcBalon("ogrenci", soz);
  kcNotuGizle();
  kcHaliYaz("dusunuyor");
  try {
    const res = await fetch("/api/speaking/chat/turn", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: kcDurum.oturum, text: soz }),
    });
    const d = await res.json().catch(() => ({}));
    if (!res.ok) {
      kcHaliYaz("bos");
      kcNot("uyari", (d && typeof d.detail === "string") ? d.detail : "Yanıt alınamadı.");
      return;
    }
    kcDurum.tur = d.turn_count || kcDurum.tur + 1;
    kcTurRozeti();
    kcBalon("robot", d.robot_text);
    kcSeslendir(d.robot_text);
    if (d.fallback) {
      kcNot("uyari", "Yapay zekaya ulaşılamadı; robot hazır bir cümleyle devam etti.");
    }
    if (d.limit_reached) {
      kcNot("info", "Tur sınırına ulaştın. Şimdi konuşmayı bitirip puanını alabilirsin.");
    }
  } catch (_) {
    kcHaliYaz("bos");
    kcNot("hata", "Bağlantı koptu. Tekrar dene.");
  } finally {
    kcDurum.gonderiliyor = false;
  }
}

function kcMikrofon() {
  if (!kcDurum.oturum) return;
  if (!kcDurum.tanimaDestegi) {
    const ta = kcEl("kc-metin");
    const soz = ta ? ta.value : "";
    if (ta) ta.value = "";
    kcTurGonder(soz);
    return;
  }
  if (kcDurum.dinliyor) {
    const soz = kcDurum.biriken;
    kcDinlemeyiDurdur();
    kcTurGonder(soz);
  } else {
    if (!kcDinlemeyiBaslat()) {
      kcNot("hata", "Mikrofon başlatılamadı.");
    }
  }
}

async function kcBitir() {
  if (!kcDurum.oturum) return;
  kcDinlemeyiDurdur();
  kcSesiKes();
  const b = kcEl("kc-bitir");
  if (b) b.disabled = true;
  kcHaliYaz("dusunuyor");
  kcNot("info", "Konuşman puanlanıyor...");
  try {
    const res = await fetch(`/api/speaking/chat/${encodeURIComponent(kcDurum.oturum)}/finish`, {
      method: "POST", headers: { "Content-Type": "application/json" },
    });
    const d = await res.json().catch(() => ({}));
    if (!res.ok) {
      kcNot("uyari", (d && typeof d.detail === "string") ? d.detail : "Puanlanamadı.");
      if (b) b.disabled = false;
      return;
    }
    if (d.scoring_pending) {
      kcSorgulamayaBasla(kcDurum.oturum);
    } else {
      kcSonucCiz(d);
    }
  } catch (_) {
    kcNot("hata", "Bağlantı kurulamadı.");
    if (b) b.disabled = false;
  }
}

function kcSorgulamayaBasla(sid) {
  kcDurum.bitis = Date.now() + KC_AZAMI_BEKLEME_MS;
  if (kcDurum.timer) clearTimeout(kcDurum.timer);
  kcDurum.timer = setTimeout(() => kcSorgula(sid), KC_ARALIK_MS);
}

async function kcSorgula(sid) {
  if (sid !== kcDurum.oturum) return;
  try {
    const res = await fetch(`/api/speaking/chat/${encodeURIComponent(sid)}`);
    if (sid !== kcDurum.oturum) return;
    if (res.status === 404 || res.status === 401) return;
    if (res.ok) {
      const d = await res.json();
      if (sid !== kcDurum.oturum) return;
      if (d.status !== "scoring") {
        kcSonucCiz(d);
        return;
      }
    }
  } catch (_) { /* geçici hata: döngü sürer */ }
  if (Date.now() > kcDurum.bitis) {
    kcNot("uyari", "Puanlama zamanında gelmedi. Biraz sonra Konuşma geçmişinden bakabilirsin.");
    return;
  }
  kcDurum.timer = setTimeout(() => kcSorgula(sid), KC_ARALIK_MS);
}

function kcSonucCiz(d) {
  const s = d.result || {};
  const kutu = kcEl("kc-sonuc");
  if (!kutu) return;
  const evrenle = d.scorer === "evren";
  const gecti = !!s.is_passing;
  const puan = typeof s.overall_score === "number" ? s.overall_score : null;
  const olcutler = [
    ["Akıcılık", s.fluency_score],
    ["Telaffuz", s.pronunciation_score],
    ["Kelime", s.lexical_score],
    ["Dilbilgisi", s.grammar_score],
  ].filter((x) => typeof x[1] === "number");
  const guclu = Array.isArray(s.strengths_tr) ? s.strengths_tr : [];
  const gelistir = Array.isArray(s.improvements_tr) ? s.improvements_tr : [];
  const duzeltme = Array.isArray(s.corrections) ? s.corrections : [];

  kutu.innerHTML = `
    <div class="p-3 rounded-2xl text-xs font-bold ${evrenle
      ? "bg-slate-50 border border-slate-200 text-slate-600"
      : "bg-amber-50 border border-amber-200 text-amber-800"}">
      ${evrenle ? "Bu puan EVREN dil modeli değerlendirmesidir."
    : "Yapay zeka değerlendirmesi alınamadı; aşağıdaki puan kural tabanlı puanlayıcıdan geldi."}
    </div>

    <div class="p-6 bg-gradient-to-r ${gecti ? "from-emerald-900 to-slate-900" : "from-indigo-900 to-slate-900"} text-white rounded-3xl shadow-lg flex flex-col sm:flex-row items-center justify-between gap-6">
      <div>
        <span class="px-3 py-1 rounded-full text-xs font-extrabold ${gecti
      ? "bg-emerald-500/30 text-emerald-300 border border-emerald-400/30"
      : "bg-blue-500/30 text-blue-200 border border-blue-400/30"} uppercase">
          ${gecti ? "✓ Muafiyet Barajını Geçti" : "Baraj altında"}
        </span>
        <h3 class="text-2xl font-black mt-2">Konuşma Puanı: ${puan === null ? "-" : puan} / 100</h3>
        <p class="text-xs text-slate-300 mt-1">
          Tahmini CEFR: <strong class="text-white">${kcEsc(s.estimated_cefr || s.cefr_level || "-")}</strong>
          ${typeof s.word_count === "number" ? ` • ${s.word_count} kelime` : ""}
          ${typeof s.speaking_rate_wpm === "number" ? ` • ${s.speaking_rate_wpm} kelime/dk` : ""}
        </p>
      </div>
      <div class="text-center sm:text-right shrink-0">
        <div class="text-4xl font-black ${gecti ? "text-emerald-400" : "text-blue-300"}">${puan === null ? "-" : puan}</div>
        <span class="text-[11px] text-slate-400 uppercase tracking-widest font-bold">Toplam</span>
      </div>
    </div>

    ${olcutler.length ? `
    <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
      ${olcutler.map(([ad, p]) => `
        <div class="p-4 bg-slate-50 border border-slate-200 rounded-2xl">
          <span class="text-[10px] font-bold uppercase text-slate-400 block mb-1">${kcEsc(ad)}</span>
          <span class="text-lg font-black text-slate-800">${p} / 25</span>
        </div>`).join("")}
    </div>` : ""}

    ${duzeltme.length ? `
    <div class="p-4 bg-blue-50/70 border border-blue-200 rounded-2xl space-y-2">
      <h4 class="text-xs font-extrabold text-blue-900">Söylediğin → Daha iyisi</h4>
      <ul class="space-y-1.5">
        ${duzeltme.map((x) => `
          <li class="text-xs text-slate-700">
            <span class="line-through text-slate-400">${kcEsc(x.said)}</span>
            <span class="font-bold text-blue-900"> → ${kcEsc(x.better)}</span>
          </li>`).join("")}
      </ul>
    </div>` : ""}

    <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
      <div class="p-5 bg-emerald-50 border border-emerald-200 rounded-2xl space-y-2">
        <h4 class="text-xs font-extrabold text-emerald-900">Güçlü yönlerin</h4>
        <ul class="text-xs text-emerald-800 space-y-1.5 list-disc list-inside">
          ${guclu.map((x) => `<li>${kcEsc(x)}</li>`).join("") || "<li>-</li>"}
        </ul>
      </div>
      <div class="p-5 bg-amber-50 border border-amber-200 rounded-2xl space-y-2">
        <h4 class="text-xs font-extrabold text-amber-900">Geliştirilecek noktalar</h4>
        <ul class="text-xs text-amber-800 space-y-1.5 list-disc list-inside">
          ${gelistir.map((x) => `<li>${kcEsc(x)}</li>`).join("") || "<li>-</li>"}
        </ul>
      </div>
    </div>

    <div class="flex items-center gap-3 flex-wrap">
      <button type="button" onclick="kcBaslat('${kcDurum.kip}', ${kcDurum.gorev ? `'${kcEsc(kcDurum.gorev.id || "")}'` : "null"})" class="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs rounded-xl transition">
        Yeni konuşma
      </button>
      <button type="button" onclick="kcCik()" class="px-5 py-2.5 bg-slate-100 hover:bg-slate-200 text-slate-700 font-bold text-xs rounded-xl transition">
        Kapat
      </button>
    </div>`;
  kutu.classList.remove("hidden");
  kcHaliYaz("bos");
  kcNotuGizle();
  const m = kcEl("kc-mikrofon");
  if (m) m.disabled = true;
  const b = kcEl("kc-bitir");
  if (b) b.disabled = true;
  if (typeof d.daily_quota === "object" && d.daily_quota && window.aiQuotaLineHtml) {
    const ek = document.createElement("div");
    ek.innerHTML = window.aiQuotaLineHtml(d.daily_quota);
    kutu.appendChild(ek);
  }
  if (window.lucide) window.lucide.createIcons();
}

function kcCik() {
  kcGorunumKapat();
  // Panel kapanirken hub'i tazele: ogrenci gunluk hakkini harcamis olabilir.
  if (window.loadSpeakingHub) window.loadSpeakingHub();
}

window.kcBaslat = kcBaslat;
window.kcMikrofon = kcMikrofon;
window.kcBitir = kcBitir;
window.kcCik = kcCik;
