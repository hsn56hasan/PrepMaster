// PrepKampüs AI Writing & Essay Evaluator

const AI_ESSAY_PROMPTS = [
  {
    id: "boun_p1",
    university: "Boğaziçi BUEPT",
    title: "Artificial Intelligence in Medicine: Benefits vs. Ethical Dilemmas",
    promptText: "Some argue that autonomous AI diagnostics undermine human clinical care, while others claim their efficiency saves lives. Discuss both views and state your own opinion."
  },
  {
    id: "itu_p1",
    university: "İTÜ Proficiency",
    title: "Transition to Renewable Energy: Causes and Environmental Impacts",
    promptText: "Explain the fundamental causes driving the global shift from fossil fuels to renewable sources and analyze its potential impact on modern urban engineering."
  },
  {
    id: "metu_p1",
    university: "ODTÜ EPE",
    title: "Urban Architecture and Climate Change Adaptation",
    promptText: "To what extent can bioclimatic urban architecture and green roofs mitigate the severe effects of urban heat islands in developing megacities?"
  },
  {
    id: "custom",
    university: "Serbest Konu",
    title: "Kendi Belirlediğiniz Bir Konuda Essay Yazın",
    promptText: "Hazırlık sınavınızda çıkmasını beklediğiniz herhangi bir konuyu yazıp yapay zekaya puanlatabilirsiniz."
  }
];

function initAIWritingEvaluator() {
  const container = document.getElementById("ai-writing-evaluator-section");
  if (!container) return;

  // Kurulum koruması: app.js switchTab('writing') bu işlevi KOŞULSUZ çağırıyor (ve
  // reloadUserData da switchTab'a düşüyor). Kutuyu her seferinde sıfırdan yazmak öğrencinin
  // yazdığı metni ve ekrandaki sonucu siliyordu; arka plan sorgusunun yazacağı yer de kalmazdı.
  //
  // Koruma KULLANICIYA BAĞLI olmak zorunda. Yalnızca "kurulmuş mu" diye bakmak, paylaşılan bir
  // bilgisayarda (yurt, laboratuvar, sınıf) ikinci öğrenciye birincinin kompozisyon metnini,
  // puanını ve kalan günlük hakkını gösteriyordu: oturum düşünce giriş paneli sayfayı
  // YENİLEMEDEN açılıyor (static/js/auth_fetch.js) ve submitLogin de yenilemiyor
  // (static/js/app.js); yalnızca logoutUser reload ediyor.
  const uid = String(window.appState?.currentUser?.id ?? "");
  if (container.dataset.ready === "1" && container.dataset.uid === uid) {
    if (window.lucide) window.lucide.createIcons();
    return;
  }
  if (container.dataset.ready === "1") {
    // Kullanıcı değişti: süren sorguyu durdur, hatırlanan kimliği at, kutuyu sıfırdan kur.
    aiEvalDurdur();
    aiEvalKaydet(null);
  }

  container.innerHTML = `
    <div class="bg-gradient-to-br from-indigo-900 via-slate-900 to-blue-950 text-white rounded-3xl p-6 sm:p-8 shadow-xl relative overflow-hidden">
      <div class="max-w-2xl">
        <span class="px-3 py-1 bg-blue-500/30 text-blue-200 border border-blue-400/30 rounded-full text-xs font-bold uppercase tracking-wider inline-flex items-center gap-1.5 mb-3">
          <i data-lucide="sparkles" class="w-3.5 h-3.5 text-blue-300"></i> Yapay Zeka Destekli
        </span>
        <h2 class="text-2xl sm:text-3xl font-extrabold tracking-tight mb-2">
          Akıllı Essay Değerlendirici & Puanlama Motoru
        </h2>
        <p class="text-xs text-slate-300 leading-relaxed">
          Yazdığınız kompozisyonu (Opinion, Cause-Effect vb.) Boğaziçi, İTÜ ve ODTÜ muafiyet kriterlerine göre anında puanlatın; CEFR seviyenizi, kelime çeşitliliğinizi ve Türkçe düzeltme önerilerinizi görün.
        </p>
      </div>
    </div>

    <!-- Editör Alanı -->
    <div class="bg-white rounded-3xl p-6 sm:p-8 border border-slate-200/80 shadow-sm space-y-6">
      <!-- Konu Seçici -->
      <div>
        <label class="block text-xs font-extrabold text-slate-700 uppercase tracking-wider mb-2">
          1. Hedef Sınav Konusu Seçin:
        </label>
        <select id="ai-essay-prompt-select" onchange="onSelectEssayPrompt(this.value)" class="w-full p-3.5 bg-slate-50 border border-slate-200 rounded-2xl text-xs font-bold text-slate-700 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500">
          ${AI_ESSAY_PROMPTS.map(p => `
            <option value="${p.id}">[${p.university}] ${p.title}</option>
          `).join('')}
        </select>
        <p id="ai-essay-prompt-text" class="mt-2 text-xs text-slate-500 italic bg-blue-50/60 p-3 rounded-xl border border-blue-100">
          ${AI_ESSAY_PROMPTS[0].promptText}
        </p>
      </div>

      <!-- Essay Metin Editörü -->
      <div class="space-y-2">
        <div class="flex items-center justify-between">
          <label class="text-xs font-extrabold text-slate-700 uppercase tracking-wider">
            2. Kompozisyonunuzu Yazın (İdeal: 250 - 350 Kelime):
          </label>
          <div class="flex items-center gap-2">
            <span id="essay-word-count-badge" class="px-3 py-1 bg-slate-100 text-slate-600 font-mono text-xs font-bold rounded-lg border border-slate-200">
              0 / 250 kelime
            </span>
          </div>
        </div>

        <!-- Dosyadan yükle: yalnızca fotoğraf (JPG/PNG/WEBP) veya PDF -->
        <div id="essay-upload-box" class="p-4 rounded-2xl border border-dashed border-slate-300 bg-slate-50/70 space-y-3">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div class="flex items-start gap-3">
              <div class="w-10 h-10 rounded-xl bg-blue-100 text-blue-700 flex items-center justify-center shrink-0">
                <i data-lucide="file-up" class="w-5 h-5"></i>
              </div>
              <div>
                <div class="text-xs font-extrabold text-slate-800">Kağıda yazdın mı? Fotoğrafını veya PDF'ini yükle</div>
                <p class="text-[11px] text-slate-500 mt-0.5">Yalnızca fotoğraf (JPG, PNG, WEBP) veya PDF, en fazla 10 MB. Metin okunup aşağıdaki kutuya yazılır; puanlamadan önce kontrol et.</p>
              </div>
            </div>
            <label for="essay-file-input" class="shrink-0 px-4 py-2.5 bg-white hover:bg-slate-100 border border-slate-300 text-slate-700 font-bold text-xs rounded-xl cursor-pointer transition inline-flex items-center gap-2">
              <i data-lucide="upload" class="w-4 h-4"></i> Dosya seç
            </label>
            <input type="file" id="essay-file-input" class="hidden"
                   accept="image/jpeg,image/png,image/webp,application/pdf,.jpg,.jpeg,.png,.webp,.pdf"
                   onchange="handleEssayFileSelect(event)">
          </div>
          <div id="essay-upload-status" class="hidden text-xs font-semibold rounded-xl p-3" role="status" aria-live="polite"></div>
        </div>

        <textarea id="ai-essay-input" oninput="updateEssayWordCount(this.value)" rows="12" class="w-full p-4 text-xs font-serif leading-relaxed text-slate-800 bg-slate-50 border border-slate-200 rounded-2xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500 placeholder:text-slate-400" placeholder="Write your essay here with clear paragraphs (Introduction, Body 1, Body 2, Conclusion)..."></textarea>
      </div>

      <!-- Değerlendir Butonu -->
      <div class="flex items-center justify-between pt-2">
        <span class="text-xs text-slate-400">
          * Kompozisyonunuz akademik kriterlere (Task Achievement, Cohesion, Vocabulary, Grammar) göre taranır.
        </span>
        <button id="ai-eval-btn" onclick="submitEssayForEvaluation()" class="px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white font-bold text-xs rounded-xl shadow-lg shadow-blue-500/25 transition flex items-center gap-2">
          <i data-lucide="cpu" class="w-4 h-4"></i> Yapay Zeka ile Analiz Et
        </button>
      </div>

      <!-- SONUÇ PANELİ -->
      <div id="ai-eval-results-container" class="hidden pt-6 border-t border-slate-200 space-y-6">
        <!-- JS renderAIEvaluationResults() -->
      </div>
    </div>
  `;

  container.dataset.ready = "1";
  container.dataset.uid = uid;
  if (window.lucide) window.lucide.createIcons();

  // Sayfa yenilendiğinde ya da sekmeden çıkıp dönüldüğünde süren değerlendirmeyi sürdür:
  // EVREN 38-60 saniye sürüyor, bu sürede sayfa yenilenirse sonuç kaybolmasın.
  const kalanId = aiEvalOku();
  if (kalanId) aiEvalSurdur(kalanId);
}

// --- Essay dosya yükleme: yalnızca fotoğraf veya PDF ---
const ESSAY_UPLOAD_MAX_BYTES = 10 * 1024 * 1024;
const ESSAY_IMAGE_TYPES = { "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp" };
const TESSERACT_SRC = "https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/dist/tesseract.min.js";

function setEssayUploadStatus(kind, html) {
  const el = document.getElementById("essay-upload-status");
  if (!el) return;
  const styles = {
    info: "bg-blue-50 text-blue-800 border border-blue-200",
    ok: "bg-emerald-50 text-emerald-800 border border-emerald-200",
    error: "bg-rose-50 text-rose-700 border border-rose-200",
  };
  el.className = `text-xs font-semibold rounded-xl p-3 ${styles[kind] || styles.info}`;
  el.innerHTML = html;
  el.classList.remove("hidden");
}

// ---- Yapay zeka değerlendirmesi: hata kutusu ve günlük hak satırı (speaking.js de kullanır) ----
// Sunucu girişsiz isteğe 401, günlük hak dolunca 429 döner; bu yanıtlar sonuç gibi çizilmemeli.
function aiEvalErrorHtml(status, detail) {
  let msg = detail || "Değerlendirme şu an yapılamadı. Biraz sonra tekrar dene.";
  if (status === 401) msg = "Oturumun sona ermiş. Değerlendirme için tekrar giriş yap.";
  const title = status === 429 ? "Bugünkü hakkın doldu" : "Değerlendirme yapılamadı";
  return `<div class="p-5 bg-amber-50 border border-amber-200 rounded-2xl flex items-start gap-3">
      <i data-lucide="${status === 429 ? "clock" : "alert-triangle"}" class="w-5 h-5 text-amber-600 shrink-0 mt-0.5"></i>
      <div><div class="text-sm font-black text-amber-800">${title}</div>
      <p class="text-xs text-amber-800 mt-1">${escapeEssayHtml(msg)}</p></div>
    </div>`;
}

function aiQuotaLineHtml(q) {
  if (!q || typeof q.remaining !== "number") return "";
  return `<p class="text-[11px] text-slate-500 text-center">Bugün kalan değerlendirme hakkın: <strong>${q.remaining} / ${q.limit}</strong>. Haklar gece yarısı yenilenir.</p>`;
}
window.aiEvalErrorHtml = aiEvalErrorHtml;
window.aiQuotaLineHtml = aiQuotaLineHtml;

function escapeEssayHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// Dosyanın gerçekten PDF / JPG / PNG / WEBP olup olmadığını ilk baytlarından anlar (uzantıya güvenmez).
async function detectEssayFileKind(file) {
  const b = new Uint8Array(await file.slice(0, 12).arrayBuffer());
  const ascii = (from, to) => String.fromCharCode(...b.slice(from, to));
  if (ascii(0, 5) === "%PDF-") return "pdf";
  if (b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) return "image";
  if (b[0] === 0x89 && ascii(1, 4) === "PNG") return "image";
  if (ascii(0, 4) === "RIFF" && ascii(8, 12) === "WEBP") return "image";
  return null;
}

function loadTesseract() {
  if (window.Tesseract) return Promise.resolve(window.Tesseract);
  if (window._tesseractLoading) return window._tesseractLoading;
  window._tesseractLoading = new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = TESSERACT_SRC;
    s.async = true;
    s.onload = () => (window.Tesseract ? resolve(window.Tesseract) : reject(new Error("tesseract")));
    s.onerror = () => { window._tesseractLoading = null; reject(new Error("tesseract")); };
    document.head.appendChild(s);
  });
  return window._tesseractLoading;
}

function putEssayText(text) {
  const input = document.getElementById("ai-essay-input");
  if (!input) return;
  input.value = text;
  updateEssayWordCount(text);
  input.focus();
}

async function handleEssayFileSelect(event) {
  const input = event.target;
  const file = input.files && input.files[0];
  input.value = ""; // aynı dosya yeniden seçilebilsin
  if (!file) return;

  if (file.size > ESSAY_UPLOAD_MAX_BYTES) {
    setEssayUploadStatus("error", "Dosya en fazla 10 MB olabilir.");
    return;
  }
  const kind = await detectEssayFileKind(file);
  const declaredOk = file.type === "application/pdf" || ESSAY_IMAGE_TYPES[file.type] || /\.(pdf|jpe?g|png|webp)$/i.test(file.name);
  if (!kind || !declaredOk) {
    setEssayUploadStatus("error", "Yalnızca fotoğraf (JPG, PNG, WEBP) veya PDF yükleyebilirsiniz.");
    return;
  }

  const name = escapeEssayHtml(file.name);
  if (kind === "pdf") {
    setEssayUploadStatus("info", `<span class="animate-pulse">${name} okunuyor...</span>`);
    try {
      const fd = new FormData();
      fd.append("file", file, file.name);
      const res = await fetch("/api/writing/extract-pdf", { method: "POST", body: fd });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || "PDF okunamadı.");
      putEssayText(data.text);
      setEssayUploadStatus("ok", `${name}: ${data.word_count} kelime okundu. Metni kontrol edip <strong>Yapay Zeka ile Analiz Et</strong>'e bas.`);
    } catch (err) {
      setEssayUploadStatus("error", escapeEssayHtml(err.message || "PDF okunamadı."));
    }
    return;
  }

  // Fotoğraf: yazı tarayıcıda okunur, fotoğraf sunucuya gönderilmez.
  setEssayUploadStatus("info", `<span class="animate-pulse">${name}: yazı tanıma hazırlanıyor (ilk seferde birkaç saniye sürebilir)...</span>`);
  let worker;
  try {
    const T = await loadTesseract();
    worker = await T.createWorker("eng", 1, {
      logger: (m) => {
        if (m.status === "recognizing text") {
          setEssayUploadStatus("info", `${name}: yazı okunuyor... %${Math.round((m.progress || 0) * 100)}`);
        }
      },
    });
    const { data } = await worker.recognize(file);
    const text = (data.text || "").replace(/[ \t]+\n/g, "\n").replace(/\n{3,}/g, "\n\n").trim();
    const words = text.match(/\b[A-Za-z0-9'-]+\b/g) || [];
    if (words.length < 5) {
      setEssayUploadStatus("error", "Fotoğrafta okunabilir İngilizce metin bulunamadı. Daha net, düz ve iyi ışıklı bir fotoğraf deneyin.");
      return;
    }
    putEssayText(text);
    setEssayUploadStatus("ok", `${name}: ${words.length} kelime okundu. El yazısında tanıma hataları olabilir; metni kontrol edip düzelttikten sonra puanlat.`);
  } catch (err) {
    console.error("Essay OCR error:", err);
    setEssayUploadStatus("error", "Fotoğraf okunamadı. İnternet bağlantını kontrol et ya da metni kutuya yaz.");
  } finally {
    if (worker) worker.terminate();
  }
}

function onSelectEssayPrompt(promptId) {
  const p = AI_ESSAY_PROMPTS.find(x => x.id === promptId);
  const el = document.getElementById("ai-essay-prompt-text");
  if (p && el) {
    el.innerText = p.promptText;
  }
}

function updateEssayWordCount(val) {
  const words = val.trim().match(/\b[A-Za-z0-9'-]+\b/g) || [];
  const badge = document.getElementById("essay-word-count-badge");
  if (badge) {
    badge.innerText = `${words.length} / 250 kelime`;
    if (words.length >= 250) {
      badge.className = "px-3 py-1 bg-emerald-50 text-emerald-700 font-mono text-xs font-bold rounded-lg border border-emerald-200";
    } else {
      badge.className = "px-3 py-1 bg-slate-100 text-slate-600 font-mono text-xs font-bold rounded-lg border border-slate-200";
    }
  }
}

// ---------------- Arka plan değerlendirmesi (EVREN) ----------------
// Sunucu kural tabanlı puanı HEMEN döner; EVREN değerlendirmesi 38-60 saniye sonra hazır olur
// (ölçüm: backend/evren.py). Bu yüzden sonuç İKİ AŞAMADA çizilir.
//
// İlk aşamada BARAJ KARARI GÖSTERİLMEZ. Sebebi: ön puan 72 iken EVREN puanı 65 çıkabilir; o zaman
// ekran "Muafiyet Barajını Geçti" yeşilinden "Barajın Altında Kaldı" kırmızısına atlardı ve öğrenci
// neyin değiştiğini anlamazdı. Baraj yalnızca kesin sonuçta çiziliyor, puan değişimi de ekranda
// kalıcı olarak yazılıyor.
// EVREN'in ürettiği Türkçe geri bildirim ve metinden çıkmış kelime parçaları innerHTML'e giriyor.
// Model çıktısı öğrencinin YAZDIĞI metinden etkileniyor: kompozisyona HTML gömüp modelin onu
// yankılamasını sağlamak mümkün. Kaçırmadan basmak kendi kendine XSS'e kapı açardı.
// Bu işlev app.js'teki escHtml ile aynı işi yapıyor ama burada yerel: güvenlik denetimi
// betik yükleme sırasına bağlı olmamalı (app.js bu dosyadan SONRA yükleniyor).
function aiEsc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

const AI_EVAL_ARALIK_MS = 3000;
// Sunucudaki bayatlık eşiğiyle aynı sabit: backend/app.py EVREN_BAYATLIK_SN = 150.
const AI_EVAL_AZAMI_MS = 150000;
const AI_EVAL_STORE_KEY = "prepmaster_writing_eval";
const AI_EVAL_HATIRLAMA_MS = 15 * 60 * 1000;

let aiEvalAktifId = null;
let aiEvalTimer = null;
let aiEvalBitisAni = 0;

function aiEvalDurdur() {
  if (aiEvalTimer) clearTimeout(aiEvalTimer);
  aiEvalTimer = null;
  aiEvalAktifId = null;
}

function aiEvalKaydet(id) {
  try {
    if (id) {
      // uid de yazılır: paylaşılan bir tarayıcıda başka öğrenci giriş yaparsa önceki kimlik
      // sürdürülmeye çalışılmasın. (Sunucu sahipliği zaten denetliyor ve 404 veriyor; bu
      // kontrol gereksiz bir istekten ve yanlış yazılmış bir "sürdürülüyor" halinden kurtarıyor.)
      localStorage.setItem(AI_EVAL_STORE_KEY, JSON.stringify({
        id: id, t: Date.now(), uid: String(window.appState?.currentUser?.id ?? ""),
      }));
    } else {
      localStorage.removeItem(AI_EVAL_STORE_KEY);
    }
  } catch (_) {}
}

function aiEvalOku() {
  try {
    const raw = localStorage.getItem(AI_EVAL_STORE_KEY);
    if (!raw) return null;
    const d = JSON.parse(raw);
    if (!d || !d.id || Date.now() - (d.t || 0) > AI_EVAL_HATIRLAMA_MS) return null;
    if ((d.uid || "") !== String(window.appState?.currentUser?.id ?? "")) return null;
    return d.id;
  } catch (_) {
    return null;
  }
}

// Eksik bir yanıtla render çağırmak TypeError atar ve öğrencinin EKRANDA DURAN puanını yok eder
// (sablon tek seferde kurulduğu için innerHTML hiç yazılmaz). Bu yüzden tazelemeden önce denetim.
function aiEvalSonucTam(d) {
  if (!d || typeof d.overall_score !== "number") return false;
  const olcutler = ["task_achievement_score", "coherence_cohesion_score",
                    "lexical_resource_score", "grammatical_range_score"];
  for (let i = 0; i < olcutler.length; i++) {
    if (typeof d[olcutler[i]] !== "number") return false;
  }
  return Array.isArray(d.strengths_tr) && Array.isArray(d.improvements_tr);
}

function aiEvalBasla(evalId, oncekiPuan) {
  aiEvalDurdur();
  aiEvalAktifId = evalId;
  aiEvalBitisAni = Date.now() + AI_EVAL_AZAMI_MS;
  aiEvalTimer = setTimeout(function () { aiEvalSor(evalId, oncekiPuan); }, AI_EVAL_ARALIK_MS);
}

async function aiEvalSor(evalId, oncekiPuan) {
  // İkinci bir kompozisyon gönderilmişse bu döngü geçersiz: yeni sonucun üzerine yazmasın.
  if (evalId !== aiEvalAktifId) return;
  try {
    const r = await fetch(`/api/writing/evaluation/${encodeURIComponent(evalId)}`);
    if (evalId !== aiEvalAktifId) return;
    if (r.status === 404 || r.status === 401) {
      aiEvalDurdur();
      aiEvalKaydet(null);
      return;
    }
    if (r.ok) {
      const d = await r.json();
      if (evalId !== aiEvalAktifId) return;
      if (d.status !== "pending") {
        aiEvalDurdur();
        aiEvalKaydet(null);
        if (aiEvalSonucTam(d)) renderAIEvaluationResults(d, { oncekiPuan: oncekiPuan });
        return;
      }
    }
  } catch (_) {
    // Geçici ağ hatası döngüyü bitirmez; süre sınırı zaten var.
  }
  if (Date.now() > aiEvalBitisAni) {
    aiEvalDurdur();
    aiEvalKaydet(null);
    const el = document.getElementById("ai-eval-status");
    if (el) {
      el.className = "p-3 rounded-2xl bg-amber-50 border border-amber-200 text-xs font-bold text-amber-800";
      el.innerText = "EVREN değerlendirmesi zamanında gelmedi. Yukarıdaki kural tabanlı puan geçerli.";
    }
    return;
  }
  aiEvalTimer = setTimeout(function () { aiEvalSor(evalId, oncekiPuan); }, AI_EVAL_ARALIK_MS);
}

// Sayfa yenilendikten sonra süren bir değerlendirmeyi kaldığı yerden sürdürür.
async function aiEvalSurdur(evalId) {
  // Nöbeti HEMEN kur: arada yeni bir kompozisyon gönderilirse bu sürdürme vazgeçmeli, yoksa
  // eski değerlendirmenin sonucu yeni sonucun üzerine yazar ve yeni döngüyü de iptal eder.
  aiEvalDurdur();
  aiEvalAktifId = evalId;
  try {
    const r = await fetch(`/api/writing/evaluation/${encodeURIComponent(evalId)}`);
    if (evalId !== aiEvalAktifId) return;
    if (r.status === 404 || r.status === 401) {
      // Kalıcı: kayıt yok, başkasına ait ya da oturum düştü. Hatırlanan kimlik atılır.
      aiEvalDurdur();
      aiEvalKaydet(null);
      return;
    }
    if (!r.ok) {
      // GEÇİCİ hata (429, 5xx): kimliği SAKLA. Tek bir hız sınırı yanıtı, ödenmiş bir
      // değerlendirmeyi kalıcı olarak kaybettirmemeli; sekmeye tekrar girince yine denenir.
      aiEvalDurdur();
      return;
    }
    const d = await r.json();
    if (evalId !== aiEvalAktifId) return;
    if (!aiEvalSonucTam(d)) {
      aiEvalDurdur();
      return;
    }
    renderAIEvaluationResults(d, {});
    if (d.status === "pending") {
      aiEvalBasla(evalId, d.overall_score);
    } else {
      aiEvalDurdur();
      aiEvalKaydet(null);
    }
  } catch (_) {
    aiEvalDurdur();
  }
}

async function submitEssayForEvaluation() {
  const inputEl = document.getElementById("ai-essay-input");
  const essayText = inputEl ? inputEl.value : "";
  const btn = document.getElementById("ai-eval-btn");
  const resultsContainer = document.getElementById("ai-eval-results-container");

  if (!essayText.trim()) {
    alert("Lütfen önce bir kompozisyon metni girin.");
    return;
  }

  // Yeni gönderim eski sorgu döngüsünü iptal eder; yoksa eski döngü yeni sonucun üzerine yazardı.
  aiEvalDurdur();
  aiEvalKaydet(null);

  if (btn) {
    btn.disabled = true;
    btn.innerHTML = `<i data-lucide="loader-2" class="w-4 h-4 animate-spin"></i> Analiz Ediliyor...`;
  }

  try {
    const res = await fetch('/api/writing/evaluate', {
      method: 'POST',
      // X-Client-Features: sonucu soracağımızı sunucuya bildirir. Bu başlık olmadan sunucu EVREN
      // işini hiç başlatmaz, çünkü sormayan bir istemci için ücretli çağrı çöpe gider.
      headers: { 'Content-Type': 'application/json', 'X-Client-Features': 'writing-poll' },
      body: JSON.stringify({
        essay: essayText,
        prompt: document.getElementById("ai-essay-prompt-text")?.innerText || "General Essay",
        university_id: window.appState?.currentUniversity?.id || "itu",
        level: window.appState?.currentLevel || "B2"
      })
    });

    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      if (resultsContainer) {
        resultsContainer.classList.remove("hidden");
        resultsContainer.innerHTML = aiEvalErrorHtml(res.status, data.detail);
        if (window.lucide) window.lucide.createIcons();
      }
      return;
    }
    renderAIEvaluationResults(data, {});
    if (data.evren_pending && data.evaluation_id) {
      aiEvalKaydet(data.evaluation_id);
      aiEvalBasla(data.evaluation_id, data.overall_score);
    }
  } catch (err) {
    console.error("Evaluation error:", err);
    alert("Yapay zeka analizi sırasında bir hata oluştu.");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = `<i data-lucide="cpu" class="w-4 h-4"></i> Yapay Zeka ile Analiz Et`;
      if (window.lucide) window.lucide.createIcons();
    }
  }
}

function renderAIEvaluationResults(data, opts) {
  const container = document.getElementById("ai-eval-results-container");
  if (!container) return;
  opts = opts || {};

  container.classList.remove("hidden");

  const isPassed = data.is_passing;
  // Baraj kararı YALNIZCA kesin sonuçta çizilir. Arka planda EVREN sürüyorsa puan daha değişebilir.
  const kesin = !data.evren_pending;
  const evrenGeldi = data.scorer === "evren";
  const dustu = data.status === "failed";
  // Puan değişti mi? Öğrenciye sessizce yeni bir sayı göstermek yerine değişimi yazıyoruz.
  const onceki = typeof opts.oncekiPuan === "number" ? opts.oncekiPuan : null;
  const degisti = onceki !== null && onceki !== data.overall_score;

  const gecisler = Array.isArray(data.detected_transitions) ? data.detected_transitions : [];
  const akademik = Array.isArray(data.detected_academic_words) ? data.detected_academic_words : [];
  const guclu = Array.isArray(data.strengths_tr) ? data.strengths_tr : [];
  const gelistir = Array.isArray(data.improvements_tr) ? data.improvements_tr : [];

  const rozet = kesin
    ? `<span class="px-3 py-1 rounded-full text-xs font-extrabold ${isPassed ? 'bg-emerald-500/30 text-emerald-300 border border-emerald-400/30' : 'bg-rose-500/30 text-rose-300 border border-rose-400/30'} uppercase">
         ${isPassed ? '✓ Muafiyet Barajını Geçti' : '⚠️ Barajın Altında Kaldı'}
       </span>`
    : `<span class="px-3 py-1 rounded-full text-xs font-extrabold bg-blue-500/30 text-blue-200 border border-blue-400/30 uppercase">
         Ön puan • baraj kararı EVREN sonucuyla verilecek
       </span>`;

  const durumSatiri = data.evren_pending
    ? `<div id="ai-eval-status" role="status" aria-live="polite" class="p-3 rounded-2xl bg-blue-50 border border-blue-200 text-xs font-bold text-blue-800 flex items-center gap-2">
         <i data-lucide="loader-2" class="w-4 h-4 animate-spin"></i>
         EVREN ayrıntılı değerlendirmeyi hazırlıyor (yaklaşık bir dakika). Beklemek zorunda değilsin; puan hazır olunca bu ekran kendisi güncellenir.
       </div>`
    : dustu
      ? `<div id="ai-eval-status" role="status" aria-live="polite" class="p-3 rounded-2xl bg-amber-50 border border-amber-200 text-xs font-bold text-amber-800">
           EVREN'e ulaşılamadı; aşağıdaki kural tabanlı puan geçerli.
         </div>`
      : `<div id="ai-eval-status" role="status" aria-live="polite" class="p-3 rounded-2xl bg-slate-50 border border-slate-200 text-xs font-bold text-slate-600">
           ${evrenGeldi ? "Bu puan EVREN dil modeli değerlendirmesidir." : "Bu puan kural tabanlı puanlayıcıdan geldi."}
         </div>`;

  const degisimSatiri = degisti
    ? `<p class="text-xs text-slate-300 mt-1">
         Ön puan <span class="line-through text-slate-400">${onceki}</span> → EVREN puanı
         <strong class="text-white">${data.overall_score}</strong>. Geçerli puan EVREN puanıdır.
       </p>`
    : "";

  container.innerHTML = `
    ${durumSatiri}

    <!-- Ana Skor Rozeti -->
    <div class="p-6 bg-gradient-to-r ${kesin ? (isPassed ? 'from-emerald-900 to-slate-900' : 'from-rose-900 to-slate-900') : 'from-indigo-900 to-slate-900'} text-white rounded-3xl shadow-lg flex flex-col sm:flex-row items-center justify-between gap-6">
      <div>
        ${rozet}
        <h3 class="text-2xl font-black mt-2">Genel Puan: ${data.overall_score} / 100</h3>
        <p class="text-xs text-slate-300 mt-1">
          Tahmini CEFR Seviyesi: <strong class="text-white">${aiEsc(data.estimated_cefr)}</strong> • Kelime: ${data.word_count} • Paragraf: ${data.paragraph_count}
        </p>
        ${degisimSatiri}
      </div>

      <div class="text-center sm:text-right shrink-0">
        <div class="text-4xl font-black ${kesin ? (isPassed ? 'text-emerald-400' : 'text-rose-400') : 'text-blue-300'}">
          ${data.overall_score}
        </div>
        <span class="text-[11px] text-slate-400 uppercase tracking-widest font-bold">Toplam Not</span>
      </div>
    </div>

    <!-- 4 Temel Kriter Puan Dağılımı -->
    <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
      <div class="p-4 bg-slate-50 border border-slate-200 rounded-2xl">
        <span class="text-[10px] font-bold uppercase text-slate-400 block mb-1">Task Response</span>
        <span class="text-lg font-black text-slate-800">${data.task_achievement_score} / 25</span>
        <p class="text-[10px] text-slate-500 mt-1">Konuyu ele alış ve tez ifadesi</p>
      </div>

      <div class="p-4 bg-slate-50 border border-slate-200 rounded-2xl">
        <span class="text-[10px] font-bold uppercase text-slate-400 block mb-1">Cohesion & Coherence</span>
        <span class="text-lg font-black text-slate-800">${data.coherence_cohesion_score} / 25</span>
        <p class="text-[10px] text-slate-500 mt-1">Geçiş bağlaçları & akış</p>
      </div>

      <div class="p-4 bg-slate-50 border border-slate-200 rounded-2xl">
        <span class="text-[10px] font-bold uppercase text-slate-400 block mb-1">Lexical Resource</span>
        <span class="text-lg font-black text-slate-800">${data.lexical_resource_score} / 25</span>
        <p class="text-[10px] text-slate-500 mt-1">Akademik kelime dağarcığı</p>
      </div>

      <div class="p-4 bg-slate-50 border border-slate-200 rounded-2xl">
        <span class="text-[10px] font-bold uppercase text-slate-400 block mb-1">Grammar Range</span>
        <span class="text-lg font-black text-slate-800">${data.grammatical_range_score} / 25</span>
        <p class="text-[10px] text-slate-500 mt-1">Cümle çeşitliliği & yapılar</p>
      </div>
    </div>

    <!-- Tespit Edilen Geçiş Bağlaçları ve Akademik Kelimeler -->
    <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
      <div class="p-4 bg-blue-50/70 border border-blue-200 rounded-2xl space-y-2">
        <h4 class="text-xs font-extrabold text-blue-900 flex items-center gap-1.5">
          <i data-lucide="link" class="w-3.5 h-3.5 text-blue-600"></i> Tespit Edilen Geçiş Bağlaçları (${gecisler.length})
        </h4>
        <div class="flex flex-wrap gap-1.5">
          ${gecisler.length ? gecisler.map(t => `
            <span class="px-2 py-0.5 bg-blue-100 text-blue-800 text-[11px] font-bold rounded-md">${aiEsc(t)}</span>
          `).join('') : '<span class="text-xs text-slate-400">Hiç bağlaç tespit edilemedi.</span>'}
        </div>
      </div>

      <div class="p-4 bg-purple-50/70 border border-purple-200 rounded-2xl space-y-2">
        <h4 class="text-xs font-extrabold text-purple-900 flex items-center gap-1.5">
          <i data-lucide="book-open" class="w-3.5 h-3.5 text-purple-600"></i> Akademik Kelime Kullanımı (${akademik.length})
        </h4>
        <div class="flex flex-wrap gap-1.5">
          ${akademik.length ? akademik.map(w => `
            <span class="px-2 py-0.5 bg-purple-100 text-purple-800 text-[11px] font-bold rounded-md">${aiEsc(w)}</span>
          `).join('') : '<span class="text-xs text-slate-400">Daha fazla akademik kelime kullanmalısınız.</span>'}
        </div>
      </div>
    </div>

    <!-- Güçlü Yönler & Geliştirme Tavsiyeleri -->
    <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
      <div class="p-5 bg-emerald-50 border border-emerald-200 rounded-2xl space-y-2">
        <h4 class="text-xs font-extrabold text-emerald-900 flex items-center gap-1.5">
          <i data-lucide="check" class="w-4 h-4 text-emerald-600"></i> Güçlü Yönleriniz
        </h4>
        <ul class="text-xs text-emerald-800 space-y-1.5 list-disc list-inside">
          ${guclu.map(s => `<li>${aiEsc(s)}</li>`).join('')}
        </ul>
      </div>

      <div class="p-5 bg-amber-50 border border-amber-200 rounded-2xl space-y-2">
        <h4 class="text-xs font-extrabold text-amber-900 flex items-center gap-1.5">
          <i data-lucide="alert-triangle" class="w-4 h-4 text-amber-600"></i> Geliştirilmesi Gereken Noktalar
        </h4>
        <ul class="text-xs text-amber-800 space-y-1.5 list-disc list-inside">
          ${gelistir.map(imp => `<li>${aiEsc(imp)}</li>`).join('')}
        </ul>
      </div>
    </div>
    ${aiQuotaLineHtml(data.daily_quota)}
  `;

  if (window.lucide) window.lucide.createIcons();
}

window.initAIWritingEvaluator = initAIWritingEvaluator;
window.onSelectEssayPrompt = onSelectEssayPrompt;
window.updateEssayWordCount = updateEssayWordCount;
window.submitEssayForEvaluation = submitEssayForEvaluation;
window.renderAIEvaluationResults = renderAIEvaluationResults;
window.handleEssayFileSelect = handleEssayFileSelect;

