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
    if any(s["arac"] != "sentetik-fixture" for s in satirlar):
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
    return sorted(beklenen_urunler() - {s["bizim_urun"] for s in satirlar})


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


def bayat_urunler(satirlar, referans):
    """24 saati geçen satırı olan ürünlerimiz (yeniden toplanacaklar)."""
    return sorted({s["bizim_urun"] for s in satirlar
                   if referans - datetime.fromisoformat(s["cekilme_zamani"]) > TAZELIK})


def ajan1_kontrolleri(satirlar, referans):
    """Ajan 1'in kendi kuralları: gerçek araç ve 24 saatlik tazelik kapısı."""
    sorunlar = []
    for no, s in enumerate(satirlar, 2):
        if s["arac"] != GERCEK_ARAC:
            sorunlar.append(f"satir[{no}].arac: '{s['arac']}' (beklenen {GERCEK_ARAC})")
        if referans - datetime.fromisoformat(s["cekilme_zamani"]) > TAZELIK:
            sorunlar.append(f"satir[{no}].cekilme_zamani: 24 saatten eski, yeniden toplanmalı")
    # Aynı ürün aynı ürünümüzde iki kez olamaz; farklı ürünümüzde ancak çok işlevliyse (karar 8)
    gorulen = defaultdict(list)
    for no, s in enumerate(satirlar, 2):
        gorulen[s["urun_url"]].append((no, s["bizim_urun"]))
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


def supheli_urunler(rapor_yolu, kabul=()):
    if not rapor_yolu:
        return []
    veri = json.loads(Path(rapor_yolu).read_text(encoding="utf-8")).get("onceki_karsilastirma", {})
    return sorted(u for u, d in veri.get("urunler", {}).items() if d.get("supheli") and u not in kabul)


def supheli_dususler(rapor_yolu, kabul=()):
    """Toplama raporundaki şüpheli düşüşler (calistir.onceki_ile_karsilastir): teslimi düşürür.

    Düşüş gerçekse (site o kategoride gerçekten daha az ürün satıyorsa) kullanıcı ürünü
    --dusus-kabul ile onaylar; onaylanan teslim bir sonraki karşılaştırmanın tabanı olur."""
    if not rapor_yolu:
        return []
    veri = json.loads(Path(rapor_yolu).read_text(encoding="utf-8")).get("onceki_karsilastirma", {})
    sorunlar = []
    for urun, d in veri.get("urunler", {}).items():
        if d.get("supheli") and urun not in kabul:
            sorunlar.append(f"şüpheli düşüş: {urun} {d['onceki']} → {d['simdi']} satır (taban {veri.get('taban')}); "
                            "site sayfa yapısını değiştirmiş ya da kategori yarım okunmuş olabilir. Düşüş gerçekse: "
                            f"python -m src.ajan1.teslim --dusus-kabul \"{urun}\"")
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
    sorunlar += supheli_dususler(son_rapor(), kabul)
    gerekce = basarisiz_gerekceleri(son_rapor())
    for urun in eksik_urunler(satirlar):
        sorunlar.append(f"eksik ürün: {urun} ({gerekce.get(urun, 'hiç satır yok; hepsi elenmiş ya da kararsız olabilir')})")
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
                     | set(supheli_urunler(son_rapor(), arg.dusus_kabul)))
    yeniden_toplama = None
    if yeniden and not arg.yeniden_toplama_yok:
        # Tazelik kapısı: bayat ürünler bir kez yeniden toplanır, sonra kontroller tekrarlanır.
        print(f"24 saati geçen, hiç satırı olmayan ya da satır sayısı şüpheli düşen ürünler var; "
              f"bir kez yeniden toplanıyor: {', '.join(yeniden)}")
        from . import calistir
        cikis = calistir.main([x for u in yeniden for x in ("--urun", u)])
        yeniden_toplama = {"urunler": yeniden, "zaman": referans.isoformat(), "calistir_cikis": cikis}
        referans = datetime.now(ortak.TR).replace(microsecond=0)
        sorunlar, satirlar, gorulen = kontrol_et(referans, arg.dusus_kabul)

    md5 = hashlib.md5(CIKTI.read_bytes()).hexdigest()
    en_eski = min((datetime.fromisoformat(s["cekilme_zamani"]) for s in satirlar), default=None)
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
        "elenmeyen_satir": sum(1 for s in satirlar if not s["elendi"]),
        "urun_basina": dict(Counter(s["bizim_urun"] for s in satirlar)),
        "en_eski_cekilme": en_eski.isoformat() if en_eski else None,
        "ajan1_tazelik_sonu": sure(TAZELIK),
        "ajan2_ajan3_72_saat_sonu": sure(AJAN23_SURESI),
        "eksik_urunler": eksik_urunler(satirlar),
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
    if rapor:
        print(f"Rapor güncellendi: {rapor}")
    return 0 if not sorunlar else 1


if __name__ == "__main__":
    sys.exit(main())
