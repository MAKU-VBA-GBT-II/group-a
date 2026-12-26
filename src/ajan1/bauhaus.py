"""Bauhaus site parçası: Masa Lambası kategori sayfasındaki kartları okur (ikinci kaynak).

7 Aralık incelemesi (Hilal, #142):
- robots.txt kategori sayfalarına izin veriyor; yasak olanlar /urun ile başlayan yollar,
  arama (/search?q, /searchprime?q) ve sıralama (?sort=, &sort=). Ürün adresleri /urun ile
  başlamıyor (/nisaluce-banker-masa-lambasi-61605147), Crawl-delay yok.
- Yasal uyarı: önceden yazılı izin olmadan kopyalama yasak; telif hakları belirtilmek koşuluyla
  kişisel ve ticari olmayan amaçla malzeme indirilebilir. Açık bot yasağı yok: IKEA, Koton ve
  D&R gibi gri alan, aynı koşullar (düşük hacim, bekleme, yalnız ad ve fiyat, kaynak gösterilerek).
- Sayfa 24 ürünle açılıyor; kaydırınca devamı /service/list/category?...&sort= adresinden
  geliyor ve bu adres robots.txt'de yasak (/*&sort=). Bu yüzden kaydırılmaz: ?sayfa=N adresi
  ilk N×24 ürünü sunucuda tek seferde çiziyor (Masa Lambası'nda ?sayfa=6 → 97 ürün).
  ?sayfa= robots'ta serbest. Tek istekle en fazla 100 ürün alınır.
- Kart: h3.prodName ad, .subInfo marka; .priceBox içinde indirimde 'del.price.old' liste
  fiyatı + '.percent' + '.price.new' indirimli fiyat, indirimsiz tek '.price'.
- "Sadece Mağazada" rozetli ürünler (97'de 9) internetten satılmıyor ama fiyatı sayfada
  herkese açık; satır yazılır, rapora sayılır.
"""
import math
import re

from . import ortak

SITE = "Bauhaus"
ALAN = "https://www.bauhaus.com.tr"

KATEGORILER = {  # bizim ürün -> (Bauhaus kategori adı, adres)
    "Masa Lambası": ("Masa Lambası", f"{ALAN}/bauhaus-aydinlatma-ve-elektro-ev-aydinlatmalari-masa-lambasi"),
}

SAYFA_BOYU = 24
KART_SECICI = "ul.prodList > li"

KART_JS = """
() => [...document.querySelectorAll('%s')].map(c => {
  const a = c.querySelector('a[href]');
  const detay = c.querySelector('.prodDetail') || c;
  const marka = (c.querySelector('.subInfo')?.innerText || '').trim();
  return {
    ad: (c.querySelector('h3.prodName')?.innerText || a?.getAttribute('title') || '').trim(),
    markalar: marka ? [marka] : [],   // marka ayrı satırda: baş isim kuralında ürün adından atılır (karar 11)
    url: a ? a.getAttribute('href').trim() : null,
    satirlar: detay.innerText.split('\\n').map(s => s.trim()).filter(Boolean),
    rozet: [],
    ustu_cizili: [...c.querySelectorAll('.priceBox del')].map(e => e.innerText.trim()),
    sadece_magazada: /Sadece Mağazada/i.test(c.innerText),
  };
})
""" % KART_SECICI

FIYAT = re.compile(r"\d{1,3}(?:\.\d{3})*,\d{2}\s*TL")
KOSULLU = re.compile(r"sepette|kart|üye|uye|kupon|banka", re.I)


def kart_fiyatlari(satirlar, ad, ustu_cizili=()):
    """Bauhaus kartından karşılaştırma fiyatı (ajan1-isleme §1).

    İndirimde üstü çizili liste fiyatı ve indirimli fiyat yan yana yazılır
    ('5.700,00 TL %47' / '2.990,00 TL'); indirim herkese açıktır, karşılaştırmaya indirimli girer.
    """
    duz, kosullu = [], []
    for s in satirlar:
        for f in FIYAT.findall(s):
            (kosullu.append(("şartlı fiyat", f)) if KOSULLU.search(s) else duz.append(f))
    if not duz:
        return None
    degerler = sorted({ortak.fiyat_oku(x) for x in duz}, reverse=True)
    liste = degerler[0]
    indirimli = degerler[-1] if len(degerler) > 1 else None
    ham = next(x for x in duz if ortak.fiyat_oku(x) == (indirimli or liste))
    return {
        "liste": liste,
        "indirimli": indirimli,
        "ham": ham,
        "kosullu": kosullu,
        "bilinmeyen": [],
        "ustu_cizili_dogrulandi": (not indirimli) or any(ortak.fiyat_oku(u) == liste for u in ustu_cizili),
    }


def sayfa_adresi(taban, n):
    return taban if n == 1 else f"{taban}?sayfa={n}"


def kategori_oku(sayfa, urun, robots, bekleyici, iz, sinir=ortak.URUN_SINIRI):
    """Tek istekle ilk `sinir` ürünü açar (?sayfa=N); kaydırma yapılmaz (yasak servis adresi)."""
    kat_adi, taban = KATEGORILER[urun]
    n = math.ceil(sinir / SAYFA_BOYU)
    adres = sayfa_adresi(taban, n)
    kayit = {"adres": adres, "zaman": ortak.simdi(), "robots": robots.izin_var_mi(adres[len(ALAN):])}
    iz.append(kayit)
    if not kayit["robots"]:
        kayit["sonuc"] = "robots.txt yasaklıyor, açılmadı"
        return kat_adi, []
    kayit["bekleme_sn"] = bekleyici.bekle()
    durum = _ac(sayfa, adres, bekleyici, kayit)
    if durum != 200:
        return kat_adi, []
    try:
        sayfa.wait_for_selector(KART_SECICI, timeout=15000)
    except Exception:
        # Sayfa geç çizilebilir (Gratis'teki kural, #142): bekleme kuralına uyarak bir kez yeniden yüklenir.
        kayit["kart_bekleme_tekrar"] = True
        try:
            kayit["tekrar_bekleme_sn"] = bekleyici.bekle()
            yanit = sayfa.reload(wait_until="domcontentloaded", timeout=45000)
            if yanit is not None:
                kayit["durum"] = yanit.status
            sayfa.wait_for_selector(KART_SECICI, timeout=30000)
        except Exception:
            kayit["sonuc"] = "ürün kartı bulunamadı (yeniden yüklemede de)"
            kayit["sayfa_teshisi"] = ortak.sayfa_teshisi(sayfa)
            return kat_adi, []
    kartlar = sayfa.evaluate(KART_JS)
    # Girdi kontrolü: ?sayfa=N gerçekten N sayfayı çizdi mi? Yalnız ilk 24 geldiyse adres
    # kuralı değişmiş olabilir; eksik veri sessizce geçmesin.
    if len(kartlar) <= SAYFA_BOYU and n > 1:
        kayit["uyari"] = f"?sayfa={n} yalnız {len(kartlar)} kart çizdi; sayfa adresi kuralı değişmiş olabilir"
    for i, k in enumerate(kartlar):
        k["bulma_yolu"] = f"{taban} s.{i // SAYFA_BOYU + 1}"
        k["cekilme_zamani"] = kayit["zaman"]
    kayit["okunan"] = len(kartlar)
    kayit["sadece_magazada"] = sum(1 for k in kartlar if k.get("sadece_magazada"))
    return kat_adi, kartlar[:sinir]


def _ac(sayfa, adres, bekleyici, kayit):
    """Gratis'teki kurallarla aynı: 429 ve zaman aşımında site işaretine uyulur."""
    from .gratis import _ac as ortak_ac
    return ortak_ac(sayfa, adres, bekleyici, kayit)
