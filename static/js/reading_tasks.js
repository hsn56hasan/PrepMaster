// PrepKampüs - BUEPT Okuma Görevleri (kısa cevap ve eşleştirme)
//
// Tasarım notları:
// - Doğru/yanlış kararı İSTEMCİDE HESAPLANMAZ. Sunucu /api/reading-task/answer yanıtındaki
//   is_correct okunur; kısa cevapta normalleştirme (büyük harf, iç boşluk, tire, artikel,
//   kabul edilen varyantlar) yalnızca sunucuda yapılıyor ve iki yol ayrışmamalı.
// - Metin kutusuna her tuş vuruşunda yeniden render YOK: alan DOM'dan silinirse odak ve
//   imleç kaybolur. oninput yalnızca state'i günceller.
// - Eşleştirmede sürükle-bırak değil native <select>: dokunmatikte çalışır, klavye ve
//   ekran okuyucuyla erişilebilir, yeniden render sonrası değeri geri yazılabilir.

window.readingTasksState = {
  tasks: [],
  currentTask: null,
  answers: {},   // { altSoruId: "cevap" }
  results: {}    // { altSoruId: {is_correct, correct_answer, explanation_tr} }
};

function escRT(s) {
  return String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

const RT_TIP_ETIKETI = {
  short_answer: "Kısa Cevap",
  matching: "Eşleştirme"
};

async function loadReadingTasksHub(level) {
  const liste = document.getElementById("reading-tasks-list");
  if (!liste) return;
  liste.innerHTML = `<div class="col-span-full p-6 text-center text-xs text-slate-400">Yükleniyor...</div>`;

  try {
    const res = await fetch("/api/reading-tasks");
    if (!res.ok) throw new Error("HTTP " + res.status);
    const tasks = await res.json();
    window.readingTasksState.tasks = Array.isArray(tasks) ? tasks : [];
  } catch (e) {
    console.warn("Okuma görevleri alınamadı:", e);
    window.readingTasksState.tasks = [];
  }

  const tasks = window.readingTasksState.tasks;
  if (!tasks.length) {
    liste.innerHTML = `
      <div class="col-span-full p-8 text-center bg-slate-50 rounded-2xl border border-slate-200/80">
        <i data-lucide="lock" class="w-8 h-8 mx-auto text-slate-300 mb-2"></i>
        <p class="text-sm font-bold text-slate-600 mb-1">Bu bölüm şu an açık değil.</p>
        <p class="text-xs text-slate-500">Okuma görevleri Boğaziçi (BUEPT) içeriğine dahildir; erişiminiz olduğunda burada listelenir.</p>
      </div>`;
    if (window.lucide) window.lucide.createIcons();
    return;
  }

  liste.innerHTML = tasks.map(t => `
    <div class="p-5 bg-white rounded-2xl border border-slate-200/80 shadow-sm hover:shadow-md transition flex flex-col gap-3">
      <div class="flex items-center gap-2 flex-wrap">
        <span class="px-2.5 py-0.5 text-[11px] font-extrabold bg-sky-100 text-sky-700 rounded-md">${escRT(RT_TIP_ETIKETI[t.task_type] || t.task_type)}</span>
        <span class="px-2 py-0.5 text-[11px] font-bold bg-slate-100 text-slate-600 rounded-md">${escRT(t.level)}</span>
        <span class="px-2 py-0.5 text-[11px] font-bold bg-slate-100 text-slate-600 rounded-md">${escRT(t.university_id)}</span>
      </div>
      <h3 class="text-sm font-extrabold text-slate-800 leading-snug">${escRT(t.title)}</h3>
      <p class="text-xs text-slate-500 leading-relaxed">${escRT(t.instruction || "")}</p>
      <div class="flex items-center justify-between pt-1 mt-auto">
        <span class="text-[11px] text-slate-400 font-semibold">${(t.questions || []).length} soru</span>
        <button onclick="startReadingTask('${escRT(t.id)}')" class="px-4 py-2 bg-sky-600 hover:bg-sky-700 text-white text-xs font-bold rounded-xl shadow-sm transition flex items-center gap-1.5">
          <i data-lucide="play" class="w-3.5 h-3.5"></i> Başlat
        </button>
      </div>
    </div>
  `).join("");
  if (window.lucide) window.lucide.createIcons();
}

function startReadingTask(taskId) {
  const task = window.readingTasksState.tasks.find(t => t.id === taskId);
  if (!task) return;
  window.readingTasksState.currentTask = task;
  window.readingTasksState.answers = {};
  window.readingTasksState.results = {};

  document.getElementById("reading-hub-view")?.classList.add("hidden");
  document.getElementById("reading-runner-view")?.classList.remove("hidden");
  renderReadingRunner();
}

function exitReadingRunner() {
  document.getElementById("reading-runner-view")?.classList.add("hidden");
  document.getElementById("reading-hub-view")?.classList.remove("hidden");
}

function renderReadingRunner() {
  const t = window.readingTasksState.currentTask;
  const container = document.getElementById("reading-runner-content");
  if (!t || !container) return;

  const eslestirme = t.task_type === "matching";
  const secenekler = Array.isArray(t.choices) ? t.choices : [];

  container.innerHTML = `
    <div class="flex items-start justify-between gap-3 flex-wrap">
      <div>
        <h2 class="text-lg font-extrabold text-slate-800">${escRT(t.title)}</h2>
        <p class="text-xs text-slate-500 mt-1">${escRT(t.instruction || "")}</p>
      </div>
      <button onclick="exitReadingRunner()" class="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-bold rounded-xl transition">Geri Dön</button>
    </div>

    <div data-hamur-tur="exam_passage" class="p-5 bg-slate-50 rounded-2xl border border-slate-200 text-sm text-slate-700 leading-relaxed font-serif whitespace-pre-line">${escRT(t.passage || "")}</div>

    <div class="space-y-4">
      ${(t.questions || []).map((q, i) => `
        <div data-hamur-tur="${eslestirme ? "reading_matching" : "reading_short"}" class="p-5 bg-white rounded-2xl border border-slate-200/80" id="rt-card-${escRT(q.id)}">
          <div class="flex items-start gap-3 mb-3">
            <span class="w-6 h-6 shrink-0 rounded-lg bg-sky-600 text-white text-xs font-bold flex items-center justify-center">${i + 1}</span>
            <p class="text-sm font-semibold text-slate-800">${escRT(q.question)}</p>
          </div>
          ${eslestirme ? `
            <select onchange="saveReadingAnswer('${escRT(q.id)}', this.value)"
              class="w-full sm:w-80 p-3 text-sm border border-slate-200 rounded-xl bg-white focus:outline-none focus:ring-2 focus:ring-sky-400">
              <option value="">— Seçiniz —</option>
              ${secenekler.map(c => `<option value="${escRT(c.key)}">${escRT(c.key)}) ${escRT(c.text)}</option>`).join("")}
            </select>
          ` : `
            <input type="text" autocomplete="off" oninput="saveReadingAnswer('${escRT(q.id)}', this.value)"
              placeholder="Cevabınız${q.max_words ? ` (en fazla ${escRT(q.max_words)} kelime)` : ""}"
              class="w-full sm:w-96 p-3 text-sm border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-sky-400">
          `}
          <div id="rt-sonuc-${escRT(q.id)}" class="hidden mt-3 p-3 text-xs rounded-xl leading-relaxed"></div>
        </div>
      `).join("")}
    </div>

    <div class="flex items-center justify-end gap-3 pt-2 border-t border-slate-100">
      <span id="rt-skor" class="text-xs font-bold text-slate-500"></span>
      <button id="rt-kontrol-btn" onclick="checkReadingTask()" class="px-6 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold rounded-xl shadow-md transition flex items-center gap-2">
        <i data-lucide="check-circle" class="w-4 h-4"></i> Cevapları Kontrol Et
      </button>
    </div>
  `;
  if (window.lucide) window.lucide.createIcons();
}

// Yalnızca state'i günceller. Render ÇAĞRILMAZ: metin kutusu yeniden yaratılırsa
// odak ve imleç konumu kaybolur.
function saveReadingAnswer(questionId, value) {
  window.readingTasksState.answers[questionId] = value;
}

async function checkReadingTask() {
  const t = window.readingTasksState.currentTask;
  if (!t) return;
  const btn = document.getElementById("rt-kontrol-btn");
  if (btn) btn.disabled = true;

  let dogru = 0;
  const toplam = (t.questions || []).length;

  for (const q of (t.questions || [])) {
    const cevap = (window.readingTasksState.answers[q.id] || "").trim();
    const kutu = document.getElementById(`rt-sonuc-${q.id}`);
    if (!cevap) {
      if (kutu) {
        kutu.className = "mt-3 p-3 text-xs rounded-xl leading-relaxed bg-slate-50 border border-slate-200 text-slate-500";
        kutu.innerText = "Boş bırakıldı.";
      }
      continue;
    }

    let sonuc = null;
    try {
      const res = await fetch("/api/reading-task/answer", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question_id: q.id, chosen_answer: cevap })
      });
      if (res.status === 401) {
        if (kutu) {
          kutu.className = "mt-3 p-3 text-xs rounded-xl leading-relaxed bg-amber-50 border border-amber-200 text-amber-800";
          kutu.innerText = "Cevapları kontrol etmek için giriş yapmalısınız.";
        }
        continue;
      }
      if (res.status === 422) {
        if (kutu) {
          kutu.className = "mt-3 p-3 text-xs rounded-xl leading-relaxed bg-amber-50 border border-amber-200 text-amber-800";
          kutu.innerText = q.max_words
            ? `Cevap en fazla ${q.max_words} kelime olmalı.`
            : "Cevap kabul edilmedi.";
        }
        continue;
      }
      if (!res.ok) throw new Error("HTTP " + res.status);
      sonuc = await res.json();
    } catch (e) {
      console.warn("Cevap gönderilemedi:", e);
      if (kutu) {
        kutu.className = "mt-3 p-3 text-xs rounded-xl leading-relaxed bg-slate-50 border border-slate-200 text-slate-500";
        kutu.innerText = "Bağlantı sorunu: bu soru kontrol edilemedi.";
      }
      continue;
    }

    window.readingTasksState.results[q.id] = sonuc;
    if (sonuc.is_correct) dogru++;
    if (kutu) {
      kutu.className = sonuc.is_correct
        ? "mt-3 p-3 text-xs rounded-xl leading-relaxed bg-emerald-50 border border-emerald-200 text-emerald-900"
        : "mt-3 p-3 text-xs rounded-xl leading-relaxed bg-rose-50 border border-rose-200 text-rose-900";
      const baslik = sonuc.is_correct ? "✓ Doğru" : `✗ Yanlış — Doğru cevap: ${escRT(sonuc.correct_answer)}`;
      kutu.innerHTML = `<strong class="block mb-1">${baslik}</strong>${escRT(sonuc.explanation_tr || "")}`;
    }
  }

  const skor = document.getElementById("rt-skor");
  if (skor) skor.innerText = `${dogru} / ${toplam} doğru`;
  if (btn) btn.disabled = false;
}

window.loadReadingTasksHub = loadReadingTasksHub;
window.startReadingTask = startReadingTask;
window.exitReadingRunner = exitReadingRunner;
window.saveReadingAnswer = saveReadingAnswer;
window.checkReadingTask = checkReadingTask;
