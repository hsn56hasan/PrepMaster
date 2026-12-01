// Haftalık XP ligi: öğrenci panelindeki kart (/api/league).
// Katılım gönüllü ve takma adla; her hafta ligin ilk 3'ü (en az 5 katılımcı) ücretsiz üniversite
// paketi kazanır. Kazanan yalnızca XP sıralamasıyla belirlenir, kura yok; ödül yönetici onayıyla açılır.
(function () {
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  let state = { data: null, showAll: false, error: "", nickDraft: "", termsDraft: false };

  function kalanSure(sn) {
    const g = Math.floor(sn / 86400), s = Math.floor((sn % 86400) / 3600), d = Math.floor((sn % 3600) / 60);
    if (g > 0) return `${g} gün ${s} saat`;
    if (s > 0) return `${s} saat ${d} dakika`;
    return `${Math.max(1, d)} dakika`;
  }

  function trTarih(iso) {
    const [y, m, d] = String(iso).split("-");
    return `${d}.${m}`;
  }

  const SIRA = { 1: "birincisi", 2: "ikincisi", 3: "üçüncüsü" };
  const siraAdi = (n) => SIRA[n] || `${n}. sıradaki`;
  const haftaAdi = (r) => r.week_start ? `${trTarih(r.week_start)} - ${trTarih(r.week_end)} haftası` : r.week;

  function aciklanmisPaketler() {
    const u = (window.appState && window.appState.currentUser) || {};
    const acik = new Set(Array.isArray(u.unlocked_universities) ? u.unlocked_universities : []);
    if (u.verified_university) acik.add(u.verified_university);
    return acik;
  }

  function odulHtml(rewards) {
    if (!rewards || !rewards.length) return "";
    const acik = aciklanmisPaketler();
    const secenekler = ((window.appState && window.appState.allUniversities) || [])
      .filter((u) => u.id && u.id !== "general" && !acik.has(u.id))
      .map((u) => `<option value="${esc(u.id)}">${esc(u.short_name || u.name)}</option>`).join("");
    return rewards.map((r) => r.status === "redeemed"
      ? `<div class="alert-row mt-3 bg-emerald-50 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
           <i data-lucide="gift" class="w-4 h-4 shrink-0"></i>
           <span class="flex-1">${esc(haftaAdi(r))} ${esc(r.league_name)} ligi ödülünle <strong>${esc(r.reward_university_name || r.reward_university)}</strong> paketi açıldı.</span>
         </div>`
      : `<div class="mt-3 p-4 rounded-2xl border border-amber-200 bg-amber-50 dark:bg-amber-950 dark:border-amber-800" data-league-reward="${r.id}">
           <div class="flex items-center gap-2 text-sm font-black text-amber-800 dark:text-amber-200"><i data-lucide="trophy" class="w-4 h-4"></i>Tebrikler! ${esc(haftaAdi(r))} ${esc(r.league_name)} liginin ${siraAdi(r.rank)} oldun.</div>
           <p class="text-xs text-amber-800 dark:text-amber-200 mt-1">Ödülün: istediğin bir üniversitenin hazırlık paketi ücretsiz. Paketini seç:</p>
           <div class="flex flex-wrap gap-2 mt-2">
             <select id="league-reward-uni-${r.id}" class="px-3 py-2 rounded-xl border border-amber-300 bg-white text-xs font-semibold text-slate-800">${secenekler || '<option value="">Açılmamış paket kalmadı</option>'}</select>
             <button type="button" onclick="redeemLeagueReward(${r.id})" class="toolbar-chip toolbar-chip-primary"><i data-lucide="unlock" class="w-4 h-4"></i><span>Paketi aç</span></button>
           </div>
         </div>`).join("");
  }

  function tabloHtml(d) {
    if (!d.leaderboard.length) {
      return `<p class="text-xs text-slate-500 mt-3">Bu hafta henüz XP kazanan yok. İlk sen ol!</p>`;
    }
    const satirlar = (state.showAll ? d.leaderboard : d.leaderboard.slice(0, 10)).map((r) => `
      <li class="flex items-center gap-3 px-3 py-2 rounded-xl ${r.me ? "bg-blue-50 dark:bg-blue-950 font-bold" : ""}">
        <span class="w-6 text-center text-xs font-black ${r.rank <= d.winners ? "text-amber-500" : "text-slate-400"}">${r.rank <= d.winners ? '<i data-lucide="trophy" class="w-4 h-4 inline"></i>' : r.rank}</span>
        <span class="flex-1 text-sm text-slate-800 truncate">${esc(r.nickname)}${r.me ? " (sen)" : ""}</span>
        <span class="text-xs font-extrabold text-amber-600">${r.xp} XP</span>
      </li>`).join("");
    const daha = d.leaderboard.length > 10
      ? `<button type="button" onclick="toggleLeagueTable()" class="text-xs font-semibold text-blue-600 hover:underline mt-2">${state.showAll ? "Daha az göster" : `Tümünü göster (${d.leaderboard.length})`}</button>`
      : "";
    return `<ol class="mt-3 space-y-1" id="league-table">${satirlar}</ol>${daha}`;
  }

  function katilimHtml(d) {
    return `
      <div class="mt-3 space-y-2" id="league-join">
        <p class="text-xs text-slate-600">Lige katılırsan haftalık XP'n, seçtiğin takma adla ${esc(d.league_name)} liginde görünür. Adın ve e-postan gösterilmez.</p>
        <div class="flex flex-wrap gap-2">
          <input id="league-nickname" maxlength="20" value="${esc(state.nickDraft)}" placeholder="Takma ad (3-20 karakter)" class="flex-1 min-w-[160px] px-3 py-2 rounded-xl border border-slate-200 text-sm">
          <button type="button" onclick="joinLeague()" class="toolbar-chip toolbar-chip-primary"><i data-lucide="flag" class="w-4 h-4"></i><span>Lige katıl</span></button>
        </div>
        <label class="flex items-start gap-2 text-[11px] text-slate-600">
          <input type="checkbox" id="league-terms" class="mt-0.5"${state.termsDraft ? " checked" : ""}>
          <span><a href="/kvkk#lig-kosullari" target="_blank" class="text-blue-600 font-semibold hover:underline">Haftalık Lig Katılım Koşulları</a>'nı okudum, kabul ediyorum.</span>
        </label>
      </div>`;
  }

  function render() {
    const el = document.getElementById("dashboard-league");
    if (!el) return;
    const d = state.data;
    if (!d) { el.innerHTML = ""; return; }
    el.innerHTML = `
      <div class="panel-card p-4 sm:p-5" id="league-card">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h3 class="text-base font-extrabold text-slate-900 flex items-center gap-2"><i data-lucide="trophy" class="w-5 h-5 text-amber-500"></i>Haftalık Lig · ${esc(d.league_name)}</h3>
            <p class="text-[11px] text-slate-500 mt-0.5">${trTarih(d.start)} - ${trTarih(d.end)} · bitmesine ${kalanSure(d.seconds_left)} · ${d.players} katılımcı</p>
          </div>
          <div class="flex items-center gap-2">
            ${d.joined && d.my_rank ? `<span class="streak-pill">${d.my_rank}. sıra</span>` : ""}
            <span class="xp-pill">Bu hafta ${d.xp.week} XP</span>
          </div>
        </div>
        <p class="text-[11px] text-slate-500 mt-2">Her hafta ligin ilk ${d.winners} kişisi <strong>ücretsiz üniversite paketi</strong> kazanır (ligde en az ${d.min_players} katılımcı olmalı). Sıralama yalnızca XP'ye göre; eşitlikte o XP'ye önce ulaşan önde. Ödüller ekibimizin kontrolünden sonra verilir. Günde en fazla ${d.xp.daily_cap} XP kazanılır.</p>
        ${state.error ? `<p class="text-xs font-semibold text-rose-600 mt-2" id="league-error">${esc(state.error)}</p>` : ""}
        ${odulHtml(d.rewards)}
        ${d.joined ? tabloHtml(d) : katilimHtml(d)}
        ${d.joined ? `<div class="mt-3 flex items-center justify-between text-[11px] text-slate-400"><span>Takma adın: <strong>${esc(d.nickname)}</strong></span><button type="button" onclick="leaveLeague()" class="hover:underline">Ligden ayrıl</button></div>` : ""}
      </div>`;
    if (window.lucide) window.lucide.createIcons();
  }

  async function istek(url, opts) {
    const res = await fetch(url, opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "İşlem yapılamadı.");
    return data;
  }

  async function loadLeagueCard() {
    try {
      state.data = await istek("/api/league");
      state.error = "";
    } catch (_) {
      state.data = null;
    }
    render();
  }

  async function joinLeague() {
    const nickname = (document.getElementById("league-nickname") || {}).value || "";
    const accept = !!(document.getElementById("league-terms") || {}).checked;
    // Hata olursa kart yeniden çizilir; yazılanlar kaybolmasın.
    state.nickDraft = nickname;
    state.termsDraft = accept;
    try {
      state.data = await istek("/api/league/join", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ nickname, accept_terms: accept }),
      });
      state.error = "";
    } catch (err) {
      state.error = err.message;
    }
    render();
  }

  async function leaveLeague() {
    try {
      state.data = await istek("/api/league/leave", { method: "POST" });
      state.error = "";
    } catch (err) {
      state.error = err.message;
    }
    render();
  }

  async function redeemLeagueReward(id) {
    const sel = document.getElementById(`league-reward-uni-${id}`);
    if (!sel || !sel.value) return;
    try {
      const r = await istek(`/api/league/rewards/${id}/redeem`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ university_id: sel.value }),
      });
      const u = window.appState && window.appState.currentUser;
      if (u) {
        u.unlocked_universities = r.unlocked_universities;
        try { localStorage.setItem("auth_user", JSON.stringify(u)); } catch (_) {}
      }
      state.error = "";
      await loadLeagueCard();
    } catch (err) {
      state.error = err.message;
      render();
    }
  }

  function toggleLeagueTable() {
    state.showAll = !state.showAll;
    render();
  }

  Object.assign(window, { loadLeagueCard, joinLeague, leaveLeague, redeemLeagueReward, toggleLeagueTable });
})();
