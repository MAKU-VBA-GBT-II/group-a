"""Ajan 1'i çalıştırır: kartları alır, işler, tabloyu ve çalışma raporunu yazar.

Kullanım (repo kökünden):  python -m src.ajan1.calistir
Yalnız bazı ürünleri yeniden toplamak için:  python -m src.ajan1.calistir --urun Ruj --urun Şampuan
Çıktılar: data/ajan1-cikti.csv ve runs/ajan1/<zaman>.json
Teslim kontrolleri (ajan1-teslim §1) ayrı adımda: python -m src.ajan1.teslim
"""
import json
import re
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

from . import bauhaus, derin, dr, ek_bilgi, gratis, ikea, neden, ortak, red

SITELER = [gratis, ikea, bauhaus, dr]   # yeni site: ajan1-kaynak-ekleme (D&R: 26 Aralık)

CIKTI = ortak.KOK / "data" / "ajan1-cikti.csv"
RAPOR_KLASORU = ortak.KOK / "runs" / "ajan1"
AJAN2_CIKTI = ortak.KOK / "data" / "ajan2-cikti.json"
# Aynı koşuda derin toplama (Hilal, 27 Aralık): vitrin (ilk 100 ürün) bizim boyumuzda yeterli
# güvenilir rakip vermezse aynı kategori DERIN_SINIR'a kadar yeniden okunur. Ajan 1'in süre sınırı
# 600 sn (config rol_zaman_asimi_saniye); koşunun bu saniyesinden sonra derin okuma başlatılmaz.
DERIN_ZAMAN_SINIRI = 300


def _kart_url(modul, k):
    """isle() ile aynı adres biçimi (sorgu kısmı atılır)."""
    return (k["url"] if k["url"].startswith("http") else modul.ALAN + k["url"]).split("?")[0]


def isle(urun, kat_adi, kartlar, tanim, liste_fiyatlari, rozetler, site, modul=gratis, onceki=None, sozluk=None):
    """ajan1-isleme: fiyat okuma, eşleştirme, eleme, tekrar ayıklama, rapor notları."""
    kategori, liste = liste_fiyatlari[urun]
    t = tanim[urun]
    satirlar, gorulen = [], set()
    rapor = {"okunan_kart": len(kartlar), "haric": Counter(), "kararsiz": [],
             "kosullu_fiyat": Counter(), "kosullu_ornek": [], "bilinmeyen_fiyat_etiketi": [],
             "rozet": Counter(), "taninmayan_rozet": [], "fiyat_okunamadi": [], "stokta_yok_fiyatsiz": [],
             "ustu_cizili_dogrulanamadi": [], "tekrar": 0, "elendi": Counter(),
             "kampanya_bitisleri": [], "ad_ya_da_adres_yok": 0, "ek_bilgi": []}
    for k in kartlar:
        if not k.get("url") or not k.get("ad"):
            # Sessizce atlanmaz: 2 Aralık'ta site yapısı değişince 430 kart iz bırakmadan kayboldu.
            rapor["ad_ya_da_adres_yok"] += 1
            continue
        url = (k["url"] if k["url"].startswith("http") else modul.ALAN + k["url"]).split("?")[0]
        if url in gorulen:
            rapor["tekrar"] += 1
            continue
        gorulen.add(url)

        karar, ayrinti = ortak.eslestir(k["ad"], t, kat_adi, sozluk, k.get("markalar", ()), urun)
        if karar == "haric":
            rapor["haric"][ayrinti] += 1
            continue
        if karar == "kararsiz":
            rapor["kararsiz"].append({"ad": k["ad"], "url": url})
            continue

        # Bauhaus stokta olmayan ürünün kartında "Beni Bilgilendir" yazıyor (7 Aralık, 97 kartta 7).
        stokta_yok = any(re.search(r"tükendi|stokta yok|gelince haber ver|beni bilgilendir", s, re.I) for s in k["satirlar"])
        f = modul.kart_fiyatlari(k["satirlar"], k["ad"], k.get("ustu_cizili", ()))
        if f is None:
            # Gratis stokta olmayan ürünün fiyatını göstermiyor, yerine "Gelince Haber Ver"
            # yazıyor (28 Kasım, 4 güneş ürünü). Fiyatsız satır yazılamaz; ayrı sayılır.
            rapor["stokta_yok_fiyatsiz" if stokta_yok else "fiyat_okunamadi"].append(url)
            continue
        for etiket, metin in f["kosullu"]:
            rapor["kosullu_fiyat"][etiket] += 1
            if len(rapor["kosullu_ornek"]) < 3:
                rapor["kosullu_ornek"].append({"ad": k["ad"], "etiket": etiket, "fiyat": metin,
                                               "karsilastirma": f["ham"]})
        for etiket, metin in f["bilinmeyen"]:
            rapor["bilinmeyen_fiyat_etiketi"].append({"ad": k["ad"], "etiket": etiket, "fiyat": metin})
        if not f["ustu_cizili_dogrulandi"]:
            rapor["ustu_cizili_dogrulanamadi"].append(url)

        kampanya = bool(f.get("kampanya_bitis") or f.get("kampanya_etiketi"))
        if f.get("kampanya_bitis"):
            # Kampanyanın bitişi kategori sayfasında görünüyorsa rapora yazılır (ajan1-isleme §5):
            # Ajan 3 fiyatı yeniden doğrularken kampanyanın bitmesinden doğan farkı hata sanmaz.
            rapor["kampanya_bitisleri"].append({"ad": k["ad"], "url": url, "bitis": f["kampanya_bitis"],
                                                "liste": f["liste"], "indirimli": f["indirimli"]})
        for r in k.get("rozet", []):
            bilgi = rozetler.get((site, r))
            if bilgi is None:
                rapor["taninmayan_rozet"].append({"rozet_id": r, "ornek_urun": url})
                continue
            rapor["rozet"][bilgi["yazi"]] += 1
            kampanya = kampanya or bilgi["fiyati_etkiler"] == "evet"

        # Eşleşme (bant, makul aralık) rakibin normal fiyatıyla: geçici kampanya ürünün türünü
        # değiştirmez; normal fiyat normal fiyatla kıyaslanır (Hilal, 12 Aralık; Ajan 2/3 #172 ile aynı).
        normal = f["liste"]
        stok = "yok" if stokta_yok else "var"
        elendi = ortak.eleme_gerekcesi(urun, k["ad"], normal, liste, stok)
        if elendi:
            rapor["elendi"][elendi] += 1
        fiyat_turu = "liste" if not f["indirimli"] else ("kampanya" if kampanya else "indirimli")
        satirlar.append({
            "bizim_urun": urun, "kategori": kategori, "rakip_urun_adi": k["ad"],
            "eslesme_yontemi": "benzer",
            "eslesme_guveni": ortak.guven(ayrinti, ortak.birim_uyumlu(t["birim"], k["ad"]),
                                          normal, t["makul"]),
            "birim_miktar": ortak.birim_miktar(k["ad"]),
            "ham_fiyat_metni": f["ham"],
            "liste_fiyati": ortak.iki_ondalik(f["liste"]),
            "indirimli_fiyat": ortak.iki_ondalik(f["indirimli"]),
            "fiyat_turu": fiyat_turu, "kdv_dahil": "evet", "para_birimi": "TRY",
            "stok_durumu": stok, "rakip_site": site, "urun_url": url,
            "bulma_yolu": k["bulma_yolu"], "cekilme_zamani": k["cekilme_zamani"],
            "arac": "playwright", "elendi": elendi,
        })
        # Sözleşmeye girmeyen paket, kampanya türü ve kargo bilgisi ayrı dosyaya (ek_bilgi.py, 26 Aralık).
        rapor["ek_bilgi"].append(ek_bilgi.satir(satirlar[-1], f["kosullu"], k.get("kargo", "")))

    # Fiyat değişimi notu (ajan1-isleme §5): indirimli ve normal ürünlerin medyanı
    karsi = lambda s: float(s["indirimli_fiyat"] or s["liste_fiyati"])
    indirimli = [karsi(s) for s in satirlar if s["indirimli_fiyat"]]
    normal = [karsi(s) for s in satirlar if not s["indirimli_fiyat"]]
    rapor["satir"] = len(satirlar)
    rapor["medyan_indirimli"] = statistics.median(indirimli) if indirimli else None
    rapor["medyan_normal"] = statistics.median(normal) if normal else None
    rapor["liste_fiyatimiz"] = liste
    gecerli = [karsi(s) for s in satirlar if not s["elendi"]]
    if gecerli and abs(statistics.median(gecerli) - liste) / liste > 0.5:
        rapor["uyari"] = "medyan liste fiyatımızdan %50'den fazla sapıyor"
    rapor["fiyat_degisimi"] = fiyat_degisimi(urun, site, satirlar, onceki or {})
    return satirlar, {k: (dict(v) if isinstance(v, Counter) else v) for k, v in rapor.items()}


def cok_islevli_satirlar(satirlar, tanim, liste_fiyatlari, sozluk):
    """Karar 8, 10 ve 11.7: SPF'li cilt bakım ürünü iki kategoride yer alır.

    - Nemlendirici satırında SPF ya da güneş koruması varsa, ürün Güneş Kremi'nde de
      `orta` güvenle yer alır.
    - Güneş Kremi sayfasında bulunan ama baş ismi nemlendirici olan SPF'li ürün (eşleştirmede
      'cok_islevli'), asıl kategorisi Nemlendirici'de kural 4'e göre yer alır.
    Aynı ürün aynı ürünümüzde iki kez yazılmaz (karar 9); kimlik urun_url'dir.
    """
    var = {(s["bizim_urun"], s["urun_url"]) for s in satirlar}
    ek, liste = [], []

    def ekle(kaynak, hedef, guven_ifadesi):
        if hedef not in tanim or hedef not in liste_fiyatlari or (hedef, kaynak["urun_url"]) in var:
            return
        t = tanim[hedef]
        kategori, liste_fiyati = liste_fiyatlari[hedef]
        normal = float(kaynak["liste_fiyati"])  # eşleşme normal fiyatla (12 Aralık)
        yeni = dict(kaynak, bizim_urun=hedef, kategori=kategori,
                    eslesme_guveni=ortak.guven(guven_ifadesi, ortak.birim_uyumlu(t["birim"], kaynak["rakip_urun_adi"]),
                                               normal, t["makul"]),
                    elendi=ortak.eleme_gerekcesi(hedef, kaynak["rakip_urun_adi"], normal,
                                                 liste_fiyati, kaynak["stok_durumu"]))
        ek.append(yeni)
        var.add((hedef, kaynak["urun_url"]))
        liste.append({"ad": kaynak["rakip_urun_adi"], "url": kaynak["urun_url"],
                      "urunler": [kaynak["bizim_urun"], hedef]})

    for s in list(satirlar):
        ad = s["rakip_urun_adi"]
        if s["bizim_urun"] in ortak.CILT_BAKIM and ortak.SPF.search(ortak._kucuk(ad)):
            ekle(s, "Güneş Kremi", "cok_islevli")
        elif s["bizim_urun"] == "Güneş Kremi":
            karar, ayrinti = ortak.eslestir(ad, tanim["Güneş Kremi"], None, sozluk, (), "Güneş Kremi")
            if ayrinti == "cok_islevli":
                for hedef in ortak.CILT_BAKIM:
                    k2, a2 = ortak.eslestir(ad, tanim[hedef], None, sozluk, (), hedef)
                    if k2 == "dahil":
                        ekle(s, hedef, a2)
    return ek, liste


DEGISIM_ESIGI = 0.05   # liste fiyatı medyanında %5'ten küçük fark "aynı" sayılır
ORNEKLEM_FARKI = 0.25  # ürün sayıları %25'ten fazla farklıysa karşılaştırma kesin hüküm vermez


def onceki_tarama(yol=ortak.KOK / "data" / "web-fiyat-taramasi.csv"):
    """Önceki web fiyat taraması (24–25 Kasım, PR #103/#107): (ürün, site) -> satır."""
    import csv
    try:
        with open(yol, encoding="utf-8") as f:
            return {(r["urun"], r["site"]): r for r in csv.DictReader(f)}
    except OSError:
        return {}


def fiyat_degisimi(urun, site, satirlar, onceki):
    """ajan1-isleme §5: fiyat değişiminin nedeni, sayfadaki etikete ve önceki taramaya göre.

    Karşılaştırma ürün düzeyindedir: bugünkü satırların liste fiyatı medyanı, önceki
    taramanın medyanıyla. Önceki tarama kategori sayfasının ilk ürünleriyle yapıldığı için
    (n sütunu) bugünkü örneklemle birebir aynı değildir; bu not rapora da yazılır.
    """
    if not satirlar:
        return None
    eski = onceki.get((urun, site))
    kampanyali = sum(1 for s in satirlar if s["indirimli_fiyat"])
    liste_medyan = statistics.median(float(s["liste_fiyati"]) for s in satirlar)
    not_ = {"kampanyali_ya_da_indirimli": kampanyali, "normal": len(satirlar) - kampanyali,
            "liste_fiyati_medyani": liste_medyan}
    if not eski or not eski.get("medyan"):
        not_["neden"] = "Önceki taramada bu ürün ve site yok; karşılaştırılamadı."
        return not_
    eski_medyan = float(eski["medyan"])
    oran = (liste_medyan - eski_medyan) / eski_medyan
    not_.update({"onceki_medyan": eski_medyan, "onceki_n": int(float(eski["n"])),
                 "degisim_yuzde": round(oran * 100, 1),
                 "kaynak": "data/web-fiyat-taramasi.csv (önceki tarama ilk sayfa ürünleriyle yapıldı)"})
    # Örneklemler farklıysa (ör. önceki tarama yalnız ilk sayfa: n 24, bugün 99; ya da önceki
    # taramada abajurlar yoktu) medyan farkı fiyattan değil, karşılaştırılan ürün kümesinden
    # gelebilir; kesin hüküm ("düştü, kalıcı olabilir") verilmez.
    onceki_n, bugun_n = not_["onceki_n"], len(satirlar)
    if onceki_n and abs(bugun_n - onceki_n) / onceki_n > ORNEKLEM_FARKI:
        ek = f"örneklem farklı (önceki {onceki_n}, bugün {bugun_n} ürün)"
        if abs(oran) < DEGISIM_ESIGI:
            not_["neden"] = f"Liste fiyatı önceki taramayla aynı düzeyde; {ek}."
        else:
            not_["neden"] = (f"Liste fiyatı medyanı {eski_medyan:.2f} → {liste_medyan:.2f} TL; {ek}, "
                             f"fark fiyattan değil örneklemden olabilir.")
        return not_
    if abs(oran) < DEGISIM_ESIGI:
        not_["neden"] = (f"Kampanyalı fiyat (liste fiyatı medyanı {liste_medyan:.2f} TL); normal fiyat değişmedi."
                         if kampanyali else "Liste fiyatı önceki taramayla aynı düzeyde.")
    elif oran < 0:
        not_["neden"] = f"Liste fiyatı düştü ({eski_medyan:.2f} → {liste_medyan:.2f} TL); kalıcı olabilir."
    else:
        not_["neden"] = f"Liste fiyatı yükseldi ({eski_medyan:.2f} → {liste_medyan:.2f} TL)."
    return not_


DUSUS_ORANI = 0.5       # ürünün satır sayısı son geçen teslimin yarısının altına düşerse şüpheli
DUSUS_ALT_SINIRI = 10   # az satırlı üründe birkaç ürünün çıkması şüphe sayılmaz
FIYAT_SICRAMASI = 0.5   # aynı adreste etiketsiz %50'den büyük fiyat farkı rapora not düşülür


def kiyas_tabani(klasor=None):
    """Karşılaştırma tabanı: teslimden geçmiş en son toplamanın ürün başına satır sayısı.

    Taban, son yazılan tablo değil son *geçen* tablodur: yarım kalmış bir toplama teslimden
    geçmediği için sonraki toplamanın tabanı olamaz, düşüş böyle "aklanmaz".
    Hiç geçen rapor yoksa mevcut tablo sayılır."""
    klasor = Path(klasor or RAPOR_KLASORU)
    for r in sorted(klasor.glob("*.json"), reverse=True):
        if r.name.endswith("-red-yanit.json"):
            continue
        try:
            t = json.loads(r.read_text(encoding="utf-8")).get("teslim", {})
        except ValueError:
            continue
        if t.get("sonuc") == "gecti" and t.get("urun_basina"):
            return t["urun_basina"], r.name
    return ortak.tablo_say(CIKTI), CIKTI.name


def onceki_ile_karsilastir(toplanan, yeni_satirlar, taban, onceki_satirlar):
    """Toplama anında iki kontrol (6 Aralık):

    1. Ürün başına satır sayısı tabana göre yarıdan fazla düştüyse ürün şüphelidir; teslim
       bu ürün için düşer (2 Aralık'ta Gratis'in başlık değişikliği böyle bir düşüştü).
    2. Aynı adreste iki taramada da etiketsiz (liste) fiyat %50'den fazla değiştiyse rapora not
       düşülür; satır elenmez. Kampanya ve indirim fiyat_turu ile zaten etiketli olduğu için
       bu not yalnız yanlış fiyat öğesinin okunmasını (taksit, birim fiyat) yakalamaya yöneliktir.
    """
    sayi = Counter(s["bizim_urun"] for s in yeni_satirlar)
    dusus = {}
    for urun in sorted(toplanan):
        once = taban.get(urun)
        if not once:
            continue
        simdi = sayi.get(urun, 0)
        dusus[urun] = {"onceki": once, "simdi": simdi,
                       "supheli": once >= DUSUS_ALT_SINIRI and simdi < once * DUSUS_ORANI}
    eski = {(r["bizim_urun"], r["urun_url"]): r for r in onceki_satirlar if not red.bozuk_mu(r)}
    sicrama = []
    for s in yeni_satirlar:
        e = eski.get((s["bizim_urun"], s["urun_url"]))
        if s["bizim_urun"] not in toplanan or not e or not (e["fiyat_turu"] == s["fiyat_turu"] == "liste"):
            continue
        try:
            a, b = float(e["liste_fiyati"]), float(s["liste_fiyati"])
        except ValueError:
            continue
        if a and abs(b - a) / a > FIYAT_SICRAMASI:
            sicrama.append({"urun": s["bizim_urun"], "ad": s["rakip_urun_adi"], "url": s["urun_url"],
                            "onceki": a, "simdi": b,
                            "not": "iki taramada da etiketsiz fiyat; yanlış fiyat öğesi okunmuş olabilir"})
    return dusus, sicrama


def nedenleri_yaz(rapor):
    """Her başarısız kategoriye neden ve öneri yazar (ortak.hata_nedeni).

    Site bırakılınca denenmeyen ürünler, bırakılmaya yol açan ürünün nedenini alır; kendi
    izleri olmadığı için ayrı ayrı bakılırsa "belirlenemedi" çıkardı (Ali, #154)."""
    birakilma = {}
    for b in rapor["basarisiz"]:
        if b.get("gerekce", "").startswith("denenmedi") and b.get("site") in birakilma:
            b.update(birakilma[b["site"]])
            continue
        b.update(ortak.hata_nedeni(b.get("gerekce", ""),
                                   rapor["kategori"].get(f"{b.get('site')}/{b.get('urun')}", {}).get("iz", [])))
        if b.get("gerekce", "").startswith("site bırakıldı"):
            birakilma[b.get("site")] = {k: b[k] for k in ("neden", "aciklama", "oneri")}


def korunan_satirlar(okunan, toplanan):
    """Kısmi toplamada tablodan olduğu gibi kalan satırlar ve atılan bozuk satırların numaraları.

    toplanan: (ürün, site) çiftleri ya da ürün adları (ürünün bütün siteleri). Bir ürün birden
    çok siteden toplanıyorsa (Masa Lambası: IKEA + Bauhaus) eski satır, yalnız kendi sitesi
    yeniden toplandıysa düşer. 7 Aralık: IKEA'nın listesi gelmeyince Bauhaus başarılı olduğu için
    Masa Lambası "toplandı" sayılmış, 94 IKEA satırı silinip yerine 94 Bauhaus satırı geçmişti;
    sayı tuttuğu için düşüş kontrolü de görmemişti.

    Sütun sayısı tutmayan satır korunmaz: sütunları kaymış olabilir, bizim_urun'una bile
    güvenilemez; ürünü red planında adresinden bulunup yeniden toplanır (C kuralı, #150).
    """
    bozuk = [no for no, r in enumerate(okunan, 2) if red.bozuk_mu(r)]
    yenilendi = lambda r: r["bizim_urun"] in toplanan or (r["bizim_urun"], r.get("rakip_site")) in toplanan
    eski = [r for r in okunan if not red.bozuk_mu(r) and not yenilendi(r)]
    return eski, bozuk


def _red_yanit_yaz(yanit, zaman, rapor_yolu=None):
    """Red yanıt raporunu runs/ajan1/<zaman>-red-yanit.json olarak yazar.

    Çıkış kodu: her sorunlu alan düzeldiyse 0; ele alınamayan, toplanamayan, değişmeyen ya da
    başka ajana iletilmesi gereken alan varsa 2 (cagri-sozlesmesi.md: 2 = kısmi)."""
    if rapor_yolu is not None:
        rapor_yolu = Path(rapor_yolu)
        # Rapor klasörü repo dışındaysa (deneme ortamı) tam yol yazılır, çökülmez (Ali, #150).
        yanit["toplama_raporu"] = (rapor_yolu.relative_to(ortak.KOK).as_posix()
                                   if rapor_yolu.is_relative_to(ortak.KOK) else str(rapor_yolu))
    RAPOR_KLASORU.mkdir(parents=True, exist_ok=True)
    yol = RAPOR_KLASORU / (zaman.replace(":", "-") + "-red-yanit.json")
    yol.write_text(json.dumps(yanit, ensure_ascii=False, indent=2), encoding="utf-8")
    if rapor_yolu is not None:
        # Çekirdek runs/ajan1/ altındaki en son raporu oturum özetine bağlar; yanıt oradan bulunur.
        toplama = json.loads(Path(rapor_yolu).read_text(encoding="utf-8"))
        toplama["red_yanit"] = yol.relative_to(ortak.KOK).as_posix() if yol.is_relative_to(ortak.KOK) else str(yol)
        Path(rapor_yolu).write_text(json.dumps(toplama, ensure_ascii=False, indent=2), encoding="utf-8")
    print(red.ozet_satiri(yanit))
    print(f"Red yanıtı: {yol}")
    return 0 if set(yanit["ozet"]) <= {"duzeltildi"} else 2


def secenekler(argv=None):
    import argparse
    p = argparse.ArgumentParser(description="Ajan 1: rakip fiyatlarını toplar (skills/ajan1-*)")
    p.add_argument("--urun", action="append", metavar="ÜRÜN",
                   help="Yalnız bu ürünü yeniden topla (birden çok kez verilebilir). Tablodaki diğer "
                        "ürünlerin satırları olduğu gibi kalır. Tazelik kapısı ve red zarfı için (ajan1-teslim).")
    p.add_argument("--red", metavar="ZARF",
                   help="Ajan 2 ya da Ajan 3'ün Ajan 1'e gönderdiği red zarfı (Çekirdeğin "
                        "runs/<oturum>/tur-<n>-red-*.json arşivi). Sorunlu ürünler yeniden toplanır ve "
                        "runs/ajan1/ altına red yanıt raporu yazılır (#142).")
    p.add_argument("--ajan2_cikti", default=str(AJAN2_CIKTI), metavar="JSON",
                   help="Derin toplama için Ajan 2'nin son çıktısı (varsayılan data/ajan2-cikti.json). Ajan 2 "
                        "bir ürüne veri_topla dediyse ve son toplama 100 sınırına takıldıysa o site ve ürün "
                        f"için sınır {derin.DERIN_SINIR} olur (src/ajan1/derin.py).")
    p.add_argument("--derin_yok", action="store_true", help="Derin toplamayı kapat; her kategoride 100 sınırı.")
    return p.parse_args(argv)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows konsolunda Türkçe harfler
    arg = secenekler(argv)

    tanim = ortak.eslesme_tanimlari()
    liste_fiyatlari = ortak.web_liste_fiyatlari()
    rozetler = ortak.rozet_sozlugu()
    onceki = onceki_tarama()
    sozluk = {k: ortak.bas_isim_sozlugu(tanim, k) for k in {t["kategori"] for t in tanim.values()}}  # karar 11
    sadece = set(arg.urun or [])
    bilinen = {u for m in SITELER for u in m.KATEGORILER}
    zarf = plan = None
    if arg.red:
        import csv
        try:
            zarf = red.zarf_oku(arg.red)
        except red.GecersizZarf as e:
            print(f"Red zarfı kullanılamadı: {e}")
            return 1
        mevcut = []
        if CIKTI.exists():
            with open(CIKTI, encoding="utf-8", newline="") as f:
                mevcut = list(csv.DictReader(f))
        site_urunleri = {m.ALAN.split("://www.", 1)[-1]: set(m.KATEGORILER) for m in SITELER}
        plan = red.plan_cikar(zarf, mevcut, bilinen, tanim, site_urunleri)
        print(f"Red zarfı: {zarf.get('gerekce', '')}")
        if not plan["tam"] and not plan["urunler"]:
            # Ajan 1'in düzeltebileceği bir alan yok: toplama yapılmaz, yalnız yanıt yazılır.
            yanit = red.yanit_raporu(zarf, arg.red, plan, mevcut, {})
            return _red_yanit_yaz(yanit, ortak.simdi())
        # Tam toplamada --urun ile verilen kısıt da kalkar; yoksa "hepsi" isteği kısmi kalırdı (Ali, #150).
        sadece = set() if plan["tam"] else sadece | plan["urunler"]
    if sadece - bilinen:
        print(f"Bilinmeyen ürün: {', '.join(sorted(sadece - bilinen))}. Bilinenler: {', '.join(sorted(bilinen))}")
        return 1
    from playwright.sync_api import sync_playwright   # red yanıtı toplamasız yazılırken gerekmez
    baslangic = ortak.simdi()
    rapor = {"baslangic": baslangic, "site": {}, "kategori": {}, "basarisiz": []}
    if sadece:
        rapor["kismi_toplama"] = sorted(sadece)
    # Derin toplama (Hilal, 26 Aralık): plan toplamadan önce, önceki raporlardan çıkarılır.
    if arg.derin_yok:
        derin_plani, derin_notlari = {}, ["--derin_yok verildi; her kategoride 100 sınırı"]
    else:
        derin_plani, derin_notlari = derin.plan_cikar(arg.ajan2_cikti, RAPOR_KLASORU, SITELER)
    rapor["derin_toplama"] = derin.rapora(derin_plani, derin_notlari, None if arg.derin_yok else arg.ajan2_cikti)
    for (site, urun), d in sorted(derin_plani.items()):
        print(f"Derin toplama: {site} / {urun} için sınır {d['sinir']} ({d['son_toplama']})")
    tum_satirlar, ek_satirlar = [], []
    t0 = time.monotonic()
    try:
        katalog = neden.katalog()   # bizim fiyat ve boy (derin tetiği ve değişim nedeni için)
    except Exception as e:
        katalog = None
        rapor["degisim_nedeni"] = {"hata": f"ürün listesi okunamadı: {str(e).splitlines()[0][:200]}"}
    vitrin_disi = {}                 # ürün -> vitrinin (ilk 100) dışından gelen adresler
    rapor["derin_ayni_kosu"] = []

    # Ne olursa olsun o ana kadar okunanlar yazılır (28 Kasım: Ruj'daki zaman aşımı
    # ilk dört kategorinin verisini de kaybettirmişti).
    try:
        with sync_playwright() as p:
            tarayici = p.chromium.launch(headless=True)
            baglam = tarayici.new_context(locale="tr-TR")
            sayfa = baglam.new_page()

            for modul in SITELER:
                if sadece and not sadece & set(modul.KATEGORILER):
                    continue
                urunler = [u for u in modul.KATEGORILER if not sadece or u in sadece]
                # robots.txt yalnız 200 (kurallar okunur) ya da 404 (dosya yok, kural yok) ise
                # geçerlidir. 403/5xx gibi bir hata sayfası "kural yok, serbest" diye okunmaz;
                # o site hiç açılmaz (Sema'nın #126 incelemesi).
                try:
                    yanit = baglam.request.get(f"{modul.ALAN}/robots.txt")
                    robots_durum = yanit.status
                except Exception as e:
                    yanit, robots_durum = None, f"bağlantı hatası: {str(e).splitlines()[0][:120]}"
                rapor["site"][modul.SITE] = {"robots_okundu": ortak.simdi(), "robots_durum": robots_durum}
                if robots_durum not in (200, 404):
                    for urun in urunler:
                        rapor["basarisiz"].append({"site": modul.SITE, "urun": urun, "gerekce":
                                                   f"robots.txt okunamadı ({robots_durum}); site açılmadı"})
                    continue
                robots = ortak.Robots(yanit.text() if robots_durum == 200 else "")
                bekleyici = ortak.Bekleyici(robots.crawl_delay)
                rapor["site"][modul.SITE]["crawl_delay"] = robots.crawl_delay
                for i, urun in enumerate(urunler):
                    iz = []
                    sinir = derin_plani.get((modul.SITE, urun), {}).get("sinir", ortak.URUN_SINIRI)
                    try:
                        kat_adi, kartlar = modul.kategori_oku(sayfa, urun, robots, bekleyici, iz, sinir)
                    except ortak.SiteBirakildi as e:
                        rapor["basarisiz"].append({"site": modul.SITE, "urun": urun, "gerekce": f"site bırakıldı ({e})"})
                        for kalan in urunler[i + 1:]:
                            rapor["basarisiz"].append({"site": modul.SITE, "urun": kalan, "gerekce": f"denenmedi: site bırakıldı ({e})"})
                        rapor["kategori"][f"{modul.SITE}/{urun}"] = {"iz": iz}
                        break   # bu site bırakılır, sıradaki siteye geçilir
                    except Exception as e:
                        rapor["basarisiz"].append({"site": modul.SITE, "urun": urun, "gerekce": f"beklenmeyen hata: {str(e).splitlines()[0][:200]}"})
                        rapor["kategori"][f"{modul.SITE}/{urun}"] = {"iz": iz}
                        continue
                    if not kartlar:
                        rapor["basarisiz"].append({"site": modul.SITE, "urun": urun, "gerekce": (iz[-1] if iz else {}).get("sonuc", "ürün okunamadı")})
                        rapor["kategori"][f"{modul.SITE}/{urun}"] = {"iz": iz}
                        continue
                    # Baş isim kuralı kitaplarda uygulanmaz (dr.BAS_ISIM_KURALI): kitap adı türünü söylemez.
                    bas_isim = sozluk.get(tanim[urun]["kategori"]) if getattr(modul, "BAS_ISIM_KURALI", True) else None
                    satirlar, notlar = isle(urun, kat_adi, kartlar, tanim, liste_fiyatlari, rozetler, modul.SITE, modul, onceki, bas_isim)
                    # Aynı koşuda derin toplama: vitrin sınıra takıldı ve bizim boyumuzda az güvenilir rakip var.
                    birakildi = None
                    if katalog and urun in katalog and len(kartlar) >= sinir and sinir < derin.DERIN_SINIR:
                        guvenilir = neden.guvenilir_say(satirlar, urun, katalog)
                        if guvenilir < neden.AZ_RAKIP:
                            gecen = round(time.monotonic() - t0)
                            kayit = {"site": modul.SITE, "urun": urun, "vitrin_kart": len(kartlar),
                                     "guvenilir_once": guvenilir, "esik": neden.AZ_RAKIP, "gecen_sn": gecen}
                            if gecen > DERIN_ZAMAN_SINIRI:
                                kayit["sonuc"] = f"yapılmadı: koşu {gecen} sn sürmüştü (sınır {DERIN_ZAMAN_SINIRI} sn)"
                            else:
                                iz_derin = []
                                try:
                                    kat_adi2, kartlar2 = modul.kategori_oku(sayfa, urun, robots, bekleyici, iz_derin, derin.DERIN_SINIR)
                                except ortak.SiteBirakildi as e:
                                    kartlar2, birakildi = [], e
                                    kayit["sonuc"] = f"yapılmadı: site bırakıldı ({e}); vitrin sonucu kullanıldı"
                                except Exception as e:
                                    kartlar2 = []
                                    kayit["sonuc"] = f"yapılmadı: {str(e).splitlines()[0][:200]}; vitrin sonucu kullanıldı"
                                iz.extend(iz_derin)
                                if len(kartlar2) > len(kartlar):
                                    vitrin = {_kart_url(modul, k) for k in kartlar if k.get("url")}
                                    satirlar, notlar = isle(urun, kat_adi2, kartlar2, tanim, liste_fiyatlari, rozetler, modul.SITE, modul, onceki, bas_isim)
                                    kat_adi, kartlar, sinir = kat_adi2, kartlar2, derin.DERIN_SINIR
                                    vitrin_disi.setdefault(urun, set()).update(s["urun_url"] for s in satirlar if s["urun_url"] not in vitrin)
                                    kayit.update(sonuc="yapıldı", okunan_kart=len(kartlar2),
                                                 guvenilir_sonra=neden.guvenilir_say(satirlar, urun, katalog),
                                                 vitrin_disi_satir=len(vitrin_disi[urun]))
                                elif "sonuc" not in kayit:
                                    kayit["sonuc"] = f"yapılmadı: kategoride vitrinden fazla ürün yok ({len(kartlar2)} kart)"
                            rapor["derin_ayni_kosu"].append(kayit)
                            print(f"Aynı koşuda derin toplama: {modul.SITE} / {urun}: {kayit['sonuc']}")
                    tum_satirlar.extend(satirlar)
                    ek_satirlar.extend(notlar.pop("ek_bilgi", []))
                    rapor["kategori"][f"{modul.SITE}/{urun}"] = {"site_kategorisi": kat_adi, "sinir": sinir, "iz": iz, **notlar}
                    print(f"{modul.SITE} / {urun}: {len(kartlar)} kart, {len(satirlar)} satır")
                    if birakildi is not None:
                        for kalan in urunler[i + 1:]:
                            rapor["basarisiz"].append({"site": modul.SITE, "urun": kalan, "gerekce": f"denenmedi: site bırakıldı ({birakildi})"})
                        break
            tarayici.close()
    except Exception as e:
        rapor["basarisiz"].append({"urun": "-", "gerekce": f"çalışma yarıda kaldı: {str(e).splitlines()[0][:200]}"})

    rapor["bitis"] = ortak.simdi()
    # Her başarısız kategoriye neden ve öneri (Hilal, 6 Aralık: "hata" deyip geçilmesin).
    nedenleri_yaz(rapor)
    toplanan = {k.split("/", 1)[1] for k, v in rapor["kategori"].items() if "site_kategorisi" in v}
    onceki_satirlar = []
    if CIKTI.exists():
        import csv
        with open(CIKTI, encoding="utf-8", newline="") as f:
            onceki_satirlar = list(csv.DictReader(f))
    if sadece:
        # Kısmi toplama: diğer ürünlerin satırları tablodan olduğu gibi alınır. Toplanamayan
        # ürünün eski satırları silinmez: veri sessizce kaybolmasın, bayatsa tazelik kapısı yakalar.
        # Site bazında: başarısız sitenin eski satırları kalır (7 Aralık, IKEA + Bauhaus).
        ciftler = {tuple(reversed(k.split("/", 1))) for k, v in rapor["kategori"].items() if "site_kategorisi" in v}
        eski, bozuk = korunan_satirlar(onceki_satirlar, ciftler)
        if bozuk:
            rapor["atilan_bozuk_satirlar"] = bozuk
        rapor["korunan_satir"] = len(eski)
        tum_satirlar = eski + tum_satirlar
    ek, cok_islevli = cok_islevli_satirlar(tum_satirlar, tanim, liste_fiyatlari, sozluk["Kozmetik"])
    tum_satirlar += ek
    rapor["cok_islevli"] = cok_islevli
    taban, taban_kaynagi = kiyas_tabani()
    dusus, sicrama = onceki_ile_karsilastir(toplanan, tum_satirlar, taban, onceki_satirlar)
    rapor["onceki_karsilastirma"] = {"taban": taban_kaynagi, "urunler": dusus}
    if sicrama:
        rapor["supheli_fiyat_degisimi"] = sicrama
    tablo_yazildi = True
    try:
        # Değişim nedeni için karşılaştırma tabanı: yazılmadan önceki tablo (Hilal, 27 Aralık).
        neden.onceki_sakla(CIKTI, CIKTI.with_name(neden.ONCEKI.name))   # ana tablonun yanında
        ortak.tablo_yaz(tum_satirlar, CIKTI)
        # Ek bilgi yalnız tablo yazıldıysa güncellenir; tablodaki adreslerden fazlasını içermez.
        ciftler_ek = {tuple(reversed(k.split("/", 1))) for k, v in rapor["kategori"].items() if "site_kategorisi" in v}
        ek_yol = CIKTI.with_name(ek_bilgi.YOL.name)   # ana tablonun yanında
        ek = ek_bilgi.birlestir(ek_bilgi.oku(ek_yol), ek_satirlar, ciftler_ek, tum_satirlar)
        ek_bilgi.yaz(ek, ek_yol)
        rapor["ek_bilgi"] = {"dosya": ek_yol.name, "satir": len(ek)}
    except ortak.TabloBozuk as e:
        tablo_yazildi = False
        rapor["basarisiz"].append({"urun": "-", "gerekce": f"tablo yazılamadı: {e}; eski tablo yerinde bırakıldı",
                                   "neden": e.neden, **dict(zip(("aciklama", "oneri"), ortak.NEDENLER[e.neden]))})
    nedenler = []
    if tablo_yazildi and katalog:
        # Rapor toplamayı düşürmez: hata olursa yalnız not düşülür.
        try:
            nedenler = neden.hesapla(onceki_satirlar, tum_satirlar, toplanan, tanim, katalog, vitrin_disi)
            neden.yaz(nedenler, CIKTI.with_name(neden.CIKTI.name))
            rapor["degisim_nedeni"] = {"taban": neden.ONCEKI.name, "dosya": neden.CIKTI.name,
                                       "esikler": {"az_rakip": neden.AZ_RAKIP, "vitrin_ortak_orani": neden.VITRIN_ORTAK_ORANI,
                                                   "degisim": neden.DEGISIM_ESIGI},
                                       "urunler": nedenler}
        except Exception as e:
            nedenler = []
            rapor["degisim_nedeni"] = {"hata": f"değişim nedeni hesaplanamadı: {str(e).splitlines()[0][:200]}"}
    RAPOR_KLASORU.mkdir(parents=True, exist_ok=True)
    rapor_yolu = RAPOR_KLASORU / (baslangic.replace(":", "-") + ".json")
    rapor_yolu.write_text(json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Tablo: {CIKTI}\nRapor: {rapor_yolu}")
    for satir in neden.ozet_satirlari(nedenler):
        print(f"DEĞİŞİM NEDENİ: {satir}")
    for urun, d in dusus.items():
        if d["supheli"]:
            print(f"ŞÜPHELİ DÜŞÜŞ: {urun} {d['onceki']} → {d['simdi']} satır (taban: {taban_kaynagi})")
    if sicrama:
        print(f"Not: {len(sicrama)} üründe etiketsiz fiyat %50'den fazla değişti (rapor: supheli_fiyat_degisimi)")
    if rapor["basarisiz"]:
        print("BAŞARISIZ KATEGORİLER:")
        for b in rapor["basarisiz"]:
            print(f"  {b.get('site', '-')} / {b.get('urun')}: {b['aciklama']} Öneri: {b['oneri']}")
    if not tablo_yazildi:
        return 1
    if zarf is not None:
        yanit = red.yanit_raporu(zarf, arg.red, plan, tum_satirlar, rapor)
        return _red_yanit_yaz(yanit, baslangic, rapor_yolu)
    return 2 if rapor["basarisiz"] else 0


if __name__ == "__main__":
    sys.exit(main())
