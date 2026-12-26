"""D&R site parçası: Kitap ürünlerimiz için yalnızca kategori sayfasındaki kartları okur (26 Aralık).

26 Aralık incelemesi (Hilal'in bilgisayarındaki tarayıcıyla, ajan1-kaynak-ekleme adım 1–5):
- robots.txt kategori sayfalarına izin veriyor, Crawl-delay yok. Yasak olanlar arama (/search?,
  /Catalog/Search?), sepet ve hesap sayfaları ve sıralama filtresi (/*?SortOrder=). Sayfalama
  ?Page=N ile yapılıyor ve serbest.
- Kartlar sunucudan hazır geliyor (.prd-wrapper), sayfa başına 40 ürün.
- Kartın tamamı: [puan] / (yorum sayısı) / satış ya da favori sayısı / 'Ad Yazar' / yayınevi /
  [rozet, ör. 'Son 10 Günün En Düşük Fiyatı'] / [%10] / [üstü çizili fiyat] / fiyat. Yayınevi satırı
  fiyatın hemen önünde durduğu için satırlar yalnız rozet, fiyat ve durum alanından okunur.
- "Sepette" kutusu: 'Sepette' / '250,00 TL' / '157,25 TL'. Roman sayfasında 40 kitabın 17'sinde var.
  Şartsız olduğu henüz doğrulanmadı (Hilal, 26 Aralık: "doğrulayınca şartsız say"). Doğrulanana
  kadar sepette fiyatı karşılaştırmaya girmez, normal fiyat kullanılır ve sepette fiyatı
  koşullu fiyat olarak rapora yazılır. Doğrulama sonrası SEPETTE_DOGRULANDI = True yapılır.
- Ders Kitabı alınmadı: "Ders ve Sınav Kitapları" kategorisinin ilk 40 ürününün çoğu soru bankası
  ve deneme, kalanı sözlük ve meslek kitabı; kategori kuralı yanlış ürünleri içeri alırdı, ad
  kuralıyla ("konu anlatımlı", "ders kitabı") ilk sayfada hiç ürün eşleşmedi. Eşleşme tanımı
  Ajan 2 ile birlikte netleşince eklenebilir.
- Baş isim kuralı (karar 11) kitaplarda uygulanmaz: kitap adı ürünün türünü söylemez
  ("Bir Masal" bir roman olabilir). Ürün kategori sayfasıyla bulunur.
"""
import re

from . import ortak

SITE = "D&R"
ALAN = "https://www.dr.com.tr"

KATEGORILER = {  # bizim ürün -> (D&R kategori adı, adres); ajan1-alma kaynak tablosu
    "Roman": ("Roman", f"{ALAN}/kategori/kitap/edebiyat/roman/grupno=00211"),
    "Deneme": ("Deneme Yazın", f"{ALAN}/kategori/kitap/edebiyat/deneme-yazin/grupno=00129"),
    "Şiir Kitabı": ("Şiir", f"{ALAN}/kategori/kitap/edebiyat/siir/grupno=00225"),
    "Çocuk Kitabı": ("Çocuk ve Gençlik", f"{ALAN}/kategori/kitap/cocuk-ve-genclik/grupno=00884"),
}

BAS_ISIM_KURALI = False
SEPETTE_DOGRULANDI = False
SAYFA_BOYU = 40
KART_SECICI = ".prd-wrapper"

# Ad, başlıktaki bağlantının title niteliğinden okunur; kart metninde ad ile yazar aynı satırda
# yazıyor ("Bülbül Kristin Hannah"), başlık yalnız kitabın adını taşıyor.
KART_JS = """
() => [...document.querySelectorAll('%s')].map(c => {
  const a = c.querySelector('h3 a[href*="urunno="]') || c.querySelector('a[href*="urunno="]');
  const metin = e => (e ? e.innerText.trim() : '');
  return {
    ad: (a?.getAttribute('title') || metin(a)).trim(),
    url: a ? a.getAttribute('href') : null,
    // Yalnız rozet ve fiyat alanı (durum rozeti fiyat alanının içinde): kartın tamamında yayınevi satırı fiyatın hemen önünde
    // durur ve fiyat etiketi sanılır. Ad ve yazar ayrı okunur.
    satirlar: ['.prd-badge-container', '.prd-campaign-area']
      .map(s => metin(c.querySelector(s))).join('\\n').split('\\n').map(s => s.trim()).filter(Boolean),
    rozet: [],
    ustu_cizili: [...c.querySelectorAll('.prd-first-price s, .campaign-price-old')].map(e => e.innerText.trim()),
    kargo: metin(c.querySelector('.prd-cargo-container')),
    sepete_eklenebilir: !!c.querySelector('.js-add-basket'),
  };
})
""" % KART_SECICI

FIYAT = re.compile(r"^\d{1,3}(?:\.\d{3})*,\d{2}\s*TL$")
INDIRIM_ORANI = re.compile(r"^%\s*\d+$")
SEPETTE = re.compile(r"^sepette$", re.I)
KOSULLU = re.compile(r"kart|kupon|banka|üye|uye|tutar|2\.|ikinci", re.I)
# Fiyatın önünde yazan ama fiyatı şarta bağlamayan rozetler.
BILGI_ROZETI = re.compile(r"en düşük fiyat", re.I)


def kart_fiyatlari(satirlar, ad, ustu_cizili=()):
    """D&R kartından karşılaştırma fiyatı (ajan1-isleme §1).

    Karşılaştırma fiyatı: herkesin şartsız, peşin, tek ürün için ödediği ve sayfada görebildiğimiz
    en düşük fiyat. '%10' / '266,06 TL' / '239,56 TL' herkese açık indirimdir. 'Sepette' kutusu
    'Sepette' / normal fiyat / sepette fiyatı diye gelir; sepette fiyatı SEPETTE_DOGRULANDI olana
    kadar koşullu sayılır, karşılaştırmaya normal fiyat girer.
    """
    duz, kosullu, bilinmeyen = [], [], []
    etiket = None
    i = 0
    while i < len(satirlar):
        s = satirlar[i]
        if SEPETTE.match(s):
            fiyatlar = []
            while i + 1 + len(fiyatlar) < len(satirlar) and FIYAT.match(satirlar[i + 1 + len(fiyatlar)]):
                fiyatlar.append(satirlar[i + 1 + len(fiyatlar)])
            if len(fiyatlar) == 2:
                duz.append(fiyatlar[0])
                if SEPETTE_DOGRULANDI:
                    duz.append(fiyatlar[1])
                else:
                    kosullu.append(("Sepette (şartsız olduğu doğrulanmadı)", fiyatlar[1]))
            else:
                bilinmeyen.extend(("Sepette", f) for f in fiyatlar)
            i += 1 + len(fiyatlar)
            continue
        if FIYAT.match(s):
            if etiket is None or BILGI_ROZETI.search(etiket):
                duz.append(s)
            elif KOSULLU.search(etiket):
                kosullu.append((etiket, s))
            else:
                bilinmeyen.append((etiket, s))
        elif not INDIRIM_ORANI.match(s) and re.search(r"[A-Za-zÇĞİÖŞÜçğıöşü]{3,}", s) \
                and s != ad and not s.startswith(ad + " "):
            # Ad satırı ("Bülbül Kristin Hannah") ve '%10' etiket değildir; yayınevi ve satış
            # sayısı satırları fiyatın hemen önünde değilse etkisizdir (fiyattan önce son metin bakılır).
            etiket = s
        i += 1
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
        "bilinmeyen": bilinmeyen,
        "ustu_cizili_dogrulandi": (not indirimli) or any(ortak.fiyat_oku(u) == liste for u in ustu_cizili),
    }


def sayfa_adresi(taban, n):
    return taban if n == 1 else f"{taban}?Page={n}"


def kategori_oku(sayfa, urun, robots, bekleyici, iz, sinir=ortak.URUN_SINIRI):
    """Kategorinin sayfalarını ?Page=N ile gezer; ham kartları döner. Hata olursa iz'e yazar."""
    kat_adi, taban = KATEGORILER[urun]
    kartlar = []
    n = 1
    while len(kartlar) < sinir:
        adres = sayfa_adresi(taban, n)
        kayit = {"adres": adres, "zaman": ortak.simdi(), "robots": robots.izin_var_mi(adres[len(ALAN):])}
        iz.append(kayit)
        if not kayit["robots"]:
            kayit["sonuc"] = "robots.txt yasaklıyor, açılmadı"
            break
        kayit["bekleme_sn"] = bekleyici.bekle()
        durum = _ac(sayfa, adres, bekleyici, kayit)
        if durum != 200:
            break
        try:
            sayfa.wait_for_selector(KART_SECICI, timeout=15000)
        except Exception:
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
                break
        yeni = sayfa.evaluate(KART_JS)
        for k in yeni:
            k["bulma_yolu"] = f"{taban} s.{n}"
            k["cekilme_zamani"] = kayit["zaman"]
            k["markalar"] = []
        kayit["okunan"] = len(yeni)
        kartlar.extend(yeni)
        # Sonraki sayfanın bağlantısı sayfalama listesinde yoksa kategori bitti.
        if not sayfa.query_selector(f'.js-facet-pagination a[href$="?Page={n + 1}"]'):
            break
        n += 1
    return kat_adi, kartlar[:sinir]


def _ac(sayfa, adres, bekleyici, kayit):
    """Sitenin işaretlerine göre bekleme ve yeniden deneme: Gratis'teki ortak kural."""
    from .gratis import _ac as ortak_ac
    return ortak_ac(sayfa, adres, bekleyici, kayit)
