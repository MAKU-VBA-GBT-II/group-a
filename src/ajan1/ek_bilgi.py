"""Ek bilgi dosyası: paket, kampanya türü ve kargo (Hilal, 26 Aralık).

Ajan 2 ana tablonun başlığının tam 19 sütun olmasını şart koşuyor (docs/mesaj-bicimi.md); fazladan
sütun bütün tabloyu reddettirir. Bu yüzden sözleşmeye girmeyen bilgiler ürün adresine bağlı ayrı bir
dosyaya yazılır: data/ajan1-ek-bilgi.csv. Ana tablo değişmez. Ajan 2 kullanmak isterse bu dosyayı
`rakip_site` + `urun_url` ile birleştirir.

- paket_turu / paket_adedi / paket_birim_miktar: "3'lü", "2x400 ml", "6 Adet", "5 Kitap Takım" gibi
  adlardan. Adet yazmayan set ("Ruj Seti") için adet boş kalır.
- birim_basi_fiyat: karşılaştırma fiyatı / paket adedi (adet biliniyorsa).
- kampanya_turu: karşılaştırmaya giren fiyatın türü (indirim, kampanya) ve karşılaştırmaya girmeyen
  koşullu fiyatların türleri (kart/üyelik, kupon, banka, çoklu alım, sepet tutarı, doğrulanmamış
  sepette indirimi). kosullu_fiyat: koşullu fiyatlardan en düşüğü.
- kargo: kartta "Kargo Bedava" yazıyorsa `ucretsiz`; yazmıyorsa boş (bilinmiyor). Sitelerin kargo
  eşikleri kategori sayfasında yazmadığı için toplanmaz.
Her sayının kaynağı ürün adresi, üretim zamanı çekilme zamanıdır (sözleşmedeki kural).
"""
import csv
import re

from . import ortak

YOL = ortak.KOK / "data" / "ajan1-ek-bilgi.csv"
ALANLAR = ["bizim_urun", "rakip_site", "urun_url", "paket_turu", "paket_adedi", "paket_birim_miktar",
           "birim_basi_fiyat", "kampanya_turu", "kosullu_fiyat", "kargo", "kaynak", "uretim_zamani"]

_SAYI = r"(\d+(?:[.,]\d+)?)"
_BIRIM = r"(ml|gr|g|lt|l)"
PAKET_KALIPLARI = [
    (re.compile(rf"\b(\d+)\s*x\s*{_SAYI}\s*{_BIRIM}\b"), lambda m: (int(m.group(1)), f"{m.group(2)} {m.group(3)}")),
    (re.compile(rf"\b{_SAYI}\s*{_BIRIM}\s*x\s*(\d+)\b"), lambda m: (int(m.group(3)), f"{m.group(1)} {m.group(2)}")),
    (re.compile(r"\b(\d+)\s*'?\s*(?:li|lı|lu|lü)\b"), lambda m: (int(m.group(1)), "")),
    (re.compile(r"\b(\d+)\s*(?:adet|kitap)\b"), lambda m: (int(m.group(1)), "")),
    (re.compile(r"\bikili\b"), lambda m: (2, "")),
    (re.compile(r"\büçlü\b"), lambda m: (3, "")),
]
SET = re.compile(r"\b(set(i|leri)?|kit(i|leri)?|paket|takım\w*)\b")

KAMPANYA_TURLERI = [
    ("sepette_dogrulanmadi", re.compile(r"sepette.*doğrulanmadı", re.I)),
    ("kart_uyelik", re.compile(r"kart|üye|uye|gold|platinum|card", re.I)),
    ("kupon", re.compile(r"kupon", re.I)),
    ("banka", re.compile(r"banka", re.I)),
    ("coklu_alim", re.compile(r"2\.|ikinci", re.I)),
    ("sepet_tutari", re.compile(r"tutar", re.I)),
]
KARGO_UCRETSIZ = re.compile(r"kargo bedava|ücretsiz kargo|kargo ücretsiz", re.I)


def paket(ad):
    """(paket_turu, adet ya da None, adet başı miktar). Çoklu paket kuralıyla (ortak.COKLU) aynı adlar."""
    kucuk = ortak._kucuk(ortak.hediyesiz(ad))
    for kalip, oku in PAKET_KALIPLARI:
        m = kalip.search(kucuk)
        if m:
            adet, miktar = oku(m)
            if adet >= 2:
                return "coklu", adet, miktar
    if SET.search(kucuk):
        return "set", None, ""
    return "tek", 1, ortak.birim_miktar(ad)


def kampanya_turu(fiyat_turu, kosullu):
    """Karşılaştırma fiyatının türü + koşullu fiyatların türleri, tekrarsız ve sıralı."""
    turler = []
    if fiyat_turu in ("indirimli", "kampanya"):
        turler.append("indirim" if fiyat_turu == "indirimli" else "kampanya")
    for etiket, _ in kosullu:
        tur = next((t for t, kalip in KAMPANYA_TURLERI if kalip.search(etiket)), "diger_kosullu")
        if tur not in turler:
            turler.append(tur)
    return ";".join(turler)


def satir(ana_satir, kosullu, kargo_metni):
    """Ana tablodaki bir satır için ek bilgi satırı."""
    tur, adet, miktar = paket(ana_satir["rakip_urun_adi"])
    fiyat = float(ana_satir["indirimli_fiyat"] or ana_satir["liste_fiyati"])
    kosullu_degerler = [v for v in (ortak.fiyat_oku(f) for _, f in kosullu) if v is not None]
    return {
        "bizim_urun": ana_satir["bizim_urun"],
        "rakip_site": ana_satir["rakip_site"],
        "urun_url": ana_satir["urun_url"],
        "paket_turu": tur,
        "paket_adedi": "" if adet is None else str(adet),
        "paket_birim_miktar": miktar,
        "birim_basi_fiyat": ortak.iki_ondalik(fiyat / adet) if adet else "",
        "kampanya_turu": kampanya_turu(ana_satir["fiyat_turu"], kosullu),
        "kosullu_fiyat": ortak.iki_ondalik(min(kosullu_degerler)) if kosullu_degerler else "",
        "kargo": "ucretsiz" if KARGO_UCRETSIZ.search(kargo_metni or "") else "",
        "kaynak": ana_satir["urun_url"],
        "uretim_zamani": ana_satir["cekilme_zamani"],
    }


def oku(yol=YOL):
    try:
        with open(yol, encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    except OSError:
        return []


def birlestir(eski, yeni, toplanan_ciftler, tablo):
    """Kısmi toplamada toplanmayan (ürün, site) çiftlerinin eski ek satırları kalır; ana tabloda
    olmayan adresler atılır, böylece ek dosya ana tablodan fazlasını söylemez."""
    adresler = {(s.get("rakip_site"), s.get("urun_url")) for s in tablo}
    kalan = [r for r in eski if (r.get("bizim_urun"), r.get("rakip_site")) not in toplanan_ciftler]
    gorulen, sonuc = set(), []
    for r in kalan + yeni:
        anahtar = (r.get("rakip_site"), r.get("urun_url"))
        if anahtar in adresler and anahtar not in gorulen:
            gorulen.add(anahtar)
            sonuc.append(r)
    return sonuc


def yaz(satirlar, yol=YOL):
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(".csv.tmp")
    with open(gecici, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=ALANLAR, lineterminator="\n")
        w.writeheader()
        w.writerows(satirlar)
    gecici.replace(yol)
