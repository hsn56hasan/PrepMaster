// Tarayıcıda oluşan hataları sunucuya bildirir (/api/client-errors → Yönetim paneli → Hatalar).
// Diğer betiklerden ÖNCE yüklenir. Sayfa başına en fazla 5 bildirim, aynı hata bir kez;
// adresteki sorgu dizesi gönderilmez (?token=... gibi değerler kaydedilmesin).
(function () {
  if (window.__pkErrorReporter) return;
  window.__pkErrorReporter = true;

  const MAX_REPORTS = 5;
  const seen = new Set();
  let sent = 0;

  function appVersion() {
    const s = document.querySelector('script[src*="/static/js/app.js"]');
    const m = s && s.getAttribute("src").match(/[?&]v=([0-9.]+)/);
    return m ? "web " + m[1] : "web";
  }

  function report(payload) {
    if (sent >= MAX_REPORTS) return;
    const key = (payload.message || "") + "|" + (payload.source || "") + "|" + (payload.line || "");
    if (seen.has(key)) return;
    seen.add(key);
    sent += 1;
    const body = JSON.stringify(Object.assign({
      kind: "web",
      page: location.pathname,
      app_version: appVersion(),
    }, payload));
    try {
      // keepalive: sayfa kapanırken de gönderilsin. Bildirim hatası yeni bildirim doğurmasın diye sessiz.
      fetch("/api/client-errors", { method: "POST", headers: { "Content-Type": "application/json" }, body, keepalive: true })
        .catch(function () {});
    } catch (_) {}
  }

  function clip(s, n) {
    return String(s == null ? "" : s).slice(0, n);
  }

  window.addEventListener("error", function (e) {
    // Yüklenemeyen resim/betik gibi kaynak hataları (e.error yok, hedef bir öğe) bildirilmez.
    if (!e || (e.target && e.target !== window && !e.error)) return;
    // Başka kaynaktan gelen betiklerin hataları (Instagram/Facebook uygulama içi
    // tarayıcısının iabjs:// betikleri, eklentiler, dış siteler) bizim kodumuz değil.
    if (e.filename && e.filename.indexOf(location.origin + "/") !== 0) return;
    report({
      message: clip(e.message || (e.error && e.error.message) || "Bilinmeyen hata", 1000),
      source: clip(e.filename, 500),
      line: e.lineno || null,
      column: e.colno || null,
      stack: clip(e.error && e.error.stack, 8000),
    });
  }, true);

  window.addEventListener("unhandledrejection", function (e) {
    const r = e && e.reason;
    const message = r && r.message ? r.message : (typeof r === "string" ? r : "İşlenmemiş Promise reddi");
    report({ message: clip("Promise: " + message, 1000), stack: clip(r && r.stack, 8000) });
  });
})();
