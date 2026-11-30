"""
Site CSS'i Tailwind CDN yerine derlenmiş static/css/tailwind.css'ten gelir (tools/tailwind).
HTML'e ya da JS'e yeni bir Tailwind sınıfı eklenip CSS yeniden derlenmezse o sınıf canlıda
stilsiz görünür. Bu test kullanılan sınıfların derlenmiş CSS'te karşılığı olduğunu denetler.
Başarısız olursa:  cd tools/tailwind  →  npm install  →  npm run build
"""
import re
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC = BASE_DIR / "static"
CSS_PATH = STATIC / "css" / "tailwind.css"
PAGES = ("index.html", "admin.html", "kvkk.html")

# Tailwind yardımcı sınıfı gibi görünen belirteçler (önekler: sm:, hover:, dark: ...).
_UTILITY = re.compile(
    r"^-?(?:[a-z0-9-]+:)*-?(?:"
    r"bg|text|p|px|py|pt|pb|pl|pr|m|mx|my|mt|mb|ml|mr|w|h|min-w|min-h|max-w|max-h|gap|gap-x|gap-y|"
    r"space-x|space-y|rounded(?:-[a-z]+)?|border(?:-[a-z]+)?|shadow|font|leading|tracking|z|top|left|right|"
    r"bottom|inset|inset-x|inset-y|opacity|ring|ring-offset|from|via|to|col-span|row-span|grid-cols|"
    r"grid-rows|items|justify|self|content|overflow|overflow-x|overflow-y|translate-x|translate-y|scale|"
    r"rotate|duration|ease|delay|cursor|order|object|aspect|line-clamp|whitespace|break|decoration|"
    r"backdrop-blur|blur|divide|divide-x|divide-y|place-items|place-content|fill|stroke|outline|select|"
    r"pointer-events|animate|shrink|grow|basis|list|accent|caret|columns"
    r")-[^\s]+$"
)
_CLASS_ATTR = re.compile(r"""class(?:Name)?=(["'])([^"'`${}]*)\1""")


def _css_escape(token: str) -> str:
    """Tailwind'in seçicide kaçışladığı karakterler: . / : [ ] ( ) % # ! & > + ~ * = ' @
    Virgül ters bölüyle değil onaltılık kodla kaçışlanır: "," → "\\2c ".
    """
    out = re.sub(r"([.:/\[\]()%#!&>+~*='@])", lambda m: "\\" + m.group(1), token)
    return out.replace(",", "\\2c ")


def _used_utilities():
    files = [STATIC / p for p in PAGES] + sorted((STATIC / "js").glob("*.js"))
    found = {}
    for f in files:
        text = f.read_text(encoding="utf-8")
        for _, attr in _CLASS_ATTR.findall(text):
            for tok in attr.split():
                if _UTILITY.match(tok):
                    found.setdefault(tok, f.name)
    return found


class TailwindCssTest(unittest.TestCase):
    def test_sayfalar_cdn_yerine_derlenmis_css_kullanir(self):
        for name in PAGES:
            html = (STATIC / name).read_text(encoding="utf-8")
            with self.subTest(sayfa=name):
                self.assertNotIn("cdn.tailwindcss.com", html)
                self.assertIn('href="/static/css/tailwind.css', html)

    def test_kullanilan_siniflar_derlenmis(self):
        css = CSS_PATH.read_text(encoding="utf-8")
        # Sitenin kendi sınıfları (ör. .top-nav-link, .rotate-y-180) Tailwind'den değil bu dosyalardan gelir.
        own = "".join((STATIC / "css" / n).read_text(encoding="utf-8") for n in ("style.css", "premium.css"))
        used = _used_utilities()
        self.assertGreater(len(used), 300, "Sınıf taraması bozulmuş görünüyor")
        missing = {t: f for t, f in used.items()
                   if "." + _css_escape(t) not in css and "." + _css_escape(t) not in own}
        self.assertEqual(missing, {}, "tailwind.css eski: tools/tailwind içinde 'npm run build' çalıştırın")

    def test_marka_paleti_derlenmis(self):
        css = CSS_PATH.read_text(encoding="utf-8")
        # theme_palette.js: blue → zümrüt (600 = #059669 = rgb 5 150 105)
        rule = re.search(r"\.bg-blue-600\{[^}]*\}", css)
        self.assertIsNotNone(rule)
        self.assertIn("5 150 105", rule.group(0))


if __name__ == "__main__":
    unittest.main()
