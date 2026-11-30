// Site CSS'i: static/css/tailwind.css bu ayarla derlenir (Tailwind CDN yerine).
// Derlemek için:  cd tools/tailwind  →  npm install  →  npm run build
// HTML'de ya da JS'te YENİ bir Tailwind sınıfı kullandıktan sonra yeniden derleyip tailwind.css'i commit edin;
// derlenmeyen sınıf canlıda stilsiz görünür (backend/test_tailwind_css.py bunu yakalar).
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const STATIC = path.resolve(__dirname, "../../static");

// Renk paleti tek kaynaktan okunur: static/js/theme_palette.js (tarayıcıda da aynı dosya yükleniyor).
function readPalette() {
  const code = fs.readFileSync(path.join(STATIC, "js/theme_palette.js"), "utf8");
  const sandbox = { window: {} };
  vm.runInNewContext(code, sandbox);
  return sandbox.window.PREPKAMPUS_PALETTE;
}

const { emerald, sage, ink } = readPalette();

module.exports = {
  darkMode: "class",
  content: [
    path.join(STATIC, "*.html"),
    path.join(STATIC, "js/**/*.js"),
  ],
  theme: {
    extend: {
      // theme_palette.js'nin CDN yapılandırmasına yaptığıyla birebir aynı eşleme.
      colors: { blue: emerald, sky: emerald, indigo: sage, brand: emerald, sage, slate: ink, gray: ink },
    },
  },
};
