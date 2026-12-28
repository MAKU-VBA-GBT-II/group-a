"""Ajan 1 ortak iskelet: her site için aynı kalan parçalar.

Skill'ler: skills/ajan1-alma, skills/ajan1-isleme, skills/ajan1-teslim.
Site parçaları (gratis.py, ileride ikea.py ...) yalnızca kartları okur;
bekleme, robots.txt, fiyat okuma, eşleştirme, eleme ve tablo burada.
"""
import csv
from functools import lru_cache
import os
import random
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
TR = timezone(timedelta(hours=3))

SUTUNLAR = [
    "bizim_urun", "kategori", "rakip_urun_adi", "eslesme_yontemi", "eslesme_guveni",
    "birim_miktar", "ham_fiyat_metni", "liste_fiyati", "indirimli_fiyat", "fiyat_turu",
    "kdv_dahil", "para_birimi", "stok_durumu", "rakip_site", "urun_url", "bulma_yolu",
    "cekilme_zamani", "arac", "elendi",
]

URUN_SINIRI = 100          # kategori başına en fazla ürün (ajan1-alma, kural 3)
BEKLEME_ARALIGI = (3, 5)   # site bir şey söylemiyorsa (ajan1-alma, kural 2)
ZAMAN_ASIMI_BEKLEME = 30   # sayfa hiç cevap vermezse "yavaşla" işareti sayılır (28 Kasım, Ruj)


def simdi():
    return datetime.now(TR).replace(microsecond=0).isoformat()


# ---------------------------------------------------------------- robots.txt
class Robots:
    """Basit robots.txt okuyucu: '*' ve '$' destekli, en uzun kural kazanır.

    Python'un urllib.robotparser'ı '*' joker karakterini tanımıyor ve ilk
    eşleşen kuralı uyguluyor; Gratis'te en başta 'Allow: /' olduğu için her
    adresi serbest sanardı. Bu yüzden Google'ın kullandığı kural uygulanır.
    """

    def __init__(self, metin, ajan="*"):
        self.kurallar = []
        # Crawl-delay yalnız bizim gruptan ('*') okunur. Önceden dosyadaki ilk
        # Crawl-delay alınıyordu; başka bir bota yazılmış süre bize uygulanabiliyordu.
        self.crawl_delay = None
        grup, aktif = [], False
        for satir in metin.splitlines():
            satir = satir.split("#", 1)[0].strip()
            if ":" not in satir:
                continue
            anahtar, deger = [s.strip() for s in satir.split(":", 1)]
            anahtar = anahtar.lower()
            if anahtar == "user-agent":
                if grup and (self.kurallar or self.crawl_delay is not None):
                    break  # '*' grubu bitti
                aktif = deger == ajan
                grup.append(deger)
            elif aktif and anahtar in ("allow", "disallow") and deger:
                self.kurallar.append((anahtar == "allow", deger))
            elif aktif and anahtar == "crawl-delay":
                try:
                    self.crawl_delay = float(deger)
                except ValueError:
                    pass  # okunamayan süre yok sayılır; 3-5 sn rastgele bekleme geçerli kalır

    @staticmethod
    def _desen(kural):
        r = re.escape(kural).replace(r"\*", ".*")
        if r.endswith(r"\$"):
            r = r[:-2] + "$"
        return re.compile(r)

    def izin_var_mi(self, yol):
        en_iyi = None  # (uzunluk, izin)
        for izin, kural in self.kurallar:
            if self._desen(kural).match(yol):
                aday = (len(kural), izin)
                if en_iyi is None or aday > en_iyi:
                    en_iyi = aday
        return True if en_iyi is None else en_iyi[1]


# ---------------------------------------------------------------- bekleme
class Bekleyici:
    """Sıra: Crawl-delay > 429'un istediği süre > 3-5 sn rastgele."""

    def __init__(self, crawl_delay=None):
        self.crawl_delay = crawl_delay
        self.sayac_429 = 0
        self.sayac_zaman_asimi = 0

    def bekle(self):
        if self.crawl_delay:
            sure = max(self.crawl_delay, BEKLEME_ARALIGI[0])
        else:
            sure = random.uniform(*BEKLEME_ARALIGI)
        time.sleep(sure)
        return round(sure, 1)


class SiteBirakildi(Exception):
    """İkinci 429'da ya da ikinci zaman aşımında site bırakılır (ajan1-alma, kural 2)."""


# ---------------------------------------------------------------- fiyat
def fiyat_oku(metin):
    """'1.299,90 TL' / '₺1.299,90' -> 1299.90 ; okunamazsa None."""
    m = re.search(r"(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?", metin or "")
    if not m:
        return None
    tam = m.group(1).replace(".", "")
    kurus = (m.group(2) or "0").ljust(2, "0")
    return round(float(f"{tam}.{kurus}"), 2)


def iki_ondalik(x):
    return "" if x is None else f"{x:.2f}"


# ---------------------------------------------------------------- eşleştirme
def _kucuk(s):
    return s.replace("I", "ı").replace("İ", "i").lower()


def eslesme_tanimlari(yol=KOK / "docs" / "eslesme-tanimlari.md"):
    """docs/eslesme-tanimlari.md tablosunu okur: ürün -> kurallar."""
    tanim = {}
    for satir in Path(yol).read_text(encoding="utf-8").splitlines():
        h = [s.strip() for s in satir.strip().strip("|").split("|")]
        if len(h) != 9 or not h[0].isdigit():
            continue
        _, kategori, urun, liste, dahil, haric, birim, makul, _ = h
        gratis_kat = site_kat = None
        # "Gratis kategori: X; ifadeler" ya da "D&R kategori: X" (26 Aralık): sitenin kendi
        # kategorisindeki ürünler dahil sayılır (#122); ifadeler ayrıca aranır.
        m = re.match(r"(Gratis|D&R) kategori:\s*([^;]+);?\s*(.*)", dahil)
        if m:
            site_kat, dahil = (m.group(1), m.group(2).strip()), m.group(3)
            if m.group(1) == "Gratis":
                gratis_kat = site_kat[1]
        a, b = [float(x.replace(".", "").replace(",", ".")) for x in re.findall(r"[\d.,]+", makul)[:2]]
        tanim[urun] = {
            "kategori": kategori,
            "liste": float(liste),
            "dahil": [_kucuk(x.strip()) for x in dahil.split(",") if x.strip()],
            "haric": [_kucuk(x.strip()) for x in haric.split(",") if x.strip()],
            "birim": birim,
            "makul": (a, b),
            "gratis_kategori": gratis_kat,
            "site_kategori": site_kat,
        }
    return tanim


def web_liste_fiyatlari(yol=KOK / "data" / "urun-listesi-web.csv"):
    with open(yol, encoding="utf-8") as f:
        return {r["urun"]: (r["kategori"], float(r["liste_fiyati"])) for r in csv.DictReader(f)}


def birim_miktar(ad):
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(ml|gr|g|lt|l|adet)\b", _kucuk(ad))
    return f"{m.group(1)} {m.group(2)}" if m else ""


def birim_uyumlu(beklenen, ad):
    """Beklenen birim/miktar (eşleşme tanımları) ile ürün adındaki miktarı karşılaştırır.

    - Aralık verilmişse ("300–600 ml", "10.000–20.000 mAh") adındaki aynı birimli sayı aralıkta mı?
      Adında o birim yoksa bilinemez (None).
    - Yalnız "1 adet" / "1 kitap" gibi tek parça bekleniyorsa uyumludur; çoklu paket ayrıca
      elenir (kural 5). (28 Kasım: önceki sürüm bu ürünlerde None döndürüp Ruj ve Masa
      Lambası'na hiç "yuksek" vermiyordu; Sema'nın #124 incelemesi.)
    """
    k = _kucuk(ad)
    aralik = re.search(r"([\d.]+)\s*[–-]\s*([\d.]+)\s*(ml|mah|gr|g|cm)\b", _kucuk(beklenen))
    if aralik:
        birim = aralik.group(3)
        miktar = re.search(r"(\d+(?:[.,]\d+)?)\s*" + birim + r"\b", k)
        if not miktar:
            return None
        sayi = lambda x: float(x.replace(".", "").replace(",", ".")) if "." in x and len(x.split(".")[-1]) == 3 \
            else float(x.replace(",", "."))
        return sayi(aralik.group(1)) <= sayi(miktar.group(1)) <= sayi(aralik.group(2))
    if re.match(r"\s*1\s+(adet|kitap|çift)\b", _kucuk(beklenen)):
        return True
    return None


# İngilizce ifadeler yazıldığı gibi aranır, Türkçe ifadeler ek alabilir (#123 karar 7).
# Bir ifadenin bütün kelimeleri bu listedeyse İngilizce sayılır; eşleşme tanımlarındaki
# İngilizce ifadelerin kelimeleri. Yeni İngilizce ifade eklenince kelimesi de buraya eklenir.
INGILIZCE = set("""after balm body bronzer car carpet cat conditioner contour cream de dog dry eau edp
edt eye foundation gloss hair hand humidifier lip lipstick liner liquid lotion mask matte mist
moisturiser moisturizer moisturizing night parfum perfume pet professionals
professionnel protection room self set shampoo
spray stick sun sunblock sunglasses sunscreen tan tanning tester toilette""".split())

TR_HARF = "a-zçğıöşü"
YUMUSAMA = {"k": "ğ", "p": "b", "t": "d", "ç": "c"}   # stik -> stiği, kitap -> kitabı


# Türkçe ad ve isim ekleri (iyelik, tamlama, durum, çoğul, -lı): "şampuanı", "kremi",
# "güneşten", "lambaları", "pudrası", "nemlendiricili". Yalnız bu ekler kabul edilir; rastgele
# devam kabul edilmez, yoksa "ayt" kökü "Aydınlatıcı"yı yakalar.
EK = (r"(?:lar|ler|ları|leri|sı|si|su|sü|nın|nin|nun|nün|ın|in|un|ün|ı|i|u|ü|dan|den|tan|ten|"
      r"da|de|ta|te|ya|ye|yı|yi|yu|yü|a|e|la|le|yla|yle|lı|li|lu|lü|lık|lik)")
UNLU = "aeıioöuü"


def _kelime_deseni(kelime, turkce):
    son = rf"(?![{TR_HARF}\d])"
    if not turkce:
        return re.escape(kelime) + son
    govde = re.escape(kelime) + rf"(?:'?{EK}){{0,3}}"
    if kelime[-1] in YUMUSAMA:   # ünsüz yumuşaması yalnız ünlüyle başlayan ekten önce: stik / stiği
        yumusak = re.escape(kelime[:-1] + YUMUSAMA[kelime[-1]]) + rf"(?=[{UNLU}])(?:{EK}){{1,3}}"
        govde = f"(?:{govde}|{yumusak})"
    return govde + son


@lru_cache(maxsize=None)
def ifade_deseni(ifade):
    """Bir dahil/hariç ifadesinin düzenli ifadesi (karar 7).

    Kelime başından aranır; önünde harf olamaz ("Pahalı" içindeki "halı"), rakam olabilir
    ("50SPF"). Türkçe ifadelerin her kelimesi ek alabilir ("güneşten koruyucu" →
    "güneş koruyucu"); İngilizce ifadeler ek almaz ("car shampoo", "Care Shampoo"yu yakalamaz).
    """
    kelimeler = ifade.split()
    turkce = not all(k in INGILIZCE for k in kelimeler)
    govde = r"\s+".join(_kelime_deseni(k, turkce) for k in kelimeler)
    return re.compile(rf"(?<![{TR_HARF}])" + govde)


def _iki_kucuk(ad):
    """Büyük "I" Türkçede "ı", İngilizcede "i" olur ("LIPSTICK"): iki okuma da denenir."""
    return {_kucuk(ad), ad.replace("İ", "i").lower()}


def _var(ifade, okumalar):
    d = ifade_deseni(ifade)
    return any(d.search(k) for k in okumalar)


# ---------------------------------------------------------------- baş isim (karar 11)
GENEL_ISIMLER = ["krem", "losyon", "serum", "sprey", "jel", "süt", "stik", "cream", "lotion", "spray"]
# Eşleşme tanımlarında olmayan ama ürün adlarında baş isim olarak geçen kozmetik ürünleri
# (#123 incelemesindeki örnekler: "Güneş Pudrası", "Nemlendirici Duş Jeli"). Bunlar bizim
# ürünümüz değil; baş isim bunlardan biriyse ürün bizim kategorimize girmez.
BASKA_URUNLER = ["pudra", "duş jeli", "allık", "maskara", "oje", "tonik", "yüz yıkama jeli",
                 "temizleme jeli", "makyaj bazı", "kapatıcı", "fondöten", "foundation", "deodorant",
                 "conditioner", "bronzer", "bronzlaştırıcı"]
BIRIMLER = {"ml", "gr", "g", "cm", "mm", "lt", "l", "kg", "adet", "spf", "w", "mah", "x"}
BAGLAC = re.compile(r"\s(?:&|ve|\+|and)\s|2'?si\s*1\s*arada", re.I)
ARADA = re.compile(r"2'?si\s*1\s*arada", re.I)
SIFAT_EKI = re.compile(r"(ıcı|ici|ucu|ücü)$")   # nemlendirici, onarıcı: sıfat da olabilir


def bas_isim_sozlugu(tanimlar, kategori=None):
    """İfade -> sahibi (bizim ürün adı ya da 'başka'); yalnız aynı kategorinin ürünleri.

    Dahil ifadeleri ürünün kendisidir. Hariç listelerinden yalnız çok kelimeli ifadeler
    ("saç kremi", "duş jeli", "kuru şampuan") başka bir ürün sayılır; tek kelimelik hariç
    ifadeler ("saç", "dudak", "vücut") çoğu zaman bir niteliktir ("Yağlı Saç Derisi İçin"),
    baş isim sayılmaz. Bilinen başka ürünler BASKA_URUNLER'dedir.
    """
    sozluk = {}
    secili = {u: t for u, t in tanimlar.items() if kategori is None or t["kategori"] == kategori}
    for urun, t in secili.items():
        for h in t["haric"]:
            if len(h.split()) > 1:
                sozluk.setdefault(h, "başka")
    for b in BASKA_URUNLER:
        sozluk.setdefault(b, "başka")
    for urun, t in secili.items():
        for d in t["dahil"]:
            if not d.startswith("d&r kategori"):
                sozluk[d] = urun
    return sozluk


def _sadelestir(ad, markalar=()):
    """Marka, sayı ve birimler atılır (karar 11, adım 1–2). Kelime listesi döner."""
    k = ad
    adaylar = {v for x in markalar if x for v in _iki_kucuk(x)}
    for m in sorted(adaylar, key=len, reverse=True):
        if k.startswith(m + " ") or k == m:
            k = k[len(m):]
            break
    kelimeler = re.findall(rf"[{TR_HARF}0-9'&+.%]+", k)
    return [w for w in kelimeler if not re.search(r"\d", w) and w.strip(".") not in BIRIMLER
            and w not in {"&", "+", "%"}]


def _genel_mi(kelime):
    return any(re.fullmatch(_kelime_deseni(g, g not in INGILIZCE), kelime) for g in GENEL_ISIMLER)


def _bas_isim_konum(kelimeler, sozluk):
    """Kelimeleri sondan başa okur; ilk ürün adı baş isimdir (karar 11, adım 3–5).

    Genel isimler (krem, serum, sprey...) tek başına baş isim sayılmaz, tür önündeki
    tamlayandan gelir: "Güneş Serumu" → güneş, "Nemlendirici Gündüz Kremi" → nemlendirici.
    Çok kelimeli ifadeler önce denenir ("saç kremi", "night cream").
    Döner: (ifade, sahibi, başladığı kelimenin sırası) ya da None (belirsiz).
    """
    ifadeler = sorted(sozluk, key=lambda x: -len(x.split()))
    j = len(kelimeler)
    while j > 0:
        for ifade in ifadeler:
            n = len(ifade.split())
            if n > j or (n == 1 and _genel_mi(kelimeler[j - 1])):
                continue
            if ifade_deseni(ifade).fullmatch(" ".join(kelimeler[j - n:j])):
                return ifade, sozluk[ifade], j - n
        j -= 1
    return None


def _bas_isim_parca(kelimeler, sozluk):
    b = _bas_isim_konum(kelimeler, sozluk)
    return b[:2] if b else None


def bas_isimler(ad, sozluk, markalar=()):
    """Ürün adının baş isim(ler)i. Bağlaçla birleşen iki baş isim (karar 11, adım 6) çok
    işlevli ürün demektir; her parça ayrı okunur.

    Bağlaçtan sonraki parçada baş ismin önünde bir sıfat varsa bağlaç iki ürünü değil iki
    sıfatı bağlıyordur: "Nemlendirici, Onarıcı ve Aydınlatıcı Güneş Kremi" bir güneş kremidir
    ("nemlendirici" onu niteler). Böyle adlar bölünmeden bir bütün olarak okunur. "Şampuan &
    Duş Jeli"de bağlaçtan sonraki parça doğrudan baş isimle başlar; iki ürün sayılır.
    Bağlaçtan önceki parça bir ürün adıyla bitiyorsa da bağlaç iki ürünü bağlar: "Şampuan ve
    Canlandırıcı Duş Jeli" iki üründür. "-ıcı/-ici" ile biten ad (nemlendirici) burada sıfat
    olabileceği için bu sayılmaz: "Nemlendirici ve Aydınlatıcı Güneş Kremi" bir güneş kremidir."""
    en_iyi = []
    for okuma in sorted(_iki_kucuk(ad)):   # "LIPSTICK" hem "lıpstıck" hem "lipstick" okunur
        okuma = re.split(r"\s[-–]\s", okuma)[0]   # "Ad - açıklama": açıklama baş isim taşımaz
        metin = " " + okuma + " "
        ayraclar = [m.group(0) for m in BAGLAC.finditer(metin)]
        parcalar = BAGLAC.split(metin)
        sonuc = []
        sifat_baglaci = False
        onceki_urunle_biter = False
        for i, parca in enumerate(parcalar):
            kelimeler = _sadelestir(parca, markalar if i == 0 else ())
            b = _bas_isim_konum(kelimeler, sozluk)
            if b:
                sonuc.append(b[:2])
                # "2'si 1 arada" iki ürünü bağlamaz, çok işlevliliği duyurur; bu kurala girmez
                if (i > 0 and b[2] > 0 and not ARADA.search(ayraclar[i - 1])
                        and not onceki_urunle_biter):
                    sifat_baglaci = True
            onceki_urunle_biter = bool(b) and b[2] + len(b[0].split()) == len(kelimeler) \
                and not SIFAT_EKI.search(kelimeler[-1])
        if sifat_baglaci:
            b = _bas_isim_parca(_sadelestir(okuma, markalar), sozluk)
            sonuc = [b] if b else []
        if len(sonuc) > len(en_iyi):
            en_iyi = sonuc
    return en_iyi


# Hediye ürünün fiyatı ve türü karşılaştırmayı etkilemez (Hilal, #129): "Duş Jeli 500 ml,
# Banyo Lifi Hediyeli", "Şampuan 400 ml + Saç Kremi Hediyeli" asıl ürünüyle okunur. Hediye
# kısmı en yakın ayraçtan (virgül, "+", parantez, " - ") ya da miktardan ("400 ml") başlar.
# İngilizce "Gift Set" hediye değil, settir; o çoklu paket kuralına kalır.
HEDIYE = re.compile(r"\b[hH][eE][dD][iİ][yY][eE]([lL][iİıI]|[sS][iİıI])?\b")


def hediyesiz(ad):
    m = HEDIYE.search(ad)
    if not m:
        return ad
    once = ad[:m.start()]
    bas = max([once.rfind(c) for c in ",+("] + [once.rfind(" - ")])
    bas = bas + 1 if bas >= 0 else 0
    miktarlar = [x.end() for x in re.finditer(r"\d+\s*(ml|gr|g|lt|l)\b", once, re.I)]
    # hemen önündeki miktar hediyenin kendisidir ("+ 10 ml Hediye"); ayraç yoksa yalnız kelime atılır
    bitisik = bool(miktarlar) and not once[miktarlar[-1]:].strip()
    oncekiler = [q for q in miktarlar if once[q:].strip()]
    if oncekiler and max(oncekiler) > bas:
        bas = max(oncekiler)
    # önünde ayraç ya da miktar yoksa hediyenin sınırı bilinmez; yalnız kelime atılır
    # ("Maybelline Mat Ruj Ayna Hediyeli"), adın tamamı silinmez (Sema, #129)
    if bas == 0 and (bitisik or not oncekiler):
        bas = m.start()
    son = m.end()
    if not m.group(1):   # "Hediye Duş Jeli": hediye önde, sonraki ayraca kadar
        sonraki = re.search(r"[,()+]|\s-\s", ad[son:])
        # önünde ürün yoksa ("Sevgiliye Hediye Kadın Parfüm") "hediye" sıfattır, yalnız kelime atılır
        onde_urun = bool(miktarlar) or any(c in once for c in ",+(") or " - " in once
        son += sonraki.start() if sonraki else (len(ad) - son if onde_urun else 0)
    kalan = ad[son:]
    if "(" in ad[bas - 1:bas] and kalan.lstrip().startswith(")"):
        kalan = kalan.lstrip()[1:]
    return hediyesiz(re.sub(r"\s+", " ", ad[:bas] + " " + kalan).strip(" ,+(-"))


SPF = re.compile(r"\d+\s*\+?\s*spf|spf\s*\d+|güneş\s+koru(?:yucu|malı|ma)|uv\s+koruma", re.I)
CILT_BAKIM = {"Nemlendirici"}   # karar 10: SPF'li cilt bakım ürünü Güneş Kremi'nde de yer alır
# Ton eşitleyici krem (Hilal, 7 Aralık): Güneş Kremi'nde adı ton eşitleyici diyen ürün, adında
# güneş ürünü olduğunu söyleyen bir ifade (Güneş Kremi'nin dahil listesi) yoksa ton eşitleyici
# kremdir, güneş kremi değildir. Tuana'nın 30 Kasım ölçütü: kendini güneş koruyucu olarak
# tanıtan Doğru, ton eşitleyici krem olarak tanıtan Yanlış (docs/ajan1-eslesme-dogrulugu.md).
TON_ESITLEYICI = re.compile(r"ton(?:u)?\s+eşitleyici|tone[\s-]?up", re.I)


def eslestir(ad, tanim, site_kategorisi=None, sozluk=None, markalar=(), urun=None):
    """Döner: ('dahil', True|False|'cok_islevli') / ('haric', gerekçe) / ('kararsiz', None).

    Kelime listeleri ürünü bulur, baş isim kuralı doğrular (karar 11.7). sozluk verilmezse
    baş isim kuralı uygulanmaz (eski davranış, testler için).
    """
    ad = hediyesiz(ad)
    okumalar = _iki_kucuk(ad)
    # "lip balm" tireden sonraki açıklamada ürünü değil kullanımını anlatır ("Lipstick Balm 09 -
    # Moisturizing Lip Balm"); bu ifade yalnız asıl ada bakar. Diğer hariç ifadeleri tireden
    # sonrasına da bakar ("EDP 100 ml - Tester" elenir; Sema, #129).
    asil = {re.split(r"\s[-–]\s", o)[0] for o in okumalar}
    for h in tanim["haric"]:
        if _var(h, asil if h == "lip balm" else okumalar):
            return "haric", h
    dahil = any(_var(d, okumalar) for d in tanim["dahil"])
    if urun == "Güneş Kremi" and not dahil and any(TON_ESITLEYICI.search(o) for o in okumalar):
        return "haric", "ton eşitleyici krem"
    site_kat = tanim.get("site_kategori") or ((None, tanim["gratis_kategori"]) if tanim.get("gratis_kategori") else None)
    kategori = bool(site_kat and site_kategorisi == site_kat[1])
    if sozluk is not None and urun is not None:
        basl = bas_isimler(ad, sozluk, markalar)
        sahipler = {s for _, s in basl}
        # 11.7 istisnası: baş ismi cilt bakım ürünü olan SPF'li ürün Güneş Kremi'nde orta güvenle
        if urun == "Güneş Kremi" and SPF.search(_kucuk(ad)) and (
                sahipler & CILT_BAKIM or (not basl and any(_genel_mi(w) for w in _sadelestir(_kucuk(ad), markalar)))):
            return "dahil", "cok_islevli"
        if basl and urun not in sahipler:
            return "haric", f"baş isim: {basl[0][0]}"
    if dahil:
        return "dahil", True
    # Kategori kuralı (#122): sitenin kendi kategorisi (Gratis, D&R) dahil sayılır, ad tutmasa da.
    if kategori:
        return "dahil", False
    return "kararsiz", None


def guven(dahil_ifadesi, birim_ok, normal_fiyat, makul):
    """eslesme-tanimlari kural 4; çok işlevli ürün ikinci kategorisinde orta (karar 8)."""
    if not (makul[0] <= normal_fiyat <= makul[1]):
        return "dusuk"
    if dahil_ifadesi == "cok_islevli":
        return "orta"
    return "yuksek" if (dahil_ifadesi and birim_ok) else "orta"


# Çoklu paket: "3'lü", "3x", "2x400 ml", "400 ml x 2", "set", "kit", "paket".
# "x" ile sayı yan yana olması tek başına yetmez: "Lazer X3", "X5 Max" ürün adıdır;
# "60x20 cm" ölçüdür (28 Kasım, Nemlendirici'de tek krem yanlışlıkla eleniyordu).
# "+" ile birleşen, her biri kendi miktarını taşıyan iki ürün settir: "Parfüm 50 ml + Vücut
# Losyonu 100 ml". Miktarsız "+" bir niteliktir: "Kepek + Saç Dökülmesine Karşı Şampuan"
# (Sema'nın #126 onay notu).
# "6 Adet" çoklu pakettir, "1 Adet" tek üründür (Hilal, #129).
# Kitap: "5 Kitap Takım", "Kitap Takım" birden çok kitaptır; "1.Kitap" serinin bir cildidir (26 Aralık, D&R).
COKLU = re.compile(r"\b(\d+\s*'?\s*(li|lı|lu|lü)|\d+\s*x\s*\d+\s*(ml|gr|g|adet)|\d+\s*x\b"
                   r"|(ml|gr|g|adet)\s*x\s*\d+|([2-9]|[1-9]\d+)\s*(adet|kitap)|kitap\s+takım\w*|set(i|leri)?|kit(i|leri)?|paket|ikili|üçlü"
                   r"|\d+\s*(ml|gr|g)\b[^+]*\+[^+]*\d+\s*(ml|gr|g))\b")


def eleme_gerekcesi(urun, ad, normal_fiyat, liste, stok):
    """eslesme-tanimlari kural 2, 5, 6, 7; bant web fiyatlı listeye göre, katı.

    normal_fiyat: rakibin normal (liste) fiyatı. Kampanya fiyatı bantta kullanılmaz: geçici indirim
    ürünün türünü değiştirmez (Hilal, 12 Aralık; Ajan 2 ve Ajan 3 de aynı kuralla, #172)."""
    if not (0.3 * liste <= normal_fiyat <= 3 * liste):
        return "fiyat bandı dışı"
    if urun != "Saklama Kabı Seti" and COKLU.search(_kucuk(hediyesiz(ad))):
        return "çoklu paket"
    if stok == "yok":
        return "stok yok"
    return ""


# ---------------------------------------------------------------- rozetler
def rozet_sozlugu(yol=KOK / "data" / "ajan1-rozet-sozlugu.csv"):
    with open(yol, encoding="utf-8") as f:
        return {(r["site"], r["rozet_id"]): r for r in csv.DictReader(f)}


# ---------------------------------------------------------------- tablo
class TabloBozuk(Exception):
    """Yazılan tablo kendi kontrolünden geçmedi ya da yerine konamadı; eski tablo yerinde bırakıldı."""

    def __init__(self, mesaj, neden="kod_hatasi"):
        super().__init__(mesaj)
        self.neden = neden


def tablo_kontrol(yol, beklenen_satir=None):
    """Yazılmış tabloyu yeniden okur: başlık sözleşmedeki 19 sütun mu, her satır 19 sütun mu,
    satır sayısı yazılanla aynı mı? Sorun yoksa None, varsa ilk sorunun açıklaması."""
    with open(yol, encoding="utf-8", newline="") as f:
        okuyucu = csv.reader(f)
        baslik = next(okuyucu, None)
        if baslik != SUTUNLAR:
            return "başlık 19 sütunlu sözleşmeyle aynı değil"
        say = 0
        for no, satir in enumerate(okuyucu, 2):
            say += 1
            if len(satir) != len(SUTUNLAR):
                return f"satir[{no}] {len(satir)} sütun (beklenen {len(SUTUNLAR)})"
    if beklenen_satir is not None and say != beklenen_satir:
        return f"{say} satır okundu, {beklenen_satir} yazılmıştı"
    return None


def tablo_yaz(satirlar, yol):
    """Tabloyu önce yanındaki geçici dosyaya yazar, kontrol eder, sonra tek adımda yerine koyar.

    Yazma yarıda kalırsa (elektrik, disk, kapanan pencere) eski tablo bozulmaz; kontrolden
    geçmeyen tablo hiç yerine konmaz (TabloBozuk). Böylece Ajan 2'ye yarım ya da sütunları
    kaymış satır gitmez.
    """
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_name(yol.name + ".yaziliyor")
    with open(gecici, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=SUTUNLAR, lineterminator="\n")
        w.writeheader()
        for s in satirlar:
            w.writerow({k: s.get(k, "") for k in SUTUNLAR})
        f.flush()
        os.fsync(f.fileno())
    sorun = tablo_kontrol(gecici, len(satirlar))
    if sorun:
        gecici.unlink()
        raise TabloBozuk(sorun)
    try:
        os.replace(gecici, yol)
    except PermissionError:
        # Windows'ta tablo Excel gibi bir programda açıkken yerine konamaz (Ali, #154).
        gecici.unlink(missing_ok=True)
        raise TabloBozuk(f"{yol.name} başka bir programda açık olabilir", neden="dosya_acik")


def tablo_say(yol):
    """Tablodaki sağlam satırların ürünlerimize göre sayısı (önceki tabloyla karşılaştırma için)."""
    from collections import Counter
    try:
        with open(yol, encoding="utf-8", newline="") as f:
            return dict(Counter(r["bizim_urun"] for r in csv.DictReader(f)
                                if None not in r and None not in r.values()))
    except OSError:
        return {}


# ---------------------------------------------------------------- hata nedeni
# Hilal'in önerisi (6 Aralık): ajan bir sayfayı okuyamadığında "hata" deyip geçmesin; nedenini
# ve kullanıcının ne yapabileceğini söylesin. Bot doğrulaması yalnız tespit edilir, aşılmaz.
NEDENLER = {
    "robots_yasagi": ("robots.txt bu sayfayı yasaklıyor; sayfa açılmadı.",
                      "Bu adres kullanılamaz; izinli bir kategori adresi seç."),
    "bot_dogrulamasi": ("Site bot doğrulaması gösterdi (ör. 'robot değilim' ya da bekleme sayfası). "
                        "Ajan bu doğrulamayı aşmaz.",
                        "Sayfayı tarayıcıda elle açıp bak; bir süre bekleyip tekrar dene, sık çalıştırma."),
    "erisim_engeli": ("Site isteği reddetti (HTTP 403); otomatik erişimi engelliyor olabilir.",
                      "Bir süre bekleyip tekrar dene; sürerse sitenin erişim kurallarını kontrol et."),
    "hiz_siniri": ("Site çok sık istek yapıldığını söyledi (HTTP 429); ikinci kez gelince site bırakıldı.",
                   "En az birkaç dakika bekleyip tekrar dene."),
    "baglanti": ("Siteye bağlanılamadı (adres çözülemedi ya da bağlantı koptu).",
                 "İnternet bağlantını kontrol et, sonra tekrar dene."),
    "zaman_asimi": ("Sayfa süresinde yüklenmedi; site yavaş ya da yoğun.",
                    "Biraz sonra tekrar dene."),
    "site_hatasi": ("Site sunucu hatası verdi (HTTP 5xx); sorun sitede.",
                    "Biraz sonra tekrar dene."),
    "adres_degisti": ("Kategori sayfası bulunamadı (HTTP 404); site adresi değiştirmiş olabilir.",
                      "Kategoriyi sitede bulup adresi site parçasında güncelle (ajan1-kaynak-ekleme)."),
    "sonuc_yok": ("Sayfa açıldı ama site bu kategoride ürün olmadığını yazıyor.",
                  "Kategori adresinin doğru olduğunu tarayıcıda kontrol et."),
    "tasarim_degisti": ("Sayfa açıldı ve ürün bağlantıları var ama ürün kartları okunamadı; "
                        "site sayfa yapısını değiştirmiş olabilir.",
                        "Kart seçicisini site parçasında güncelle (2 Aralık'taki Gratis başlık değişikliği gibi)."),
    "dosya_acik": ("Tablo dosyası başka bir programda (ör. Excel) açık olduğu için yerine konamadı; "
                   "eski tablo olduğu gibi kaldı.",
                   "Dosyayı açan programı kapatıp tekrar çalıştır."),
    "kod_hatasi": ("Ajan 1 kodunda beklenmeyen bir hata oluştu.",
                   "Hata metnini toplama raporunda incele; gerekirse kodu düzelt."),
    "belirlenemedi": ("Sayfa açıldı ama ürün okunamadı ve neden belirlenemedi.",
                      "Sayfayı tarayıcıda açıp bak; toplama raporundaki iz kaydını incele."),
}

BOT = re.compile(r"just a moment|checking your browser|verify you are human|are you a robot|"
                 r"robot de[ğg]il|captcha|attention required|access denied|eri[şs]im engellendi|"
                 r"g[üu]venlik do[ğg]rulamas", re.I)
SONUC_YOK = re.compile(r"sonu[çc] bulunamad|[üu]r[üu]n bulunamad|no results|hi[çc] [üu]r[üu]n yok", re.I)
BAGLANTI = re.compile(r"net::ERR_(?:NAME_NOT_RESOLVED|INTERNET_DISCONNECTED|CONNECTION|NETWORK|ADDRESS|PROXY|TUNNEL)"
                      r"|bağlantı hatası|getaddrinfo|Name or service not known", re.I)
ZAMAN_ASIMI = re.compile(r"timeout|timed out|zaman aşımı|ERR_TIMED_OUT", re.I)

TESHIS_JS = """
() => ({
  baslik: document.title || '',
  metin: (document.body ? document.body.innerText : '').slice(0, 4000),
  iframe: [...document.querySelectorAll('iframe')].map(f => f.src).join(' '),
  urun_baglantisi: document.querySelectorAll('a[href*="-p-"], a[href*="/urun/"]').length,
})
"""


def sayfa_teshisi(sayfa):
    """Ürün okunamayan sayfaya bakar; sayfa metni rapora yazılmaz, yalnız işaretler."""
    try:
        v = sayfa.evaluate(TESHIS_JS)
    except Exception as e:
        return {"okunamadi": str(e).splitlines()[0][:120]}
    tum = f"{v['baslik']} {v['metin']} {v['iframe']}"
    return {"baslik": v["baslik"][:120], "urun_baglantisi": v["urun_baglantisi"],
            "bot_isareti": bool(BOT.search(tum)), "sonuc_yok_yazisi": bool(SONUC_YOK.search(v["metin"]))}


def hata_nedeni(gerekce, iz=()):
    """Başarısız bir kategorinin nedeni: {"neden", "aciklama", "oneri"}.

    gerekce: rapordaki kısa metin; iz: o kategorinin sayfa kayıtları (HTTP durumu, zaman aşımı
    metinleri, sayfa teşhisi). Sıra önemlidir: önce sitenin açıkça söylediği (doğrulama sayfası,
    403, 429), sonra ağ, sonra sayfanın içeriği.

    Zaman aşımı yalnız başarısızlığın kendisi zaman aşımıysa (gerekçede yazıyorsa) neden sayılır;
    ilk denemede atlatılmış bir zaman aşımı sonraki gerçek hatayı (404, tasarım değişikliği)
    örtmez (Ali, #154).
    """
    gerekce = gerekce or ""
    durumlar = [k.get("durum") for k in iz if isinstance(k.get("durum"), int)]
    asimlar = " ".join(m for k in iz for m in k.get("zaman_asimi", []))
    teshis = next((k["sayfa_teshisi"] for k in reversed(list(iz)) if k.get("sayfa_teshisi")), {})
    robots = re.search(r"robots\.txt okunamadı \((\d{3})\)", gerekce)
    durum = durumlar[-1] if durumlar else (int(robots.group(1)) if robots else None)
    urunsuz = not teshis.get("urun_baglantisi")
    zaman_asimiyla = bool(ZAMAN_ASIMI.search(gerekce))

    if "yasaklıyor" in gerekce or any("yasaklıyor" in str(k.get("sonuc", "")) for k in iz):
        kod = "robots_yasagi"
    elif teshis.get("bot_isareti") and urunsuz:
        kod = "bot_dogrulamasi"
    elif durum == 403:
        kod = "erisim_engeli"
    elif durum == 429 or "ikinci 429" in gerekce:
        kod = "hiz_siniri"
    elif BAGLANTI.search(gerekce) or (zaman_asimiyla and BAGLANTI.search(asimlar)):
        kod = "baglanti"
    elif zaman_asimiyla:
        kod = "zaman_asimi"
    elif durum and durum >= 500:
        kod = "site_hatasi"
    elif durum == 404:
        kod = "adres_degisti"
    elif teshis.get("sonuc_yok_yazisi"):
        kod = "sonuc_yok"
    elif teshis and not urunsuz:
        kod = "tasarim_degisti"
    elif gerekce.startswith("beklenmeyen hata"):
        kod = "kod_hatasi"
    else:
        kod = "belirlenemedi"
    aciklama, oneri = NEDENLER[kod]
    return {"neden": kod, "aciklama": aciklama, "oneri": oneri}
