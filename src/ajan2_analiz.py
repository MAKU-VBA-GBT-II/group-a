#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Sepetix Analitik (Grup A) — Ajan 2 (analiz): rakip fiyatı × sentetik sipariş analizi

Ajan 1'in 19 sütunlu rakip fiyat CSV'sini alır, `docs/mesaj-bicimi.md` sözleşmesine
göre kontrol eder, web fiyatlı sentetik siparişlerle birleştirir, ürün başına rakip
medyanı, fiyat farkı, satış adedi ve ciroyu, ürünler arası Pearson ilişkisini
hesaplar, kampanya önerisi ve önerilen fiyat üretir, Ajan 3'e JSON + önerilen fiyat
CSV'si + onay zarfı olarak teslim eder.

Üç aşama, üç skill:
    alma    → skills/ajan2-alma/SKILL.md     (kontrol, 72 saat, gerekçeli red)
    isleme  → skills/ajan2-isleme/SKILL.md   (birleştirme, hesap, öneri)
    teslim  → skills/ajan2-teslim/SKILL.md   (JSON, zarf, çalışma izi)

Kullanım (depo kökünde):
    python src/ajan2_analiz.py --girdi data/ornek-ajan1.csv \
        --referans 2026-11-29T18:00:00+03:00 \
        --cikti data/ajan2-cikti-ornek.json --zarf data/ajan2-zarf-ornek.json \
        --fiyat data/ajan2-onerilen-fiyat-ornek.csv
    python src/ajan2_analiz.py --help

`--referans` verilmezse alma anı (şimdiki Türkiye saati) kullanılır.
Ajan 3 `hedef_ajan: ajan2` ile red verirse Çekirdek'in arşivlediği zarf `--red_zarfi`
ile verilir; analiz yeniden yapılır ve kâr denetiminden geçmeyen fiyat önerileri
düzeltilir (skills/ajan2-teslim/SKILL.md, "Ajan 3'ten red").
Çıkış kodları: 0 onay, 2 red (Ajan 1'e geri gönderildi), 1 beklenmeyen hata.
Yalnız Python standart kütüphanesi kullanılır. Issue: #115, #143.
"""

import argparse
import csv
import hashlib
import json
import re
import statistics
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import parse_qs, urlparse

KOK = Path(__file__).resolve().parents[1]
TR = timezone(timedelta(hours=3))

ALANLAR = (
    "bizim_urun kategori rakip_urun_adi eslesme_yontemi eslesme_guveni "
    "birim_miktar ham_fiyat_metni liste_fiyati indirimli_fiyat fiyat_turu "
    "kdv_dahil para_birimi stok_durumu rakip_site urun_url bulma_yolu "
    "cekilme_zamani arac elendi"
).split()
ISTEGE_BAGLI = {"birim_miktar", "indirimli_fiyat", "elendi"}
DEGER_KUMELERI = {
    "eslesme_yontemi": {"benzer"},
    "eslesme_guveni": {"yuksek", "orta", "dusuk"},
    "fiyat_turu": {"liste", "indirimli", "kampanya"},
    "kdv_dahil": {"evet", "hayir"},
    "para_birimi": {"TRY"},
    "stok_durumu": {"var", "yok", "bilinmiyor"},
    "rakip_site": {"MediaMarkt", "Gratis", "D&R", "Koçtaş", "IKEA", "Koton", "Bauhaus"},
}
BAYATLIK = timedelta(hours=72)
# rakip_site → izinli alan adı (sonek eşleşmesi). `.example` yalnız sentetik test adresidir.
SITE_ALAN_ADI = {"MediaMarkt": "mediamarkt.com.tr", "Gratis": "gratis.com", "D&R": "dr.com.tr",
                 "Koçtaş": "koctas.com.tr", "IKEA": "ikea.com.tr", "Koton": "koton.com",
                 "Bauhaus": "bauhaus.com.tr"}
ELENDI_GEREKCELERI = {"fiyat bandı dışı", "çoklu paket", "ikinci el", "stok yok", "TL dışı"}
BULMA_YOLU = re.compile(r"^https://\S+ s\.[1-9]\d*$")
SENTETIK_ARAC = "sentetik-fixture"

# Bilinen sınırlamalar ve istisnalar (docs/eslesme-tanimlari.md, karar 5 ve kural 5)
SINIRLI_URUNLER = {
    "Masa Lambası": "Liste fiyatı 399 TL'de bırakıldı (karar 5); 1.197 TL üst bandı "
                    "pahalı rakipleri eler, örneklem yanlıdır.",
}
SET_ISTISNASI = {"Saklama Kabı Seti"}  # set olması elenme gerekçesi değildir

# Elendi alanı boş olsa da medyana katılmayan satırlar (docs/mesaj-bicimi.md).
# Hangi sayaca yazılacağı PR #117 incelemesinde soruldu; cevap gelene kadar
# "elenen" tarafında sayılır. Cevaba göre yalnız bu sabit değişir.
SAYILMAYAN_SAYAC = "elenen"

KAMPANYA_ESIGI = Decimal("10")  # bizim fiyat rakip medyanından %10'dan fazla yüksekse → düşür (kampanya_test_et)
# #183: ürün listesinde boyu (birim_miktar) yazan ürün yalnız aynı boydaki rakiplerle karşılaştırılır.
# Aynı boyda bundan az geçerli rakip varsa karar "veri yetersiz" (veri_topla) olur. 3: tek ya da iki
# sitenin fiyatı medyan değil o sitenin fiyatıdır; üçte ortadaki değer en az iki gözlemle sınırlanır
# (Ajan 3'ün canlı kontrolündeki CANLI_ASGARI ile aynı). --asgari_rakip ile değişir.
ASGARI_AYNI_BOY_RAKIP = 3
BOY = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*(ml|l|lt|gr|g|kg)\s*$", re.IGNORECASE)
BOY_CARPANI = {"ml": ("ml", 1), "l": ("ml", 1000), "lt": ("ml", 1000),
               "gr": ("gr", 1), "g": ("gr", 1), "kg": ("gr", 1000)}
ARTIRMA_ESIGI = Decimal("10")  # %10'dan fazla düşükse → fiyati_artir (#185); tam %10 iki yönde de koru


class Red(Exception):
    """Girdi sözleşmeye uymuyor: Ajan 1'e gerekçeli red."""

    def __init__(self, gerekce, alanlar):
        super().__init__(gerekce)
        self.gerekce = gerekce
        self.alanlar = alanlar


def yuvarla(deger, basamak):
    """Eşit yarıda en yakın çifte yuvarlar, JSON için float döner."""
    return float(Decimal(str(deger)).quantize(Decimal(1).scaleb(-basamak), ROUND_HALF_EVEN))


def goreli(yol):
    yol = Path(yol).resolve()
    try:
        return yol.relative_to(KOK).as_posix()
    except ValueError:
        return yol.as_posix()


def dosya_zamani(yol):
    """Sürümlenmiş ve değişmemiş dosyada son commit zamanı, yoksa dosya zamanı."""
    yol = Path(yol).resolve()
    try:
        # macOS NFD klasör adlarında mutlak yol git pathspec ile çakışabildiği için göreli yol kullan.
        git_yol = yol.relative_to(KOK).as_posix()
        degisik = subprocess.run(["git", "status", "--porcelain", "--", git_yol], cwd=KOK,
                                 capture_output=True, text=True, check=True).stdout.strip()
        zaman = subprocess.run(["git", "log", "-1", "--format=%cI", "--", git_yol], cwd=KOK,
                               capture_output=True, text=True, check=True).stdout.strip()
        if zaman and not degisik:
            # Git 2.45+ UTC'yi "Z" ile yazar; sözleşmedeki biçim "+00:00".
            return datetime.fromisoformat(zaman.replace("Z", "+00:00")).isoformat()
    except (ValueError, OSError, subprocess.CalledProcessError):
        pass
    return datetime.fromtimestamp(yol.stat().st_mtime, TR).isoformat(timespec="seconds")


def md5(yol):
    return hashlib.md5(Path(yol).read_bytes()).hexdigest()


def csv_oku(yol):
    with Path(yol).open(encoding="utf-8", newline="") as dosya:
        okuyucu = csv.DictReader(dosya)
        return okuyucu.fieldnames, list(okuyucu)


# ---------------------------------------------------------------- 1. alma

def alma(girdi, katalog_yolu, referans):
    """Ajan 1 CSV'sini kontrol eder. Uymazsa Red, uyarsa satırları döner."""
    satirlar = _girdi_oku(girdi)
    katalog = {s["urun"]: s for s in csv_oku(katalog_yolu)[1]}
    sorunlar = []
    gorulen = {}  # (bizim_urun, urun_url) → ilk satır; eşleşme tanımları karar 9
    for no, satir in enumerate(satirlar, 2):
        sorunlar += _satir_sorunlari(satir, f"satir[{no}]", no, katalog, gorulen, referans)
    if sorunlar:
        raise Red(_red_gerekcesi(sorunlar, referans), sorunlar)
    return satirlar, katalog


def _girdi_oku(girdi):
    """Dosya okunur, başlık 19 sütunlu sözleşmeyle aynı ve en az bir satır olmalı."""
    try:
        baslik, satirlar = csv_oku(girdi)
    except (OSError, UnicodeDecodeError, csv.Error) as hata:
        raise Red(f"Girdi okunamadı: {hata}", ["girdi"]) from hata
    if baslik != ALANLAR:
        raise Red("Başlık 19 sütunlu sözleşme sırasıyla eşleşmiyor.", ["girdi"])
    if not satirlar:
        raise Red("Girdide hiç rakip satırı yok.", ["girdi"])
    return satirlar


def _satir_sorunlari(satir, yol, no, katalog, gorulen, referans):
    """Bir satırın sorunlu alanları, sözleşmedeki kontrol sırasıyla."""
    if None in satir or any(v is None for v in satir.values()):
        return [yol]  # sütun sayısı tutmuyor; alan alan bakılamaz
    sorunlar = _alan_sorunlari(satir, yol, katalog)
    sorunlar += _fiyat_sorunlari(satir, yol)
    if satir["elendi"].strip() and satir["elendi"].strip() not in ELENDI_GEREKCELERI:
        sorunlar.append(f"{yol}.elendi")
    sorunlar += _adres_sorunlari(satir, yol, no, gorulen)
    if satir["bulma_yolu"] and not BULMA_YOLU.match(satir["bulma_yolu"]):
        sorunlar.append(f"{yol}.bulma_yolu")
    if not _ham_fiyat_tutarli(satir):
        sorunlar.append(f"{yol}.ham_fiyat_metni")
    if satir["cekilme_zamani"] and not _zaman_gecerli(satir["cekilme_zamani"], referans):
        sorunlar.append(f"{yol}.cekilme_zamani")
    return sorunlar


def _alan_sorunlari(satir, yol, katalog):
    """Zorunlu alanlar dolu, değerler izinli kümede, ürün katalogda ve kategorisi aynı."""
    sorunlar = [f"{yol}.{alan}" for alan in ALANLAR
                if alan not in ISTEGE_BAGLI and not satir[alan].strip()]
    sorunlar += [f"{yol}.{alan}" for alan, izinli in DEGER_KUMELERI.items()
                 if satir[alan] and satir[alan] not in izinli]
    urun = katalog.get(satir["bizim_urun"])
    if satir["bizim_urun"] and (urun is None or urun["kategori"] != satir["kategori"]):
        sorunlar.append(f"{yol}.bizim_urun")
    return sorunlar


def _fiyat_sorunlari(satir, yol):
    """Liste fiyatı sayı; indirimli fiyat sayı, listeden düşük ve fiyat türü liste değil."""
    sorunlar = []
    liste = _fiyat(satir["liste_fiyati"])
    if satir["liste_fiyati"] and liste is None:
        sorunlar.append(f"{yol}.liste_fiyati")
    if satir["indirimli_fiyat"]:
        indirim = _fiyat(satir["indirimli_fiyat"])
        if indirim is None or (liste is not None and indirim >= liste) or satir["fiyat_turu"] == "liste":
            sorunlar.append(f"{yol}.indirimli_fiyat")
    return sorunlar


def _adres_sorunlari(satir, yol, no, gorulen):
    """Adres doğrudan ürün sayfası ve rakip siteye ait; aynı ürünümüzle tekrar etmiyor."""
    adres = satir["urun_url"]
    if not adres:
        return []
    gecersiz = not _urun_sayfasi(adres) or not _site_uyumlu(adres, satir["rakip_site"],
                                                           satir["arac"] == SENTETIK_ARAC)
    # Aynı adres farklı ürünümüzle geçebilir (çok işlevli); aynı ürünümüzle tekrarı
    # medyana iki kez girer, hatadır.
    anahtar = (satir["bizim_urun"], adres.strip())
    tekrar = anahtar in gorulen
    gorulen.setdefault(anahtar, no)
    return [f"{yol}.urun_url"] if gecersiz or tekrar else []


def _ham_fiyat_tutarli(satir):
    """Ham fiyat metni, karşılaştırma fiyatıyla (indirimli varsa o, yoksa liste) aynı mı?"""
    if satir["indirimli_fiyat"]:
        karsilastirma = _fiyat(satir["indirimli_fiyat"])
    else:
        karsilastirma = _fiyat(satir["liste_fiyati"])
    if not satir["ham_fiyat_metni"] or karsilastirma is None:
        return True
    return _ham_fiyat(satir["ham_fiyat_metni"]) == karsilastirma


def _zaman_gecerli(metin, referans):
    """Çekilme zamanı +03:00 ile yazılmış, gelecekte değil ve 72 saatten eski değil."""
    try:
        zaman = datetime.fromisoformat(metin)
        if zaman.utcoffset() != timedelta(hours=3):
            return False
        return timedelta() <= referans - zaman <= BAYATLIK
    except (TypeError, ValueError):
        return False


def _red_gerekcesi(sorunlar, referans):
    """Tüm sorunlar çekilme zamanıysa bayatlık gerekçesi, değilse genel sözleşme gerekçesi."""
    bayat = [a for a in sorunlar if a.endswith(".cekilme_zamani")]
    if bayat and len(bayat) == len(sorunlar):
        return (f"{len(bayat)} satırda çekilme zamanı geçersiz, gelecekte ya da "
                f"referans zamanından ({referans.isoformat()}) 72 saatten eski.")
    return f"{len(sorunlar)} alan sözleşmeye uymuyor (eksik, bozuk ya da izinli değer dışı)."


def _urun_sayfasi(adres):
    """Doğrudan ürün sayfası mı? Arama sayfası (/search, q=, query=) kabul edilmez."""
    parca = urlparse(adres)
    sorgu = parse_qs(parca.query)
    return (parca.scheme == "https" and bool(parca.hostname) and "/search" not in parca.path.lower()
            and "q" not in sorgu and "query" not in sorgu)


def _site_uyumlu(adres, site, sentetik=False):
    """Ürün adresinin alan adı rakip_site'nin alan adı mı (ya da alt alanı mı)?

    Ör. IKEA → ikea.com.tr veya www.ikea.com.tr. Sentetik satırda <ad>.example de kabul edilir.
    """
    alan = SITE_ALAN_ADI.get(site)
    host = (urlparse(adres).hostname or "").lower()
    if alan is None:
        return True  # bilinmeyen site değer kümesi kontrolünde yakalanır
    izinli = [alan] + ([alan.split(".")[0] + ".example"] if sentetik else [])
    return any(host == a or host.endswith("." + a) for a in izinli)


def _ham_fiyat(metin):
    """'₺1.299,90' → Decimal('1299.90'). Ayrıştırılamazsa None."""
    sayi = re.sub(r"[^\d.,]", "", metin).replace(".", "").replace(",", ".")
    try:
        deger = Decimal(sayi)
    except InvalidOperation:
        return None
    return deger if deger.is_finite() else None


def _fiyat(metin):
    try:
        deger = Decimal(metin)
    except (InvalidOperation, TypeError):
        return None
    if not deger.is_finite() or deger <= 0 or deger.as_tuple().exponent != -2:
        return None
    return deger


# ---------------------------------------------------------------- 2. işleme

def boy_ayristir(metin):
    """'300 ml' → (Decimal('300'), 'ml'); litre/kg ml/gr'a çevrilir. Boş ya da tanınmayan → None.

    ml ile gr hiç eşit sayılmaz (#183: hacim ve ağırlık karıştırılmaz).
    """
    m = BOY.match(str(metin or ""))
    if not m:
        return None
    birim, carpan = BOY_CARPANI[m.group(2).lower()]
    return (Decimal(m.group(1).replace(",", ".")) * carpan).normalize(), birim


def boy_metni(boy):
    return f"{boy[0]:f} {boy[1]}"


def eleme_gerekcesi(satir, bizim_fiyat, bizim_boy=None):
    """Satır medyana girmiyorsa gerekçesini, giriyorsa None döner."""
    gerekce = satir["elendi"].strip()
    if gerekce == "çoklu paket" and satir["bizim_urun"] in SET_ISTISNASI:
        gerekce = ""  # Saklama Kabı Seti istisnası: set elenmez
    if gerekce:
        return gerekce
    if bizim_boy is not None:  # #183: yalnız aynı boy
        rakip_boy = boy_ayristir(satir["birim_miktar"])
        if rakip_boy is None:
            return f"boy bilinmiyor (bizim boy {boy_metni(bizim_boy)})"
        if rakip_boy != bizim_boy:
            return f"farklı boy ({boy_metni(rakip_boy)}, bizim boy {boy_metni(bizim_boy)})"
    fiyat = Decimal(satir["liste_fiyati"])  # normal fiyat normal fiyatla (12 Ara kararı, #169)
    if fiyat < bizim_fiyat * Decimal("0.3") or fiyat > bizim_fiyat * 3:
        return "fiyat bandı dışı"
    if satir["stok_durumu"] == "yok":
        return "stok yok"
    if satir["kdv_dahil"] != "evet":
        return "KDV temeli karşılaştırılamaz"
    return None


def sayilmayan(gerekce, satir):
    """Ajan 1'in işaretlemediği, Ajan 2'nin medyandan çıkardığı stok/KDV satırı mı?"""
    return not satir["elendi"].strip() and gerekce in {"stok yok", "KDV temeli karşılaştırılamaz"}


def isleme(satirlar, katalog, siparis_yolu, girdi_yolu, katalog_yolu, uretim_zamani, donem=None,
           asgari_rakip=ASGARI_AYNI_BOY_RAKIP, maliyetli=frozenset()):
    _, siparisler = csv_oku(siparis_yolu)
    tarihler = [date.fromisoformat(s["siparis_tarihi"]) for s in siparisler]
    baslangic, bitis = donem or (min(tarihler), max(tarihler))
    girdi_adi, katalog_adi, siparis_adi = goreli(girdi_yolu), goreli(katalog_yolu), goreli(siparis_yolu)
    katalog_zamani, siparis_zamani = dosya_zamani(katalog_yolu), dosya_zamani(siparis_yolu)

    urunler, farklar, adetler, cirolar = [], [], [], []
    for ad in dict.fromkeys(s["bizim_urun"] for s in satirlar):
        bizim = Decimal(katalog[ad]["liste_fiyati"])
        bizim_boy = boy_ayristir(katalog[ad].get("birim_miktar"))
        farkli_boy = 0
        gecerli, kampanyali, elenen, ek_kullanilan, kaynaklar = [], [], 0, 0, [
            {"alanlar": ["bizim_liste_fiyati", "fiyat_farki_yuzde"], "kaynak": katalog_adi,
             "secim": f"urun={ad}; liste_fiyati" + (f"; birim_miktar={boy_metni(bizim_boy)}" if bizim_boy else ""),
             "uretim_zamani": katalog_zamani},
            {"alanlar": ["satis_adedi", "ciro"], "kaynak": siparis_adi,
             "secim": f"urun={ad}; durum=Teslim Edildi; siparis_donemi dâhil",
             "uretim_zamani": siparis_zamani},
        ]
        for no, satir in enumerate(satirlar, 2):
            if satir["bizim_urun"] != ad:
                continue
            gerekce = eleme_gerekcesi(satir, bizim, bizim_boy)
            if gerekce and (gerekce.startswith("farklı boy") or gerekce.startswith("boy bilinmiyor")):
                farkli_boy += 1
            sayaclar = ["kullanilan_rakip_sayisi", "elenen_rakip_sayisi"]
            if gerekce is None:
                gecerli.append(Decimal(satir["liste_fiyati"]))
                secim, alanlar = f"{girdi_adi} satır {no}; liste_fiyati", \
                    ["rakip_medyan_fiyati", "fiyat_farki_yuzde"] + sayaclar
                if satir["indirimli_fiyat"]:
                    kampanyali.append((Decimal(satir["liste_fiyati"]), Decimal(satir["indirimli_fiyat"])))
                    secim += "; indirimli_fiyat"
                    alanlar += KAMPANYA_ALANLARI
            else:
                if sayilmayan(gerekce, satir) and SAYILMAYAN_SAYAC == "kullanilan":
                    ek_kullanilan += 1
                else:
                    elenen += 1
                secim, alanlar = f"{girdi_adi} satır {no}; elendi: {gerekce}", list(sayaclar)
            kaynaklar.append({"alanlar": alanlar, "kaynak": satir["urun_url"], "secim": secim,
                              "uretim_zamani": satir["cekilme_zamani"]})

        medyan = statistics.median(gecerli) if gecerli else None
        fark = 100 * (bizim - medyan) / medyan if medyan else None
        satis = [s for s in siparisler if s["urun"] == ad and s["durum"] == "Teslim Edildi"
                 and baslangic <= date.fromisoformat(s["siparis_tarihi"]) <= bitis]
        adet = sum(int(s["adet"]) for s in satis)
        ciro = sum((Decimal(s["toplam_tutar"]) for s in satis), Decimal(0))
        kullanilan = len(gecerli) + ek_kullanilan
        if not gecerli:
            # medyan null: nedeni elenen satırlardır, kapsamı onların kaynak kaydı taşır
            for kayit in kaynaklar[2:]:
                kayit["alanlar"] = ["rakip_medyan_fiyati", "fiyat_farki_yuzde"] + kayit["alanlar"]

        notu = kampanya_notu(kampanyali, len(gecerli))
        urunler.append({
            "urun": ad,
            "kategori": katalog[ad]["kategori"],
            "bizim_liste_fiyati": yuvarla(bizim, 2),
            "rakip_medyan_fiyati": yuvarla(medyan, 2) if medyan is not None else None,
            "fiyat_farki_yuzde": yuvarla(fark, 2) if fark is not None else None,
            "kullanilan_rakip_sayisi": kullanilan,
            "elenen_rakip_sayisi": elenen,
            "satis_adedi": adet,
            "ciro": yuvarla(ciro, 2),
            "oneri": oneri(ad, fark, kullanilan, elenen, notu,
                           boy={"boy": boy_metni(bizim_boy), "ayni": len(gecerli), "farkli": farkli_boy,
                                "asgari": asgari_rakip} if bizim_boy else None,
                           maliyetli=ad in maliyetli),
            "kampanya_notu": notu,
            "kaynaklar": kaynaklar,
        })
        if fark is not None:
            farklar.append(float(fark))
            adetler.append(adet)
            cirolar.append(float(ciro))

    iliskiler = {
        "urun_sayisi": len(farklar),
        "pearson_fark_adet": _pearson(farklar, adetler),
        "pearson_fark_ciro": _pearson(farklar, cirolar),
        "kaynaklar": [{
            "alanlar": ["urun_sayisi", "pearson_fark_adet", "pearson_fark_ciro"],
            "kaynak": "$.urunler",
            "secim": "Fiyat farkı tanımlı ürünler; yuvarlama öncesi değerler ve ürünlerin kaynak kayıtları",
            "uretim_zamani": uretim_zamani,
        }],
    }
    return urunler, iliskiler, (baslangic, bitis)


KAMPANYA_ALANLARI = ["kampanya_notu.indirimli_rakip_sayisi", "kampanya_notu.indirimli_pay_yuzde",
                     "kampanya_notu.ortalama_indirim_yuzde", "kampanya_notu.indirimli_medyan_fiyati"]


def kampanya_notu(kampanyali, gecerli_sayisi):
    """Rakip indirimleri ayrı hat: karşılaştırmaya girmez, bilgi olarak raporlanır.

    kampanyali: medyana giren (liste fiyatıyla bant içi) satırlardan indirimli fiyatı olanların
    (liste, indirimli) çiftleri. Oranlar liste fiyatı üzerinden; enflasyon gerekmez.
    """
    if not kampanyali:
        return {"indirimli_rakip_sayisi": 0, "indirimli_pay_yuzde": yuvarla(Decimal(0), 2) if gecerli_sayisi else None,
                "ortalama_indirim_yuzde": None, "indirimli_medyan_fiyati": None}
    indirimler = [100 * (liste - indirimli) / liste for liste, indirimli in kampanyali]
    return {
        "indirimli_rakip_sayisi": len(kampanyali),
        "indirimli_pay_yuzde": yuvarla(Decimal(100) * len(kampanyali) / gecerli_sayisi, 2),
        "ortalama_indirim_yuzde": yuvarla(sum(indirimler, Decimal(0)) / len(indirimler), 2),
        "indirimli_medyan_fiyati": yuvarla(statistics.median(i for _, i in kampanyali), 2),
    }


def _pearson(x, y):
    if len(x) < 2:
        return None
    try:
        return yuvarla(statistics.correlation(x, y), 6)
    except statistics.StatisticsError:  # sıfır varyans
        return None


MALIYET_YOK = ("Maliyet girilmedi: kârlılık denetlenmez, öneri yalnız rakip fiyatlarına dayanır; "
               "kâr iddiası yapılmaz.")
MALIYET_VAR = "Maliyet girildi: önerilen fiyatın kârlılığını Ajan 3 denetler; zararına fiyat reddedilir."


def oneri(ad, fark, kullanilan, elenen, notu=None, boy=None, maliyetli=False):
    """Kural tabanlı üç yönlü öneri (#185). Ajan 2 kâr hesaplamaz; maliyet girildiyse (#184)
    kar_durumu denetim_bekliyor olur ve kâr kararını Ajan 3 verir, girilmediyse maliyet_eksik.

    fark > +%10 → kampanya_test_et (düşür, rakip medyanı); fark < −%10 → fiyati_artir (artır, rakip
    medyanına kadar); arada (sınırlar dâhil) → fiyati_koru. Karşılaştırma rakibin normal (liste)
    fiyatıyladır; rakip indirimleri gerekçeye not olarak eklenir. `boy` verilirse (#183) karşılaştırma
    yalnız o boydaki rakiplerledir; aynı boyda `asgari`den az rakip varsa karar veri_topla olur.
    """
    if boy and boy["ayni"] < boy["asgari"]:
        eylem = "veri_topla"
        gerekce = (f"Veri yetersiz: {boy['boy']} boyunda {boy['ayni']} geçerli rakip var, en az {boy['asgari']} "
                   f"gerekir ({boy['farkli']} farklı ya da bilinmeyen boy elendi). Fiyat kararı için aynı boyda "
                   "veri gerekir.")
        return {"eylem": eylem, "gerekce": gerekce, "kar_durumu": "maliyet_eksik"}
    if fark is None:
        eylem = "veri_topla"
        gerekce = f"Karşılaştırılabilir rakip fiyatı yok ({elenen} satır elendi). Fiyat kararı için veri gerekir."
    elif ad in SINIRLI_URUNLER:
        eylem = "veri_topla"
        gerekce = (f"{SINIRLI_URUNLER[ad]} {kullanilan} rakip kullanıldı, {elenen} elendi; "
                   f"fark %{yuvarla(fark, 2)} ihtiyatla okunmalı.")
    elif fark > KAMPANYA_ESIGI:
        eylem = "kampanya_test_et"
        gerekce = (f"Liste fiyatımız rakip medyanından %{yuvarla(fark, 2)} yüksek ({kullanilan} rakibe bakıldı). "
                   "Fiyatı düşürme önerisi: rakip medyanına inen kontrollü bir kampanya testi.")
    elif fark < -ARTIRMA_ESIGI:
        eylem = "fiyati_artir"
        gerekce = (f"Liste fiyatımız rakip medyanından %{yuvarla(-fark, 2)} düşük ({kullanilan} rakibe bakıldı). "
                   "Fiyatı artırma önerisi: yeni fiyat rakip medyanını geçmez.")
    else:
        eylem = "fiyati_koru"
        gerekce = (f"Liste fiyatımız rakip medyanına göre %{yuvarla(fark, 2)} ({kullanilan} rakibe bakıldı); "
                   "±%10 eşiğinin içinde; fiyat korunur.")
    if boy:
        gerekce = (f"{boy['boy']} boyunda {boy['ayni']} rakiple karşılaştırıldı ({boy['farkli']} farklı ya da "
                   f"bilinmeyen boy elendi). " + gerekce)
    if notu and notu["indirimli_rakip_sayisi"]:
        gerekce += (f" Not: karşılaştırılan rakiplerin %{notu['indirimli_pay_yuzde']} kadarı indirimde "
                    f"({notu['indirimli_rakip_sayisi']} rakip, ortalama indirim %{notu['ortalama_indirim_yuzde']}, "
                    f"indirimli medyan {notu['indirimli_medyan_fiyati']} TL); geçici indirim karşılaştırmaya alınmadı.")
    if eylem != "veri_topla":
        gerekce += " " + (MALIYET_VAR if maliyetli else MALIYET_YOK)
    return {"eylem": eylem, "gerekce": gerekce,
            "kar_durumu": "denetim_bekliyor" if maliyetli and eylem != "veri_topla" else "maliyet_eksik"}


FIYAT_ALANLARI = ["urun", "onerilen_fiyat_tl", "kaynak", "uretim_zamani"]
FIYAT_EYLEMLERI = ("kampanya_test_et", "fiyati_artir")  # fiyatı liste fiyatından farklı olan kararlar
ARTIR_ISARETI = "fiyati_artir"  # fiyat CSV kaynağında artırma önerisi işareti


def onerilen_fiyatlar(urunler, cikti_adi, katalog_adi, uretim_zamani, haric=frozenset(), ara=None):
    """Ajan 3'ün kâr denetimi için önerilen fiyat satırları (#120 kararı, 28 Kasım).

    fiyati_koru → web liste fiyatı; kampanya_test_et → rakip medyanı (fark %10'dan
    büyük olduğu için her zaman liste fiyatının altındadır); fiyati_artir → rakip medyanı
    (her zaman liste fiyatının üstünde, medyanı geçmez; #185); veri_topla → satır yok.
    Ajan 3 reddinden sonra `ara` (ürün → (ara fiyat, reddedilen fiyatlar)) verilen kampanya
    ürününde fiyat ara fiyattır; kaynak reddedilen fiyatları sırayla taşır (#186).
    İndirim yüzdesi türetilmez: fiyat, kaynağı izlenen bir sayıdır.
    """
    ara = ara or {}
    satirlar = []
    for u in urunler:
        eylem = u["oneri"]["eylem"]
        if u["urun"] in haric:
            continue
        if eylem == "fiyati_koru":
            fiyat, kaynak = u["bizim_liste_fiyati"], f"{katalog_adi}: urun={u['urun']}; liste_fiyati"
        elif eylem in FIYAT_EYLEMLERI and u["urun"] in ara:
            fiyat, reddedilen = ara[u["urun"]]
            kaynak = f"{cikti_adi}: urun={u['urun']}; {ARA_FIYAT}; reddedilen={'|'.join(map(tl, reddedilen))}"
        elif eylem == "kampanya_test_et":
            fiyat, kaynak = u["rakip_medyan_fiyati"], f"{cikti_adi}: urun={u['urun']}; rakip_medyan_fiyati"
        elif eylem == "fiyati_artir":
            fiyat = u["rakip_medyan_fiyati"]
            kaynak = f"{cikti_adi}: urun={u['urun']}; rakip_medyan_fiyati; {ARTIR_ISARETI}"
        else:
            continue
        satirlar.append({"urun": u["urun"], "onerilen_fiyat_tl": f"{Decimal(str(fiyat)):.2f}",
                         "kaynak": kaynak, "uretim_zamani": uretim_zamani})
    return satirlar


# ---------------------------------------------------------------- Ajan 3'ten red (#143)

RED_ISARETI = "[Ajan 3 reddi]"  # düzeltilen önerinin gerekçesi bununla başlar; sonraki tur bunu okur
FIYAT_ALANI = re.compile(r"^fiyat\.satir\[(\d+)\]\.onerilen_fiyat_tl$")
ARA_FIYAT = "ara_fiyat"  # fiyat CSV kaynağında ara fiyat işareti (#186)
ARA_KAYNAK = re.compile(r"; " + ARA_FIYAT + r"; reddedilen=([0-9.|]+)$")
MAX_GERI_GONDERME = 2  # config.example.json'daki Çekirdek üst sınırıyla aynı; --max_geri_gonderme ile değişir


def tl(deger):
    """İki ondalıklı TL metni (ör. 999.00)."""
    return f"{Decimal(str(deger)):.2f}"


def ara_fiyat(reddedilen, liste):
    """Son reddedilen fiyat ile liste fiyatının ortası, iki ondalık (yarım kuruş yukarı)."""
    return ((Decimal(str(reddedilen)) + Decimal(str(liste))) / 2).quantize(Decimal("0.01"), ROUND_HALF_UP)


def urun_red_nedeni(gerekce, ad):
    """Ajan 3 gerekçesinden bu ürünün nedenleri ("<ürün>: ..." parçaları); bulunamazsa tamamı."""
    metin = str(gerekce).split(": ", 1)[1] if "alanda denetim düştü: " in str(gerekce) else str(gerekce)
    parcalar = [p.strip().rstrip(".") for p in metin.split("; ") if p.strip().startswith(f"{ad}:")]
    return "; ".join(parcalar) if parcalar else str(gerekce).strip().rstrip(".")


def maliyetli_urunler(yol):
    """Kullanıcının girdiği maliyet CSV'sinde (urun,birim_maliyet_tl,kaynak,uretim_zamani) geçerli
    maliyeti olan ürünler (#184). Ajan 2 tutarı kullanmaz, yalnız gerekçe ve kar_durumu için okur;
    kâr denetimi Ajan 3'ündür. Dosya okunamıyor ya da sütun eksikse ValueError."""
    try:
        baslik, satirlar = csv_oku(yol)
    except (OSError, UnicodeDecodeError, csv.Error) as hata:
        raise ValueError(f"okunamıyor ({hata.__class__.__name__})")
    if not {"urun", "birim_maliyet_tl", "kaynak", "uretim_zamani"} <= set(baslik or []):
        raise ValueError("urun,birim_maliyet_tl,kaynak,uretim_zamani sütunları olmalı")
    urunler = set()
    for s in satirlar:
        try:
            gecerli = Decimal(str(s["birim_maliyet_tl"]).strip()) >= 0 and str(s["kaynak"]).strip()
        except InvalidOperation:
            gecerli = False
        if gecerli and str(s["urun"]).strip():
            urunler.add(s["urun"].strip())
    return frozenset(urunler)


def red_zarfi_oku(yol):
    """Ajan 3'ün Ajan 2'ye red zarfı (docs/mesaj-bicimi.md). Uymuyorsa ValueError."""
    try:
        veri = json.loads(Path(yol).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as hata:
        raise ValueError(f"okunamıyor ({hata.__class__.__name__})")
    if not isinstance(veri, dict) or veri.get("durum") != "red" or veri.get("hedef_ajan") != "ajan2":
        raise ValueError("durum 'red' ve hedef_ajan 'ajan2' değil")
    alanlar = veri.get("sorunlu_alanlar")
    if not str(veri.get("gerekce") or "").strip() or not isinstance(alanlar, list) or not alanlar \
            or not all(isinstance(a, str) for a in alanlar):
        raise ValueError("gerekce boş ya da sorunlu_alanlar boş olmayan metin listesi değil")
    return veri


def onceki_tur(cikti_yolu, fiyat_yolu):
    """Bir önceki turun çıktısı: (ürün → eylem, düzeltilmiş ürünler, fiyat satırı no → ürün,
    ürün → (önerilen fiyat, daha önce reddedilen fiyatlar)).

    Fiyat satır numarası Ajan 3'ün saydığı gibidir: başlık 1, ilk veri satırı 2.
    Çekirdek `--cikti` dosyasını Ajan 2 adımından önce silebilir; bu durumda önceki eylem fiyat
    dosyasının kaynak metninden okunur (`rakip_medyan_fiyati` → kampanya_test_et, `liste_fiyati` →
    fiyati_koru) ve liste fiyatıyla yazılmış her ürün "düzeltilmiş" sayılır. Yeni analiz aynı
    girdiyle aynı sonucu ürettiği için doğal fiyati_koru ürünü bundan etkilenmez
    (duzeltmeyi_uygula yalnız kampanya_test_et önerisini liste fiyatına çevirir).
    """
    eylemler, duzeltilmis, satir_urun, csv_eylem, gecmis = {}, set(), {}, {}, {}
    try:
        for u in json.loads(Path(cikti_yolu).read_text(encoding="utf-8"))["urunler"]:
            eylemler[u["urun"]] = u["oneri"]["eylem"]
            if str(u["oneri"]["gerekce"]).startswith(RED_ISARETI):
                duzeltilmis.add(u["urun"])
    except (OSError, UnicodeDecodeError, ValueError, KeyError, TypeError):
        pass
    try:
        _, satirlar = csv_oku(fiyat_yolu)
        for no, satir in enumerate(satirlar, 2):
            ad, kaynak = satir.get("urun"), str(satir.get("kaynak", ""))
            satir_urun[no] = ad
            try:
                fiyat = Decimal(str(satir.get("onerilen_fiyat_tl", "")))
            except InvalidOperation:
                fiyat = None
            ara = ARA_KAYNAK.search(kaynak)
            if ara and fiyat is not None:
                gecmis[ad] = (fiyat, [Decimal(f) for f in ara.group(1).split("|") if f])
                # ara fiyat liste fiyatına doğru gider: reddedilenin üstündeyse düşürme, altındaysa artırma
                csv_eylem[ad] = "kampanya_test_et" if gecmis[ad][1] and fiyat > gecmis[ad][1][-1] else "fiyati_artir"
                duzeltilmis.add(ad)
            elif kaynak.endswith(f"; rakip_medyan_fiyati; {ARTIR_ISARETI}"):
                csv_eylem[ad] = "fiyati_artir"
            elif kaynak.endswith("; rakip_medyan_fiyati"):
                csv_eylem[ad] = "kampanya_test_et"
            elif kaynak.endswith("; liste_fiyati"):
                csv_eylem[ad] = "fiyati_koru"
            if fiyat is not None and ad not in gecmis:
                gecmis[ad] = (fiyat, [])
    except (OSError, UnicodeDecodeError, csv.Error, InvalidOperation):
        pass
    for ad, eylem in csv_eylem.items():
        eylemler.setdefault(ad, eylem)
        if eylem == "fiyati_koru":
            duzeltilmis.add(ad)
    return eylemler, duzeltilmis, satir_urun, gecmis


def duzeltme_plani(red, eylemler, duzeltilmis, satir_urun, gecmis=None, max_geri_gonderme=MAX_GERI_GONDERME):
    """(ürün → karar, ürün → reddedilen fiyatlar, eşlenemeyen alanlar). Karar 'ara_fiyat' |
    'fiyati_koru' | 'geri_cek'.

    Ajan 3 bir kampanya ya da artırma fiyatını reddettiyse reddedilen fiyat ile liste fiyatının ortası
    denenir (#186); ara fiyat da reddedilirse yeni orta nokta alınır. Ürün başına en fazla
    `max_geri_gonderme - 1` ara fiyat denenir, böylece son turda Çekirdek'in üst sınırı dolmadan
    liste fiyatı (fiyati_koru) gönderilir. fiyati_koru zaten reddedildiyse öneri geri çekilir
    (fiyat satırı yazılmaz). Önceki turlarda düzeltilen ürünler aynı kalır.
    """
    gecmis = gecmis or {}
    ara_siniri = max(max_geri_gonderme - 1, 0)
    plan, reddedilen = {}, {}
    for ad in duzeltilmis:
        onceki_red = gecmis.get(ad, (None, []))[1]
        if onceki_red and eylemler.get(ad) in FIYAT_EYLEMLERI:
            plan[ad], reddedilen[ad] = "ara_fiyat", list(onceki_red)  # aynı ara fiyat yeniden yazılır
        elif eylemler.get(ad) == "fiyati_koru" and ad in satir_urun.values():
            plan[ad] = "fiyati_koru"
        else:
            plan[ad] = "geri_cek"
    eslenemeyen = []
    for alan in red["sorunlu_alanlar"]:
        m = FIYAT_ALANI.match(alan)
        if not m:
            continue  # diğer alanlar yeniden hesapla düzelir
        ad = satir_urun.get(int(m.group(1)))
        if not ad:
            eslenemeyen.append(alan)
            continue
        onceki = plan.get(ad, eylemler.get(ad))
        if onceki in FIYAT_EYLEMLERI + ("ara_fiyat",):
            fiyat, onceki_red = gecmis.get(ad, (None, []))
            reddedilen[ad] = list(onceki_red) + ([fiyat] if fiyat is not None else [])
            denenen_ara = len(reddedilen[ad]) - 1  # ilki rakip medyanı, gerisi ara fiyat
            plan[ad] = "ara_fiyat" if fiyat is not None and denenen_ara < ara_siniri else "fiyati_koru"
        else:
            plan[ad] = "geri_cek"
    return plan, reddedilen, eslenemeyen


def duzeltmeyi_uygula(urunler, plan, reddedilen=None, red_gerekcesi="", max_geri_gonderme=MAX_GERI_GONDERME):
    """Planı yeni analizin önerilerine uygular.

    (fiyat yazılmayacak ürünler, ürün → (ara fiyat, reddedilen fiyatlar), uygulanan adımlar).
    Ara fiyat liste fiyatının altında kalmazsa ya da son reddedilenle aynı çıkarsa liste fiyatı korunur.
    """
    reddedilen = reddedilen or {}
    geri_cekilen, ara, adimlar = set(), {}, []
    for u in urunler:
        karar, o = plan.get(u["urun"]), u["oneri"]
        if not karar or o["eylem"] == "veri_topla":
            continue
        onceki, ad = o["eylem"], u["urun"]
        liste = Decimal(str(u["bizim_liste_fiyati"]))
        denenen = reddedilen.get(ad, [])
        denenen_metin = ", ".join(f"{tl(f)} TL" for f in denenen)
        neden = urun_red_nedeni(red_gerekcesi, ad) if red_gerekcesi else ""
        neden_metin = f" (son red: {neden})" if neden else ""
        adim = {"urun": ad, "onceki_eylem": onceki, "karar": karar,
                "reddedilen_fiyatlar": [float(f) for f in denenen]}
        if karar == "ara_fiyat" and onceki in FIYAT_EYLEMLERI and denenen:
            fiyat, son = ara_fiyat(denenen[-1], liste), Decimal(str(denenen[-1]))
            if min(son, liste) < fiyat < max(son, liste):
                ara[ad] = (fiyat, denenen)
                o["gerekce"] = (f"{RED_ISARETI} Ajan 3'ün reddettiği fiyatlar sırayla: {denenen_metin}{neden_metin}. "
                                f"Ara fiyat deneniyor: ({tl(denenen[-1])} + {tl(liste)}) ÷ 2 = {tl(fiyat)} TL "
                                f"(liste fiyatı {tl(liste)} TL). " + o["gerekce"])
                adim["ara_fiyat"] = float(fiyat)
                adimlar.append(adim)
                continue
            karar = adim["karar"] = "fiyati_koru"
            sebep = "ara fiyat liste fiyatına çok yakın"
        else:
            sebep = f"ara fiyat hakkı bitti (en fazla {max(max_geri_gonderme - 1, 0)} ara fiyat)"
        if karar == "fiyati_koru" and onceki in FIYAT_EYLEMLERI:
            o["eylem"] = "fiyati_koru"
            if len(denenen) > 1 or onceki == "fiyati_artir":
                o["gerekce"] = (f"{RED_ISARETI} Ajan 3'ün reddettiği fiyatlar sırayla: {denenen_metin}{neden_metin}; "
                                f"{sebep}, liste fiyatı {tl(liste)} TL korunuyor. " + o["gerekce"])
            else:  # kampanya_test_et, tek red
                o["gerekce"] = (f"{RED_ISARETI} Kampanya fiyatı (rakip medyanı {u['rakip_medyan_fiyati']} TL) "
                                f"Ajan 3'ün kâr denetiminden geçmedi{neden_metin}; liste fiyatı korunuyor. " + o["gerekce"])
        elif karar == "geri_cek":
            o["eylem"] = "fiyati_koru"
            o["gerekce"] = (f"{RED_ISARETI} Liste fiyatı da Ajan 3'ün kâr denetiminden geçmedi{neden_metin}; önerilen fiyat "
                            "geri çekildi, fiyat kararı maliyet doğrulanınca verilir. " + o["gerekce"])
            geri_cekilen.add(ad)
        else:
            continue
        adimlar.append(adim)
    return geri_cekilen, ara, adimlar


def yaz_fiyat(yol, satirlar):
    Path(yol).parent.mkdir(parents=True, exist_ok=True)
    with open(yol, "w", encoding="utf-8", newline="") as f:
        yazici = csv.DictWriter(f, fieldnames=FIYAT_ALANLARI, lineterminator="\n")
        yazici.writeheader()
        yazici.writerows(satirlar)


# ---------------------------------------------------------------- 3. teslim

def zarf(durum, hedef, gerekce, alanlar):
    return {"durum": durum, "hedef_ajan": hedef, "gerekce": gerekce, "sorunlu_alanlar": alanlar}


def yaz_json(yol, veri):
    Path(yol).parent.mkdir(parents=True, exist_ok=True)
    Path(yol).write_text(json.dumps(veri, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def calistir(arg, argv=None):
    referans = datetime.fromisoformat(arg.referans) if arg.referans else datetime.now(TR).replace(microsecond=0)
    iz = {
        "arac": "src/ajan2_analiz.py",
        "komut": " ".join(["python", "src/ajan2_analiz.py"] + (sys.argv[1:] if argv is None else list(argv))),
        "baslangic": datetime.now(TR).isoformat(timespec="seconds"),
        "referans_zamani": referans.isoformat(),
        "girdiler": {goreli(p): md5(p) for p in (arg.girdi, arg.urun_listesi, arg.siparisler, arg.maliyet)
                     if p and Path(p).exists()},
    }
    try:
        satirlar, katalog = alma(arg.girdi, arg.urun_listesi, referans)
    except Red as red:
        sonuc = zarf("red", "ajan1", red.gerekce, red.alanlar)
        yaz_json(arg.zarf, sonuc)
        for eski in (arg.cikti, arg.fiyat):
            Path(eski).unlink(missing_ok=True)  # eski çıktı Ajan 3'e aktarılmasın
        iz.update(asama="alma", sonuc=sonuc, cikti={goreli(arg.zarf): md5(arg.zarf)})
        _iz_yaz(arg.iz_klasoru, iz)
        print(f"RED → ajan1: {red.gerekce} ({', '.join(red.alanlar[:5])})")
        return 2

    sentetik = all(s["arac"] == SENTETIK_ARAC for s in satirlar)  # --referans varsa hep True
    uretim = referans if arg.referans else datetime.now(TR).replace(microsecond=0)
    donem = (date.fromisoformat(arg.baslangic), date.fromisoformat(arg.bitis)) if arg.baslangic and arg.bitis else None
    urunler, iliskiler, (bas, bit) = isleme(satirlar, katalog, arg.siparisler, arg.girdi,
                                            arg.urun_listesi, uretim.isoformat(), donem, arg.asgari_rakip,
                                            arg.maliyetli)
    cikti = {
        "surum": "1",
        "veri_turu": "sentetik_test" if sentetik else "web_ve_sentetik_siparis",
        "para_birimi": "TRY",
        "uretim_zamani": uretim.isoformat(),
        "siparis_donemi": {"baslangic": bas.isoformat(), "bitis": bit.isoformat()},
        "urunler": urunler,
        "iliskiler": iliskiler,
    }
    geri_cekilen, ara, red_notu = set(), {}, ""
    if arg.red_zarfi:
        plan, reddedilen, eslenemeyen = duzeltme_plani(arg.red, *arg.onceki, max_geri_gonderme=arg.max_geri_gonderme)
        geri_cekilen, ara, adimlar = duzeltmeyi_uygula(urunler, plan, reddedilen, arg.red["gerekce"],
                                                       arg.max_geri_gonderme)
        iz["ajan3_reddi"] = {"zarf": goreli(arg.red_zarfi), "md5": md5(arg.red_zarfi),
                             "gerekce": arg.red["gerekce"], "sorunlu_alanlar": arg.red["sorunlu_alanlar"],
                             "duzeltmeler": adimlar, "eslenemeyen_alanlar": eslenemeyen}
        etiket = {"fiyati_koru": "fiyati_koru", "geri_cek": "öneri geri çekildi"}
        ozet = "; ".join(f"{a['urun']} {a['onceki_eylem']} → "
                         + (f"ara fiyat {tl(a['ara_fiyat'])} TL" if "ara_fiyat" in a else etiket[a["karar"]])
                         for a in adimlar)
        red_notu = (f" Ajan 3 reddi ({goreli(arg.red_zarfi)}) üzerine yeniden hesaplandı"
                    + (f": {ozet}." if ozet else "; fiyat önerisinde değişiklik yok."))
    yaz_json(arg.cikti, cikti)
    fiyatlar = onerilen_fiyatlar(urunler, goreli(arg.cikti), goreli(arg.urun_listesi), uretim.isoformat(),
                                 geri_cekilen, ara)
    yaz_fiyat(arg.fiyat, fiyatlar)
    sonuc = zarf("onay", "ajan3",
                 f"{len(satirlar)} rakip satırı alındı, {len(urunler)} ürün analiz edildi; çıktı {goreli(arg.cikti)}, "
                 f"önerilen fiyat {goreli(arg.fiyat)} ({len(fiyatlar)} ürün)." + red_notu,
                 [])
    yaz_json(arg.zarf, sonuc)
    iz.update(asama="teslim", sonuc=sonuc,
              ozet={u["urun"]: {"fark": u["fiyat_farki_yuzde"], "eylem": u["oneri"]["eylem"]} for u in urunler},
              cikti={goreli(p): md5(p) for p in (arg.cikti, arg.fiyat, arg.zarf)})
    _iz_yaz(arg.iz_klasoru, iz)
    print(f"ONAY → ajan3: {len(urunler)} ürün, çıktı {goreli(arg.cikti)}")
    return 0


def _hepsi_sentetik(girdi):
    try:
        _, satirlar = csv_oku(girdi)
    except (OSError, UnicodeDecodeError, csv.Error):
        return True  # okunamayan girdi alma aşamasında gerekçeli red alır
    return all(s.get("arac") == SENTETIK_ARAC for s in satirlar)


def _iz_yaz(klasor, iz):
    iz["bitis"] = datetime.now(TR).isoformat(timespec="seconds")
    ad = datetime.now(TR).strftime("%Y%m%d-%H%M%S") + f"-{iz['sonuc']['durum']}.json"
    yaz_json(Path(klasor) / ad, iz)


class _Ayristirici(argparse.ArgumentParser):
    def error(self, message):
        """Kullanım hataları 1 ile çıkar; 2 yalnız Ajan 1'e red demektir."""
        self.print_usage(sys.stderr)
        self.exit(1, f"Hata: {message}\n")


def main(argv=None):
    for akis in (sys.stdout, sys.stderr):  # Windows konsolunda → ve Türkçe harfler çökmesin (#158)
        if hasattr(akis, "reconfigure"):
            akis.reconfigure(encoding="utf-8")
    p = _Ayristirici(description=__doc__.split("\n\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--girdi", required=True, help="Ajan 1'in 19 sütunlu rakip CSV'si")
    p.add_argument("--urun_listesi", default=str(KOK / "data/urun-listesi-web.csv"))
    p.add_argument("--siparisler", default=str(KOK / "data/siparisler-web.csv"))
    p.add_argument("--referans", help="Alma anı (ISO 8601, saat dilimli). Verilmezse şimdi.")
    p.add_argument("--baslangic", help="Sipariş dönemi başlangıcı (YYYY-AA-GG); verilmezse verinin ilk günü")
    p.add_argument("--bitis", help="Sipariş dönemi bitişi (YYYY-AA-GG); verilmezse verinin son günü")
    p.add_argument("--cikti", default=str(KOK / "data/ajan2-cikti.json"))
    p.add_argument("--zarf", default=str(KOK / "data/ajan2-zarf.json"))
    p.add_argument("--fiyat", default=str(KOK / "data/ajan2-onerilen-fiyat.csv"),
                   help="Ajan 3 için önerilen fiyat CSV'si: urun,onerilen_fiyat_tl,kaynak,uretim_zamani")
    p.add_argument("--iz_klasoru", default=str(KOK / "runs/ajan2"))
    p.add_argument("--red_zarfi", help="Ajan 3'ün hedef_ajan: ajan2 red zarfı (Çekirdek'in arşivlediği "
                                       "runs/<oturum>/tur-<n>-red-*.json); verilirse analiz bu gerekçeyle düzeltilir")
    p.add_argument("--max_geri_gonderme", type=int, default=MAX_GERI_GONDERME,
                   help="Çekirdek'in geri gönderme üst sınırı (config: max_geri_gonderme). Red sonrası ürün "
                        "başına en fazla bunun bir eksiği kadar ara fiyat denenir (#186)")
    p.add_argument("--maliyet", help="Kullanıcının girdiği maliyet CSV'si (#184). Verilmezse kârlılık "
                                     "denetlenmez; verilirse gerekçe ve kar_durumu buna göre yazılır")
    p.add_argument("--asgari_rakip", type=int, default=ASGARI_AYNI_BOY_RAKIP,
                   help="Boyu yazan üründe aynı boyda gereken en az geçerli rakip; azsa veri_topla (#183)")
    arg = p.parse_args(argv)
    arg.maliyetli = frozenset()
    if arg.maliyet:
        try:
            arg.maliyetli = maliyetli_urunler(arg.maliyet)
        except ValueError as hata:
            p.error(f"--maliyet {arg.maliyet}: {hata}")
    if arg.asgari_rakip < 1:
        p.error("--asgari_rakip en az 1 olmalı")
    if arg.max_geri_gonderme < 1:
        p.error("--max_geri_gonderme en az 1 olmalı")
    if arg.red_zarfi:
        try:
            arg.red = red_zarfi_oku(arg.red_zarfi)
        except ValueError as hata:
            p.error(f"--red_zarfi {arg.red_zarfi}: {hata}")
        # Önceki turun çıktısı silinmeden okunur: Ajan 3'ün satır numaraları bu dosyalara göredir.
        arg.onceki = onceki_tur(arg.cikti, arg.fiyat)
    # Silmeden önce yol çakışması: bir çıktı başka bir çıktıyı ezmemeli, bir girdiyi silmemeli.
    ciktilar = {"--cikti": arg.cikti, "--zarf": arg.zarf, "--fiyat": arg.fiyat}
    girdiler = {"--girdi": arg.girdi, "--urun_listesi": arg.urun_listesi, "--siparisler": arg.siparisler}
    if arg.red_zarfi:
        girdiler["--red_zarfi"] = arg.red_zarfi
    if arg.maliyet:
        girdiler["--maliyet"] = arg.maliyet
    gorulen = {}
    for ad, yol in list(girdiler.items()) + list(ciktilar.items()):
        anahtar = Path(yol).resolve()
        if anahtar in gorulen and ad in ciktilar:
            p.error(f"{ad} ile {gorulen[anahtar]} aynı dosyayı gösteriyor; çıktı yolları girdilerden ve birbirinden farklı olmalı")
        gorulen.setdefault(anahtar, ad)
    # Her çalıştırma temiz başlar: doğrulamalardan önce eski çıktı ve zarf silinir,
    # böylece hiçbir hata yolunda eski bir onay zarfı Ajan 3'e kalmaz.
    for eski in (arg.cikti, arg.zarf, arg.fiyat):
        Path(eski).unlink(missing_ok=True)
    if arg.referans:
        try:
            if datetime.fromisoformat(arg.referans).utcoffset() is None:
                raise ValueError
        except ValueError:
            p.error("--referans saat dilimli ISO 8601 olmalı (ör. 2026-11-29T18:00:00+03:00)")
        if not _hepsi_sentetik(arg.girdi):
            p.error("--referans yalnız tüm satırları sentetik-fixture olan test girdisinde kullanılır; "
                    "gerçek veride alma anı kullanılmalı")
    if bool(arg.baslangic) != bool(arg.bitis):
        p.error("--baslangic ve --bitis birlikte verilmeli")
    if arg.baslangic:
        try:
            bas, bit = date.fromisoformat(arg.baslangic), date.fromisoformat(arg.bitis)
        except ValueError:
            p.error("--baslangic ve --bitis YYYY-AA-GG biçiminde olmalı")
        if bas > bit:
            p.error("--baslangic, --bitis'ten sonra olamaz")
    return calistir(arg, argv)


if __name__ == "__main__":
    sys.exit(main())
