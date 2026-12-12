// PrepKampüs — TAM DENEME SINAVI (v1.2)
//
// Eski "tam deneme" düz bir çoktan seçmeli listesiydi: sunucu dinleme/yazma/konuşma da
// gönderiyordu ama exam.js yalnızca `sections.multiple_choice` okuyup gerisini atıyordu,
// puan da ağırlıksızdı. Burası üniversitenin KENDİ bölüm yapısını, her bölümün kendi
// süresini ve ağırlığını kullanır.
//
// Puanlama SUNUCUDA: sınav oturumu sunucuda duruyor, buraya cevap anahtarı hiç gelmiyor.
// Bu dosya yalnızca soruyu gösterip verilen cevabı toplar.
(function () {
  "use strict";

  // listening.js'teki kuralın aynısı: ses yalnızca kendi alan adımızdan oynatılır.
  const AUDIO_IZINLI_URL = /^https:\/\/ses\.prepkampus\.com\/listening\/[A-Za-z0-9._-]+\.mp3$/;
  const sesUrl = (u) => (AUDIO_IZINLI_URL.test(u || "") ? u : "");

  const TUR_ETIKET = {
    reading: "Okuma", grammar: "Dilbilgisi", vocabulary: "Kelime",
    use_of_english: "Dil Kullanımı", listening: "Dinleme", note_taking: "Not Tutarak Dinleme",
    reading_task: "Okuma Görevi", writing: "Yazma", speaking: "Konuşma",
  };

  const S = {
    exam: null, sessionId: null, i: 0, answers: {}, essay: "",
    kalan: 0, sayac: null, bitti: false,
  };

  const esc = (v) => String(v == null ? "" : v)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");

  const kat = () => document.getElementById("full-exam-overlay");

  function kap() {
    if (S.sayac) clearInterval(S.sayac);
    S.sayac = null;
    const o = kat();
    if (o) o.remove();
    document.body.style.overflow = "";
  }

  function katOlustur() {
    kap();
    const o = document.createElement("div");
    o.id = "full-exam-overlay";
    // z-[80] DERLENMEMIS bir siniftir (tailwind.css en yuksek z-50): katmanin z-index'i
    // hic uygulanmiyordu. Sayfadaki bir z-50 ogesi sinav ekraninin onune gecebilirdi.
    o.className = "fixed inset-0 z-50 bg-slate-50 dark:bg-slate-950 overflow-y-auto";
    document.body.appendChild(o);
    document.body.style.overflow = "hidden";
    return o;
  }

  async function startFullExam(universityId, level) {
    try {
      const r = await fetch("/api/exam/full/start", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ university_id: universityId, level: level || null }),
      });
      const d = await r.json();
      if (!r.ok) {
        const m = typeof d.detail === "string" ? d.detail : (d.detail && d.detail.message) || "Deneme sınavı başlatılamadı.";
        alert(m);
        return;
      }
      S.exam = d; S.sessionId = d.session_id; S.i = 0; S.answers = {}; S.essay = ""; S.bitti = false;
      katOlustur();
      bolumAc(0);
    } catch (e) {
      alert("Deneme sınavı başlatılamadı: " + e.message);
    }
  }

  function bolumAc(i) {
    S.i = i;
    const b = S.exam.sections[i];
    S.kalan = (b.duration_minutes || 1) * 60;
    ciz();
    if (S.sayac) clearInterval(S.sayac);
    S.sayac = setInterval(() => {
      S.kalan--;
      const el = document.getElementById("fe-timer");
      if (el) {
        el.textContent = sureMetni(S.kalan);
        el.classList.toggle("text-rose-500", S.kalan <= 60);
      }
      // Süre bitince bölüm kapanır: gerçek sınavda da bölüme geri dönülmüyor.
      if (S.kalan <= 0) sonraki(true);
    }, 1000);
  }

  const sureMetni = (sn) => `${String(Math.floor(Math.max(0, sn) / 60)).padStart(2, "0")}:${String(Math.max(0, sn) % 60).padStart(2, "0")}`;

  function sonraki(sureBitti) {
    if (S.bitti) return;
    if (!sureBitti && S.i < S.exam.sections.length - 1) {
      const b = S.exam.sections[S.i];
      if (!confirm(`"${b.name}" bölümünü bitirip sonrakine geçiyorsun. Bu bölüme geri dönemezsin.`)) return;
    }
    if (S.i < S.exam.sections.length - 1) bolumAc(S.i + 1);
    else bitir();
  }

  // ---------------- çizim ----------------

  function ciz() {
    const b = S.exam.sections[S.i];
    const toplam = S.exam.sections.length;
    kat().innerHTML = `
      <div class="min-h-full flex flex-col">
        <header class="sticky top-0 z-10 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 px-4 py-3">
          <div class="max-w-4xl mx-auto flex items-center gap-3">
            <div class="min-w-0 flex-1">
              <div class="text-[11px] font-bold text-slate-500 truncate">${esc(S.exam.exam_title)}</div>
              <div class="flex items-center gap-2 mt-0.5">
                <h2 class="text-base font-black text-slate-900 dark:text-white truncate">${esc(b.name)}</h2>
                <span class="px-2 py-0.5 rounded-md bg-indigo-500/15 text-indigo-600 dark:text-indigo-300 text-[10px] font-extrabold shrink-0">${esc(TUR_ETIKET[b.kind] || b.kind)}</span>
                <span class="px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-slate-500 text-[10px] font-bold shrink-0">%${b.weight_percent}</span>
              </div>
            </div>
            <div class="text-right shrink-0">
              <div id="fe-timer" class="text-xl font-black tabular-nums text-slate-900 dark:text-white">${sureMetni(S.kalan)}</div>
              <div class="text-[10px] font-bold text-slate-400">Bölüm ${S.i + 1}/${toplam}</div>
            </div>
            <button type="button" onclick="quitFullExam()" class="p-2 rounded-xl bg-slate-100 dark:bg-slate-800 text-slate-500 shrink-0" aria-label="Sınavdan çık">✕</button>
          </div>
          <div class="max-w-4xl mx-auto mt-2 h-1 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
            <div class="h-full bg-indigo-500 transition-all" style="width:${Math.round(((S.i) / toplam) * 100)}%"></div>
          </div>
        </header>

        <main class="flex-1 px-4 py-5">
          <div class="max-w-4xl mx-auto space-y-4">
            ${b.description ? `<p class="text-xs text-slate-500">${esc(b.description)}</p>` : ""}
            ${bolumIcerigi(b)}
          </div>
        </main>

        <footer class="sticky bottom-0 bg-white dark:bg-slate-900 border-t border-slate-200 dark:border-slate-800 px-4 py-3">
          <div class="max-w-4xl mx-auto flex items-center justify-between gap-3">
            <span class="text-[11px] text-slate-500">${S.i === toplam - 1 ? "Son bölüm" : "Bölümü bitirince geri dönemezsin."}</span>
            <button type="button" onclick="nextExamSection()" class="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-black">
              ${S.i === toplam - 1 ? "Sınavı bitir" : "Sonraki bölüm"}</button>
          </div>
        </footer>
      </div>`;
  }

  function bolumIcerigi(b) {
    const parcalar = [];
    (b.tracks || []).forEach((t, i) => parcalar.push(parcaHtml(t, i, b.kind)));
    (b.tasks || []).forEach((t) => parcalar.push(gorevHtml(t)));
    if (b.questions && b.questions.length) parcalar.push(sorularHtml(b.questions, b.kind));
    (b.prompts || []).forEach((p) => parcalar.push(promptHtml(p, b)));
    return parcalar.join("") || `<p class="text-sm text-slate-500">Bu bölüm için içerik bulunamadı.</p>`;
  }

  function sorularHtml(sorular, bolumTuru) {
    return `<div class="space-y-3">${sorular.map((q, i) => `
      <div data-hamur-tur="${esc(q.category || bolumTuru || "use_of_english")}" class="p-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl">
        <div class="flex gap-2">
          <span class="w-6 h-6 shrink-0 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-500 text-[11px] font-black flex items-center justify-center">${i + 1}</span>
          <p class="text-sm text-slate-900 dark:text-white whitespace-pre-wrap">${esc(q.question)}</p>
        </div>
        <div class="mt-3 grid sm:grid-cols-2 gap-2">
          ${(q.options || []).map((o) => `
            <label class="flex items-center gap-2 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800 text-xs">
              <input type="radio" name="q_${esc(q.id)}" value="${esc(o.key)}" onchange="setExamAnswer('${esc(q.id)}', this.value)" ${S.answers[q.id] === o.key ? "checked" : ""} class="accent-indigo-600">
              <span class="font-bold text-slate-500">${esc(o.key)})</span>
              <span class="text-slate-800 dark:text-slate-200">${esc(o.text)}</span>
            </label>`).join("")}
        </div>
      </div>`).join("")}</div>`;
  }

  function parcaHtml(t, idx, bolumTuru) {
    const url = sesUrl(t.audio_url);
    return `<div data-hamur-tur="${esc(bolumTuru || "listening")}" class="p-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl space-y-3">
        <div class="flex items-center gap-2">
          <span class="px-2 py-0.5 rounded-md bg-teal-500/15 text-teal-600 dark:text-teal-300 text-[10px] font-extrabold">Kayıt ${idx + 1}</span>
          <h4 class="text-sm font-black text-slate-900 dark:text-white">${esc(t.title || "")}</h4>
        </div>
        ${url ? `<audio controls preload="none" class="w-full" src="${esc(url)}"></audio>`
              : `<p class="text-[11px] text-amber-600">Bu kaydın sesi yüklenemedi; soruları yine de yanıtlayabilirsin.</p>`}
        ${t.instructions_tr ? `<p class="text-[11px] text-slate-500">${esc(t.instructions_tr)}</p>` : ""}
        ${sorularHtml(t.questions || [], bolumTuru || "listening")}
      </div>`;
  }

  function gorevHtml(t) {
    const esl = t.task_type === "matching";
    return `<div data-hamur-tur="${esl ? "reading_matching" : "reading_short"}" class="p-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl space-y-3">
        <h4 class="text-sm font-black text-slate-900 dark:text-white">${esc(t.title || "")}</h4>
        ${t.instruction ? `<p class="text-[11px] text-slate-500">${esc(t.instruction)}</p>` : ""}
        <div data-hamur-tur="exam_passage" class="p-3 bg-slate-50 dark:bg-slate-800/60 rounded-xl text-xs text-slate-800 dark:text-slate-200 whitespace-pre-wrap leading-relaxed">${esc(t.passage || "")}</div>
        <div class="space-y-2">${(t.questions || []).map((q, i) => `
          <div class="flex flex-col gap-1.5">
            <span class="text-xs font-semibold text-slate-700 dark:text-slate-200">${i + 1}. ${esc(q.question)}</span>
            ${esl
              ? `<select onchange="setExamAnswer('${esc(q.id)}', this.value)" class="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs">
                   <option value="">— Seçiniz —</option>
                   ${(t.choices || []).map((c) => `<option value="${esc(c.key)}" ${S.answers[q.id] === c.key ? "selected" : ""}>${esc(c.key)}) ${esc(c.text)}</option>`).join("")}
                 </select>`
              : `<input type="text" value="${esc(S.answers[q.id] || "")}" oninput="setExamAnswer('${esc(q.id)}', this.value)"
                        placeholder="En fazla ${q.max_words || 4} kelime"
                        class="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs">`}
          </div>`).join("")}</div>
      </div>`;
  }

  function promptHtml(p, b) {
    const yazma = (p.prompt_kind || b.kind) === "writing";
    return `<div data-hamur-tur="${yazma ? "writing_essay" : "speaking_prompt"}" class="p-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl space-y-3">
        <h4 class="text-sm font-black text-slate-900 dark:text-white">${esc(p.title || p.sample_topic || "Görev")}</h4>
        ${p.description ? `<p class="text-xs text-slate-600 dark:text-slate-300 whitespace-pre-wrap">${esc(p.description)}</p>` : ""}
        ${p.sample_topic && p.title ? `<p class="text-xs font-semibold text-slate-800 dark:text-slate-100">${esc(p.sample_topic)}</p>` : ""}
        ${yazma
          ? `<textarea id="fe-essay" oninput="setExamEssay(this.value)" rows="12" placeholder="Kompozisyonunu buraya yaz..."
               class="w-full p-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm">${esc(S.essay)}</textarea>
             <p class="text-[11px] text-slate-500">Sınav bitince bu metin değerlendirilir ve bölümün puanı toplamına katılır.</p>`
          : `<p class="text-[11px] text-amber-600 dark:text-amber-400">Konuşma bölümü bu denemede puanlanmıyor; soruyu sesli yanıtlayarak pratik yapabilirsin. Bölümün ağırlığı toplam puandan düşülür.</p>`}
      </div>`;
  }

  // ---------------- cevap toplama ----------------

  function setExamAnswer(id, v) { S.answers[id] = v; }
  function setExamEssay(v) { S.essay = v; }

  function quitFullExam() {
    if (!confirm("Sınavdan çıkılsın mı? Verdiğin cevaplar kaydedilmez.")) return;
    kap();
  }

  // ---------------- bitiş ----------------

  // Arka plan değerlendirmesini kısa süre bekler. 95 saniye SEÇİLDİ çünkü EVREN'in kendi zaman
  // aşımı 90 saniye (backend/evren.py ZAMAN_ASIMI_SN): daha kısa beklemek, ÖDENMİŞ ve son anda
  // gelen bir sonucun sınava girememesine yol açıyordu. Sunucudaki bayatlık eşiği 150 saniye,
  // yani sınav ekranı ondan önce vazgeçiyor; süre dolarsa sunucu kural tabanlı puanı kullanır.
  const EVREN_BEKLEME_MS = 95000;
  const EVREN_ARALIK_MS = 3000;

  // Yazma görevinin metni: başlık, örnek konu ve açıklamadan tek bir metin kurar.
  function yazmaGorevMetni(bolum) {
    const p = (bolum.prompts || []).find((x) => (x.prompt_kind || bolum.kind) === "writing")
      || (bolum.prompts || [])[0];
    if (!p) return "";
    return [p.title, p.sample_topic, p.description].filter(Boolean).join(" — ").slice(0, 1000);
  }

  async function evrenBekle(evalId) {
    const bitis = Date.now() + EVREN_BEKLEME_MS;
    while (Date.now() < bitis) {
      await new Promise((r) => setTimeout(r, EVREN_ARALIK_MS));
      try {
        const r = await fetch(`/api/writing/evaluation/${encodeURIComponent(evalId)}`);
        if (!r.ok) return;
        const d = await r.json();
        if (d.status !== "pending") return;
      } catch (_) {
        return;
      }
    }
  }

  async function bitir() {
    if (S.bitti) return;
    S.bitti = true;
    if (S.sayac) clearInterval(S.sayac);
    kat().innerHTML = `<div class="min-h-full flex items-center justify-center p-8">
        <p class="text-sm font-bold text-slate-500">Sınavın değerlendiriliyor...</p></div>`;

    // Yazma bölümünün puanını artık İSTEMCİ GÖNDERMİYOR: yalnızca değerlendirmenin kimliği
    // gönderiliyor, puanı sunucu kendi kaydından okuyor. Eskiden buradan gelen sayı karneye
    // kalıcı yazılıyordu ve kaynağı istemciydi.
    const acik = {};
    let yazmaId = null;
    const yazmaBolumu = S.exam.sections.find((b) => b.kind === "writing" && (b.prompts || []).length);
    // Kelime sayımı SUNUCUYLA aynı kuralı kullanır (backend/app.py WRITING_MIN_WORDS_FOR_QUOTA,
    // aynı düzenli ifade). Farklı sayarsa sınırdaki kompozisyon için istemci isteği hiç atmaz ve
    // o bölüm sessizce puanlanmazdı.
    const kelimeSayisi = (S.essay.match(/\b[A-Za-z0-9'-]+\b/g) || []).length;
    if (yazmaBolumu && kelimeSayisi >= 30) {
      try {
        const r = await fetch("/api/writing/evaluate", {
          method: "POST",
          // X-Client-Features: sonucu soracağımızı sunucuya bildirir. Bu başlık olmadan sunucu
          // EVREN işini hiç başlatmaz (sormayan istemci için ücretli çağrı çöpe gider).
          headers: { "Content-Type": "application/json", "X-Client-Features": "writing-poll" },
          body: JSON.stringify({
            essay: S.essay, level: S.exam.level, university_id: S.exam.university_id,
            // Görev metni GÖNDERİLMELİ: EVREN'in Task Achievement puanı "öğrenci verilen görevi
            // yerine getirmiş mi" sorusunu ölçüyor. Görev gitmezse o ölçüt havada kalıyor.
            // Bölüm hem yazma hem konuşma görevi taşıyabilir (secondary_kind), o yüzden
            // prompt_kind'e bakılıyor.
            prompt: yazmaGorevMetni(yazmaBolumu),
          }),
        });
        const d = await r.json();
        if (r.ok && d.evaluation_id) {
          yazmaId = d.evaluation_id;
          // EVREN 38-60 saniye sürüyor. Ekran zaten "Sınavın değerlendiriliyor..." gösteriyor ve
          // eski akışta da aynı süre bekleniyordu, yani bu bir gecikme eklemiyor. Süre dolarsa
          // sunucu satırdaki kural tabanlı puanı kullanır; sınav süresiz askıda kalmaz.
          await evrenBekle(yazmaId);
        }
      } catch (_) {}
    }

    try {
      const r = await fetch("/api/exam/full/submit", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: S.sessionId, answers: S.answers, open_scores: acik,
          writing_evaluation_id: yazmaId,
        }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : "Sınav değerlendirilemedi.");
      sonucCiz(d);
    } catch (e) {
      kat().innerHTML = `<div class="min-h-full flex flex-col items-center justify-center p-8 gap-3">
          <p class="text-sm font-bold text-rose-600">${esc(e.message)}</p>
          <button type="button" onclick="quitFullExam()" class="px-5 py-2.5 rounded-xl bg-slate-200 dark:bg-slate-800 text-sm font-bold">Kapat</button>
        </div>`;
    }
  }

  function sonucCiz(d) {
    const gecti = d.passed;
    kat().innerHTML = `
      <div class="min-h-full px-4 py-8">
        <div class="max-w-2xl mx-auto space-y-5">
          <div class="text-center">
            <div class="text-[11px] font-bold text-slate-500">${esc(d.exam_title || "")}</div>
            <div class="mt-2 text-5xl font-black ${gecti ? "text-emerald-600" : "text-rose-600"}">${d.score}</div>
            <div class="mt-1 text-sm font-bold ${gecti ? "text-emerald-600" : "text-rose-600"}">
              ${gecti ? "Geçtin" : "Geçemedin"} · Baraj ${d.passing_score}</div>
            ${d.scored_weight < 100 ? `<p class="mt-2 text-[11px] text-slate-500">Puanlanamayan bölümlerin ağırlığı (%${100 - d.scored_weight}) toplamdan düşüldü.</p>` : ""}
          </div>

          <div class="space-y-2">
            ${d.sections.map((b) => `
              <div class="p-3 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl">
                <div class="flex items-center justify-between gap-2">
                  <span class="text-xs font-bold text-slate-800 dark:text-slate-100 truncate">${esc(b.name)}</span>
                  <span class="text-xs font-black ${b.scored ? "text-slate-900 dark:text-white" : "text-slate-400"}">
                    ${b.scored ? `%${b.percent}` : "puanlanmadı"}</span>
                </div>
                <div class="mt-1.5 h-1.5 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                  <div class="h-full ${b.percent >= 60 ? "bg-emerald-500" : "bg-amber-500"}" style="width:${b.scored ? b.percent : 0}%"></div>
                </div>
                <div class="mt-1 text-[10px] text-slate-400">
                  ${esc(TUR_ETIKET[b.kind] || b.kind)} · ağırlık %${b.weight_percent}${b.total ? ` · ${b.correct}/${b.total} doğru` : ""}${b.kind === "writing" && d.writing_scorer ? ` · ${d.writing_scorer === "evren" ? "EVREN değerlendirmesi" : "kural tabanlı puan"}` : ""}</div>
              </div>`).join("")}
          </div>

          <div class="flex justify-center gap-2">
            <button type="button" onclick="quitFullExam()" class="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-black">Kapat</button>
          </div>
          <p class="text-center text-[11px] text-slate-500">Yanlışların Hata Kasası'na eklendi, sonuç sınav geçmişine yazıldı.</p>
        </div>
      </div>`;
  }

  Object.assign(window, {
    startFullExam, nextExamSection: () => sonraki(false), quitFullExam,
    setExamAnswer, setExamEssay,
  });
})();
