"""Ajan 1 teslim: tabloyu Ajan 2 ve Ajan 3'ün kapılarından geçirir (skills/ajan1-teslim).

Kullanım (repo kökünden):  python -m src.ajan1.teslim
Girdi: data/ajan1-cikti.csv ve runs/ajan1/ altındaki en son çalışma raporu.
Çıktı: ekrana özet; rapora "teslim" bölümü (MD5, sonuç, 72 saatin dolacağı zaman).
Kontrollerden biri düşerse dosya devredilmez ve çıkış kodu 1 olur.

Tazelik kapısı (ajan1-teslim §2): 24 saati geçen satırı olan ürünler bir kez yeniden
toplanır (python -m src.ajan1.calistir --urun ...) ve kontroller tekrarlanır. İkinci kez
de düşerse durulur; yeniden toplama ikinci kez denenmez (site kapalıysa sonsuz döngü olmasın).
Yeniden toplamayı kapatmak için: python -m src.ajan1.teslim --yeniden-toplama-yok
"""
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from . import ortak

CIKTI = ortak.KOK / "data" / "ajan1-cikti.csv"
KATALOG = ortak.KOK / "data" / "urun-listesi-web.csv"
RAPORLAR = ortak.KOK / "runs" / "ajan1"
TAZELIK = timedelta(hours=24)   # Ajan 1'in kendi eşiği (ajan1-teslim §2, 28 Kasım kararı)
AJAN23_SURESI = timedelta(hours=72)
GERCEK_ARAC = "playwright"


def ajan2_kapisi(yol, referans):
    """Ajan 2'nin kendi alma() fonksiyonu: iki kapının kuralları hiç ayrışmasın diye
    kopyalanmadan doğrudan çağrılır (ajan1-teslim §1)."""
    from src import ajan2_analiz
    try:
        satirlar, _ = ajan2_analiz.alma(str(yol), str(KATALOG), referans)
        return [], satirlar
    except ajan2_analiz.Red as red:
        return [f"Ajan 2: {red.gerekce}"] + [f"  {a}" for a in red.alanlar[:20]], None


def ajan3_kapisi(yol, satirlar):
    """Ajan 3'ün (PR #120) Ajan 1 tablosuna uyguladığı, Ajan 2'de olmayan kural:
    gerçek veride CSV repo içinde durmalı (MD5 yolu bu dosyaya göre doğrulanır)."""
    sorunlar = []
    if any(s.get("arac") != "sentetik-fixture" for s in satirlar):
        try:
            Path(yol).resolve().relative_to(ortak.KOK)
        except ValueError:
            sorunlar.append("Ajan 3: gerçek veride Ajan 1 CSV'si repo içinde olmalı")
    return sorunlar


def beklenen_urunler():
    """Ajan 1'in topladığı ürünler (site parçalarının kategori tabloları)."""
    from . import calistir
    return {u for modul in calistir.SITELER for u in modul.KATEGORILER}


def eksik_urunler(satirlar):
    """Tabloda hiç satırı olmayan ürünlerimiz (toplanamadı ya da hepsi elendi)."""
    return sorted(beklenen_urunler() - {s.get("bizim_urun") for s in satirlar})


def eksik_kaynaklar(satirlar):
    """Satırı olan ama sitelerinden biri tabloda hiç görünmeyen ürünler: [(ürün, site)].

    Birden çok siteden toplanan üründe (Masa Lambası: IKEA + Bauhaus) bir site sessizce düşerse
    satır sayısı yarıya inmeden düşüş kontrolü görmez; "eksik ürün" kuralının site karşılığı
    (7 Aralık). Hiç satırı olmayan ürün zaten eksik üründür, burada ayrıca sayılmaz."""
    from . import calistir
    var = {(s.get("bizim_urun"), s.get("rakip_site")) for s in satirlar}
    urunler = {u for u, _ in var}
    return sorted((u, m.SITE) for m in calistir.SITELER for u in m.KATEGORILER
                  if u in urunler and (u, m.SITE) not in var)


def basarisiz_gerekceleri(rapor_yolu):
    """Çalışma raporundaki başarısız kategoriler: ürün -> gerekçe."""
    if not rapor_yolu:
        return {}
    veri = json.loads(Path(rapor_yolu).read_text(encoding="utf-8"))
    # Neden ve öneri varsa gerekçeye eklenir: kullanıcı "ne oldu"yu değil "neden oldu, ne yapmalı"yı görür.
    gerekce = {b.get("urun"): b.get("gerekce", "") + (f" — {b['aciklama']} Öneri: {b['oneri']}"
                                                       if b.get("aciklama") else "")
               for b in veri.get("basarisiz", [])}
    for anahtar, k in veri.get("kategori", {}).items():
        urun = anahtar.split("/", 1)[-1]
        if urun not in gerekce and k.get("ad_ya_da_adres_yok"):
            gerekce[urun] = (f"{k['okunan_kart']} kartın {k['ad_ya_da_adres_yok']}'inde ad ya da adres "
                             "okunamadı; site sayfa yapısını değiştirmiş olabilir")
    return gerekce


def _zaman(satir):
    """cekilme_zamani okunamıyorsa ya da saat dilimi yoksa None (Ali, #154: bozuk tarihte
    kod çökmesin; teslim 'dustu' yazsın, sorunu Ajan 2 kapısı zaten adıyla bildirir)."""
    try:
        z = datetime.fromisoformat(satir.get("cekilme_zamani") or "")
    except (TypeError, ValueError):
        return None
    return z if z.tzinfo else None


def bayat_urunler(satirlar, referans):
    """24 saati geçen ya da çekilme zamanı okunamayan satırı olan ürünlerimiz (yeniden toplanacaklar)."""
    return sorted({s.get("bizim_urun") for s in satirlar
                   if (z := _zaman(s)) is None or referans - z > TAZELIK} - {None, ""})


def ajan1_kontrolleri(satirlar, referans):
    """Ajan 1'in kendi kuralları: gerçek araç ve 24 saatlik tazelik kapısı."""
    sorunlar = []
    for no, s in enumerate(satirlar, 2):
        if s.get("arac") != GERCEK_ARAC:
            sorunlar.append(f"satir[{no}].arac: '{s.get('arac')}' (beklenen {GERCEK_ARAC})")
        z = _zaman(s)
        if z is None:
            sorunlar.append(f"satir[{no}].cekilme_zamani: okunamadı ya da saat dilimi yok")
        elif referans - z > TAZELIK:
            sorunlar.append(f"satir[{no}].cekilme_zamani: 24 saatten eski, yeniden toplanmalı")
    # Aynı ürün aynı ürünümüzde iki kez olamaz; farklı ürünümüzde ancak çok işlevliyse (karar 8)
    gorulen = defaultdict(list)
    for no, s in enumerate(satirlar, 2):
        gorulen[s.get("urun_url")].append((no, s.get("bizim_urun")))
    for url, liste in gorulen.items():
        urunler = [u for _, u in liste]
        if len(urunler) != len(set(urunler)):
            sorunlar.append(f"tekrar: {url} aynı ürünümüzde birden çok satırda")
    return sorunlar, gorulen


def son_rapor():
    """En son toplama raporu. Red yanıt raporları (<zaman>-red-yanit.json) toplama raporu
    değildir; teslim bölümü onlara yazılmaz (Ali'nin #150 incelemesi, 1. bulgu)."""
    raporlar = sorted(r for r in RAPORLAR.glob("*.json") if not r.name.endswith("-red-yanit.json"))
    return raporlar[-1] if raporlar else None


def tablo_dususleri(satirlar, kabul=()):
    """Tablodaki ürün başına satır sayısını, teslimden son geçen toplamayla karşılaştırır.

    Ali'nin #154 incelemesi (P0): karşılaştırma son toplama raporundan okunursa, şüpheli
    ürün yeniden toplanırken site hata verdiğinde (ürün o raporda hiç toplanmadığı için)
    düşüş görünmez ve yarım tablo "geçti" olurdu. Bu yüzden teslim, raporu değil tablonun
    kendisini tabanla karşılaştırır. Dönüş: [(ürün, önceki, şimdi)], taban kaynağı.
    """
    from . import calistir
    taban, kaynak = calistir.kiyas_tabani(RAPORLAR)
    sayi = Counter(s.get("bizim_urun") for s in satirlar)
    dusus = [(u, once, sayi.get(u, 0)) for u, once in sorted(taban.items())
             if u not in kabul and once >= calistir.DUSUS_ALT_SINIRI
             and sayi.get(u, 0) < once * calistir.DUSUS_ORANI]
    return dusus, kaynak


def supheli_urunler(satirlar, kabul=()):
    return [u for u, _, _ in tablo_dususleri(satirlar, kabul)[0]]


def supheli_dususler(satirlar, kabul=(), gerekce=None):
    """Şüpheli düşüşler teslimi düşürür. Düşüş gerçekse (site o kategoride gerçekten daha az
    ürün satıyorsa) kullanıcı ürünü --dusus-kabul ile onaylar; onaylanan teslim bir sonraki
    karşılaştırmanın tabanı olur.

    Hilal'in önerisi (6 Aralık): iki hata birlikte tutulur. Ürün yeniden toplanırken de
    başarısız olduysa (ör. 403) o neden de mesaja eklenir; yalnız ilki yazılırsa kullanıcı
    "sayfa yapısı değişti" sanıp kodu düzeltmeye girişir, oysa yapması gereken beklemektir."""
    gerekce = gerekce or {}
    dusus, kaynak = tablo_dususleri(satirlar, kabul)
    sorunlar = []
    for u, once, simdi in dusus:
        if u in gerekce:
            neden = f"Yeniden toplama da başarısız: {gerekce[u]}"
        else:
            neden = "Site sayfa yapısını değiştirmiş ya da kategori yarım okunmuş olabilir."
        sorunlar.append(f"şüpheli düşüş: {u} {once} → {simdi} satır (taban {kaynak}). {neden} "
                        f"Düşüş gerçekse: python -m src.ajan1.teslim --dusus-kabul \"{u}\"")
    return sorunlar


def kontrol_et(referans, kabul=()):
    """Üç kapının kontrolleri: (sorunlar, satırlar, url -> ürünler)."""
    sorunlar, satirlar = ajan2_kapisi(CIKTI, referans)
    if satirlar is None:  # Ajan 2 kapısı dosyayı okuyamadıysa diğer kontroller için yine oku
        import csv
        with open(CIKTI, encoding="utf-8", newline="") as f:
            satirlar = list(csv.DictReader(f))
    sorunlar += ajan3_kapisi(CIKTI, satirlar)
    a1, gorulen = ajan1_kontrolleri(satirlar, referans)
    if not satirlar:
        sorunlar.append("tablo boş: hiç satır yok")
    # Hiç satırı olmayan ürün varsa dosya gönderilmez; sessizce eksik veri üretilmez
    # (ajan1-alma; Sema'nın #126 incelemesi, Hilal'in kararı: düşsün).
    gerekce = basarisiz_gerekceleri(son_rapor())
    sorunlar += supheli_dususler(satirlar, kabul, gerekce)
    for urun in eksik_urunler(satirlar):
        sorunlar.append(f"eksik ürün: {urun} ({gerekce.get(urun, 'hiç satır yok; hepsi elenmiş ya da kararsız olabilir')})")
    for urun, site in eksik_kaynaklar(satirlar):
        sorunlar.append(f"eksik kaynak: {site} / {urun} ({gerekce.get(urun, 'bu siteden hiç satır yok')})")
    return sorunlar + a1, satirlar, gorulen


def main(argv=None):
    import argparse
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Ajan 1 teslim kontrolü (skills/ajan1-teslim)")
    p.add_argument("--yeniden-toplama-yok", action="store_true",
                   help="Bayat satır varsa yeniden toplamadan dur (çevrimdışı deneme için)")
    p.add_argument("--dusus-kabul", action="append", default=[], metavar="ÜRÜN",
                   help="Bu üründeki satır düşüşü gerçek (site daha az ürün satıyor); şüpheli sayma")
    arg = p.parse_args(argv)
    referans = datetime.now(ortak.TR).replace(microsecond=0)
    if not CIKTI.exists():
        print(f"Tablo yok: {CIKTI}")
        return 1

    sorunlar, satirlar, gorulen = kontrol_et(referans, arg.dusus_kabul)
    # Şüpheli düşüş de bir kez yeniden toplanır: sayfa o an yarım yüklenmiş olabilir.
    yeniden = sorted(set(bayat_urunler(satirlar, referans)) | set(eksik_urunler(satirlar))
                     | {u for u, _ in eksik_kaynaklar(satirlar)}
                     | set(supheli_urunler(satirlar, arg.dusus_kabul)))
    yeniden_toplama = None
    if yeniden and not arg.yeniden_toplama_yok:
        # Tazelik kapısı: bayat ürünler bir kez yeniden toplanır, sonra kontroller tekrarlanır.
        print(f"24 saati geçen, hiç satırı olmayan ya da satır sayısı şüpheli düşen ürünler var; "
              f"bir kez yeniden toplanıyor: {', '.join(yeniden)}")
        from . import calistir
        cikis = calistir.main([x for u in yeniden for x in ("--urun", u)])
        yeniden_toplama = {"urunler": yeniden, "zaman": referans.isoformat(), "calistir_cikis": cikis}
        # İlk sorunla birlikte yeniden toplamanın kendi başarısızlıkları da saklanır (Hilal).
        basarisiz = {u: g for u, g in basarisiz_gerekceleri(son_rapor()).items() if u in yeniden}
        if basarisiz:
            yeniden_toplama["basarisiz"] = basarisiz
        referans = datetime.now(ortak.TR).replace(microsecond=0)
        sorunlar, satirlar, gorulen = kontrol_et(referans, arg.dusus_kabul)
        if cikis == 1:
            # Yeniden toplama hatayla bitti (ör. tablo yazılamadı); tablo eskisi gibi kaldı (Ali, #154).
            sorunlar.append("yeniden toplama hatayla bitti (çıkış kodu 1); ayrıntı son toplama raporunda")

    md5 = hashlib.md5(CIKTI.read_bytes()).hexdigest()
    en_eski = min((z for s in satirlar if (z := _zaman(s))), default=None)
    sure = lambda d: (en_eski + d).isoformat() if en_eski else None
    cok_islevli = {u: sorted({x for _, x in l}) for u, l in gorulen.items() if len({x for _, x in l}) > 1}
    ozet = {
        "zaman": referans.isoformat(),
        "sonuc": "gecti" if not sorunlar else "dustu",
        "dosya": CIKTI.relative_to(ortak.KOK).as_posix() if CIKTI.is_relative_to(ortak.KOK) else str(CIKTI),
        "md5": md5,
        "satir": len(satirlar),
        "tekil_urun": len(gorulen),           # karar 9: çift sayımı önlemek için
        "cok_islevli": cok_islevli,
        "elenmeyen_satir": sum(1 for s in satirlar if not s.get("elendi")),
        "urun_basina": dict(Counter(s.get("bizim_urun") for s in satirlar)),
        "en_eski_cekilme": en_eski.isoformat() if en_eski else None,
        "ajan1_tazelik_sonu": sure(TAZELIK),
        "ajan2_ajan3_72_saat_sonu": sure(AJAN23_SURESI),
        "eksik_urunler": eksik_urunler(satirlar),
        "eksik_kaynaklar": [f"{s} / {u}" for u, s in eksik_kaynaklar(satirlar)],
        "sorunlar": sorunlar,
    }
    if yeniden_toplama:
        ozet["yeniden_toplama"] = yeniden_toplama
    if arg.dusus_kabul:
        ozet["kabul_edilen_dusus"] = sorted(arg.dusus_kabul)

    rapor = son_rapor()
    if rapor:
        veri = json.loads(rapor.read_text(encoding="utf-8"))
        veri["teslim"] = ozet
        rapor.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")

    gecmise_eklenen = None
    if not sorunlar:
        # Fiyat hafızası (Hilal, 12 Aralık): teslimden geçen her tablonun ürün × site özeti
        # data/ajan1-fiyat-gecmisi.csv'ye eklenir. Yazılamazsa teslim düşmez, yalnız uyarılır.
        from . import gecmis
        try:
            gecmise_eklenen = gecmis.ekle(
                gecmis.tablo_ozeti(CIKTI.read_bytes(), "teslim", RAPORLAR),
                CIKTI.parent / gecmis.GECMIS.name)
        except (OSError, ValueError, KeyError) as hata:
            print(f"Uyarı: fiyat geçmişine yazılamadı ({hata})")

    print(f"Teslim kontrolü: {'GEÇTİ' if not sorunlar else 'DÜŞTÜ'}")
    print(f"  {ozet['satir']} satır, {ozet['tekil_urun']} tekil ürün, {ozet['elenmeyen_satir']} satır elenmedi")
    print(f"  MD5: {md5}")
    print(f"  En eski çekilme: {ozet['en_eski_cekilme']}")
    print(f"  Ajan 1 tazelik sınırı (24 sa): {ozet['ajan1_tazelik_sonu']}")
    print(f"  Ajan 2 ve Ajan 3 için 72 saat: {ozet['ajan2_ajan3_72_saat_sonu']}")
    if cok_islevli:
        print(f"  Çok işlevli ürün: {len(cok_islevli)}")
    if ozet["eksik_urunler"]:
        print(f"  EKSİK ÜRÜN: {', '.join(ozet['eksik_urunler'])}")
    for s in sorunlar[:30]:
        print("  -", s)
    if gecmise_eklenen:
        print(f"  Fiyat geçmişine {gecmise_eklenen} özet satırı eklendi (data/ajan1-fiyat-gecmisi.csv)")
    if rapor:
        print(f"Rapor güncellendi: {rapor}")
    return 0 if not sorunlar else 1


if __name__ == "__main__":
    sys.exit(main())
