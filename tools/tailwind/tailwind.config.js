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

      // Başlık yüz: tanıtım sayfasındaki Fraunces panelde de kullanılıyor. İki taraf aynı
      // dili konuşsun diye; panel yalnız Plus Jakarta Sans'tayken ayrı bir ürün gibi duruyordu.
      fontFamily: {
        display: ["Fraunces", "Georgia", "serif"],
      },

      // KÖŞE YARIÇAPI: Tailwind'in kendi ölçeği (lg 8, xl 12, 2xl 16, 3xl 24) bu arayüzde
      // her şeyi balon gibi gösteriyordu. Ölçek sıkıştırıldı; sınıfları tek tek değiştirmek
      // yerine ölçeği değiştirmek 180 çağrı yerinde tutarlı bir hiyerarşi bırakıyor.
      borderRadius: {
        lg: "8px",      // düğme, giriş alanı
        xl: "10px",     // küçük kart, rozet kutusu
        "2xl": "14px",  // kart
        "3xl": "18px",  // bölüm kabı, şerit
      },

      // GÖLGE: Her kartın altındaki aynı gri bulanıklık yapay duruyordu. Ölçek hem
      // zayıflatıldı hem de mürekkep yeşiline boyandı; yükseklik artık sayfadan ayrılan
      // yüzeylerde (kip pencereleri) okunuyor, her kutuda değil.
      boxShadow: {
        sm: "0 1px 2px rgb(11 26 21 / 0.04)",
        DEFAULT: "0 1px 3px rgb(11 26 21 / 0.05)",
        md: "0 2px 6px rgb(11 26 21 / 0.06)",
        lg: "0 4px 12px rgb(11 26 21 / 0.07)",
        xl: "0 8px 24px rgb(11 26 21 / 0.08)",
        "2xl": "0 16px 40px rgb(11 26 21 / 0.10)",
      },
    },
  },
};
