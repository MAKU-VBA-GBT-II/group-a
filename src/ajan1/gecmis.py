"""Ajan 1 fiyat hafızası: her teslim edilen tablonun ürün × site özeti (12 Aralık, Hilal).

`data/ajan1-cikti.csv` her toplamada yeniden yazılır; geçmiş yalnız dağınık çalışma
raporlarında kalıyordu. Bu modül her başarılı teslimde ürün ve site başına tek satırlık bir
özeti `data/ajan1-fiyat-gecmisi.csv`'ye ekler. Birikince şu sorular cevaplanabilir:

- Rakip kampanyaya ne zaman girdi, ne zaman çıktı (kampanyalı satır payının değişimi)?
- Biz indirim yaptığımızda rakip hangi oranda indirimdeydi (bizim sipariş verimizle yan yana)?
- Rakibin normal fiyat düzeyi zamanla nasıl değişti (enflasyonla düzeltilerek: src/enflasyon.py)?

Karşılaştırma kuralı (Hilal, 12 Aralık): normal fiyat normal fiyatla, kampanya fiyatı kampanya
fiyatıyla kıyaslanır. Bu yüzden özet iki fiyatı ayrı tutar ve satırların süzülmesinde bant
rakibin normal (liste) fiyatına uygulanır: geçici bir kampanya ürünün türünü değiştirmez.

Kullanım:
    python -m src.ajan1.gecmis             # mevcut tabloyu geçmişe ekle (teslim bunu kendisi yapar)
    python -m src.ajan1.gecmis --git       # git geçmişindeki eski tabloları geriye dönük ekle
    python -m src.ajan1.gecmis --ozet      # ürün × site geçmişini yazdır
    python -m src.ajan1.gecmis --ozet --reel   # normal medyanı son açıklanan ayın TL'siyle de yazdır
"""
import csv
import hashlib
import io
import json
import statistics
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from . import ortak

TABLO = ortak.KOK / "data" / "ajan1-cikti.csv"
GECMIS = ortak.KOK / "data" / "ajan1-fiyat-gecmisi.csv"
RAPORLAR = ortak.KOK / "runs" / "ajan1"

ALANLAR = ["tarih", "bizim_urun", "rakip_site", "satir", "normal_medyan", "kampanyali_satir",
           "kampanyali_pay", "ort_indirim_orani", "kampanyali_medyan",
           "okunmayan_kampanya_etiketi", "tablo_md5", "kaynak"]

BANT_ALT, BANT_UST = 0.3, 3.0          # docs/eslesme-tanimlari.md kural 2, normal fiyata uygulanır


def _sayi(x):
    try:
        return float(x) if x not in (None, "") else None
    except ValueError:
        return None


def _iki(x):
    return "" if x is None else f"{x:.2f}"


def kullanilir_mi(satir, liste_fiyatimiz):
    """Satır özete girer mi? Ürünün kimliğine bakar, kampanyaya değil.

    Çoklu paket ve stokta olmayan ürün girmez. Bant, rakibin normal (liste) fiyatına uygulanır;
    tablodaki `fiyat bandı dışı` işareti kampanyalı fiyattan konmuş olabileceği için yeniden
    hesaplanır (Hilal: indirimli fiyat ana fiyatımızla kıyaslanmaz)."""
    if satir.get("elendi") in ("çoklu paket", "stok yok") or satir.get("stok_durumu") == "yok":
        return False
    liste = _sayi(satir.get("liste_fiyati"))
    if liste is None or liste_fiyatimiz is None:
        return False
    return BANT_ALT * liste_fiyatimiz <= liste <= BANT_UST * liste_fiyatimiz


def ozetle(satirlar, liste_fiyatlari, md5, kaynak, okunmayan=None):
    """Tablo satırlarından ürün × site özet satırları üretir."""
    gruplar = defaultdict(list)
    for s in satirlar:
        gruplar[(s.get("bizim_urun"), s.get("rakip_site"))].append(s)
    zamanlar = sorted(s["cekilme_zamani"] for s in satirlar if s.get("cekilme_zamani"))
    tarih = zamanlar[0] if zamanlar else ""
    okunmayan = okunmayan or {}
    cikti = []
    for (urun, site), grup in sorted(gruplar.items(), key=lambda x: (x[0][0] or "", x[0][1] or "")):
        bizim = liste_fiyatlari.get(urun, (None, None))[1]
        kullan = [s for s in grup if kullanilir_mi(s, bizim)]
        normal = [_sayi(s["liste_fiyati"]) for s in kullan]
        kampanyali = [(_sayi(s["liste_fiyati"]), _sayi(s["indirimli_fiyat"])) for s in kullan
                      if _sayi(s.get("indirimli_fiyat")) is not None]
        oranlar = [(l - i) / l for l, i in kampanyali if l]
        cikti.append({
            "tarih": tarih,
            "bizim_urun": urun,
            "rakip_site": site,
            "satir": len(kullan),
            "normal_medyan": _iki(statistics.median(normal)) if normal else "",
            "kampanyali_satir": len(kampanyali),
            "kampanyali_pay": _iki(len(kampanyali) / len(kullan)) if kullan else "",
            "ort_indirim_orani": _iki(statistics.mean(oranlar)) if oranlar else "",
            "kampanyali_medyan": _iki(statistics.median(i for _, i in kampanyali)) if kampanyali else "",
            "okunmayan_kampanya_etiketi": okunmayan.get(f"{site}/{urun}", ""),
            "tablo_md5": md5,
            "kaynak": kaynak,
        })
    return cikti


def okunmayan_etiketler(md5, klasor=RAPORLAR):
    """Aynı tabloyu teslim eden çalışma raporundaki tanınmayan fiyat etiketi sayıları.

    12 Aralık 18:56 tablosunda Gratis'in "Kampanya Fiyatı" kutusu henüz okunmuyordu; özette
    kampanyalı pay 0 görünse de bu sütun o anda kampanya olduğunu gösterir. Rapor yoksa {}."""
    klasor = Path(klasor)
    if not klasor.is_dir():
        return {}
    for yol in sorted(klasor.glob("*.json")):
        try:
            veri = json.loads(yol.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (veri.get("teslim") or {}).get("md5") != md5:
            continue
        return {k: len(v.get("bilinmeyen_fiyat_etiketi", [])) for k, v in veri.get("kategori", {}).items()
                if isinstance(v, dict) and v.get("bilinmeyen_fiyat_etiketi")}
    return {}


def kayitli_md5ler(yol=GECMIS):
    if not Path(yol).exists():
        return set()
    with open(yol, encoding="utf-8", newline="") as f:
        return {r["tablo_md5"] for r in csv.DictReader(f)}


def ekle(ozet_satirlari, yol=GECMIS):
    """Özet satırlarını geçmiş dosyasına ekler; aynı tablo (MD5) ikinci kez eklenmez.
    Dosya tarih sırasında tutulur. Eklenen satır sayısını döndürür."""
    yol = Path(yol)
    mevcut = []
    if yol.exists():
        with open(yol, encoding="utf-8", newline="") as f:
            mevcut = list(csv.DictReader(f))
    var = {r["tablo_md5"] for r in mevcut}
    yeni = [r for r in ozet_satirlari if r["tablo_md5"] not in var]
    if not yeni:
        return 0
    hepsi = sorted(mevcut + yeni, key=lambda r: (r["tarih"], r["bizim_urun"], r["rakip_site"]))
    yol.parent.mkdir(parents=True, exist_ok=True)
    with open(yol, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=ALANLAR, lineterminator="\n")
        w.writeheader()
        w.writerows(hepsi)
    return len(yeni)


def tablo_ozeti(icerik, kaynak, rapor_klasoru=RAPORLAR):
    """Tablonun ham baytlarından özet satırları (MD5 aynı baytlardan hesaplanır)."""
    md5 = hashlib.md5(icerik).hexdigest()
    satirlar = list(csv.DictReader(io.StringIO(icerik.decode("utf-8"))))
    return ozetle(satirlar, ortak.web_liste_fiyatlari(), md5, kaynak, okunmayan_etiketler(md5, rapor_klasoru))


def mevcut_tabloyu_ekle(tablo=TABLO, yol=GECMIS, kaynak="teslim"):
    return ekle(tablo_ozeti(Path(tablo).read_bytes(), kaynak), yol)


def git_gecmisinden_ekle(yol=GECMIS, tablo_yolu="data/ajan1-cikti.csv"):
    """Git geçmişindeki her tablo sürümünü (gerçekten toplanıp commit'lenmiş) geçmişe ekler."""
    git = lambda *a: subprocess.run(["git", *a], cwd=ortak.KOK, capture_output=True, check=True).stdout
    commitler = git("log", "--format=%H", "--", tablo_yolu).decode().split()
    eklenen = 0
    for c in reversed(commitler):
        try:
            icerik = git("show", f"{c}:{tablo_yolu}")
        except subprocess.CalledProcessError:
            continue
        eklenen += ekle(tablo_ozeti(icerik, f"git:{c[:7]}"), yol)
    return eklenen


def ozet_yazdir(yol=GECMIS, reel=False):
    if not Path(yol).exists():
        print("Fiyat geçmişi henüz yok.")
        return
    with open(yol, encoding="utf-8", newline="") as f:
        satirlar = list(csv.DictReader(f))
    gruplar = defaultdict(list)
    for r in satirlar:
        gruplar[(r["bizim_urun"], r["rakip_site"])].append(r)
    enf = None
    if reel:
        # Fiyat düzeyini zaman içinde kıyaslamak için (Hilal): src/enflasyon.py, TÜİK TÜFE
        from src.enflasyon import Enflasyon
        enf = Enflasyon()
        print(f"Normal medyanlar ayrıca {enf.son} fiyatlarıyla (TÜİK TÜFE) gösterilir.")
    for (urun, site), liste in sorted(gruplar.items()):
        print(f"{site} / {urun}")
        for r in liste:
            not_ = f"  (okunmayan kampanya etiketi: {r['okunmayan_kampanya_etiketi']})" \
                if r["okunmayan_kampanya_etiketi"] else ""
            if enf and _sayi(r["normal_medyan"]) is not None:
                tutar, ay = enf.bugunun_tl(_sayi(r["normal_medyan"]), r["tarih"])
                not_ = f"  [{ay} TL: {tutar:.2f}]" + not_
            pay = _sayi(r["kampanyali_pay"])
            oran = _sayi(r["ort_indirim_orani"])
            print(f"  {r['tarih'][:16]}  {r['satir']:>3} satır  normal medyan {r['normal_medyan'] or '-':>9} TL  "
                  f"kampanyada %{round(pay * 100) if pay is not None else '-'}  "
                  f"ort. indirim %{round(oran * 100) if oran is not None else '-'}{not_}")


def main(argv=None):
    import argparse
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Ajan 1 fiyat hafızası (data/ajan1-fiyat-gecmisi.csv)")
    p.add_argument("--git", action="store_true", help="git geçmişindeki eski tabloları geriye dönük ekle")
    p.add_argument("--ozet", action="store_true", help="geçmişi ürün × site olarak yazdır")
    p.add_argument("--reel", action="store_true", help="--ozet ile: normal medyanı enflasyonla düzeltilmiş de yazdır")
    arg = p.parse_args(argv)
    if arg.ozet:
        ozet_yazdir(reel=arg.reel)
        return 0
    if arg.git:
        n = git_gecmisinden_ekle()
        print(f"Git geçmişinden {n} özet satırı eklendi: {GECMIS.relative_to(ortak.KOK).as_posix()}")
        return 0
    n = mevcut_tabloyu_ekle()
    print(f"{n} özet satırı eklendi" if n else "Bu tablo geçmişte zaten var")
    return 0


if __name__ == "__main__":
    sys.exit(main())
