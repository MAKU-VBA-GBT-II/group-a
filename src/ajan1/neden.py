"""Değişim nedeni raporu: ortanca neden değişti? (Hilal, 27 Aralık, #194)

#194'teki canlı koşuda Şampuan, Parfüm ve Güneş Kremi'nin ortancası geçen haftaya göre çok
yükseldi. İki taramada da bulunan ürünlerin hiçbirinin fiyatı değişmemişti; değişimin tamamı
Gratis'in ilk 100 ürününe (vitrin) giren ve çıkan ürünlerden geliyordu. Bu modül bunu her koşuda
ürün bazında ayırır:

- **Ortak ürünler** (iki koşuda da aynı `urun_url`): elma elmayla. Fiyatları değiştiyse piyasa
  fiyatı gerçekten değişmiştir.
- **Giren / çıkan ürünler:** vitrinin (ürün kümesinin) değişimi.
- **Kuralla çıkan:** önceki koşuda olup bugünkü eşleşme kurallarıyla elenen ürünler (ör. karar 13'ten
  sonra Wella Professionals). Vitrin değişimiyle karışmasın diye ayrı sayılır.

Karşılaştırma tabanı bir önceki koşunun tablosudur: her koşu tabloyu yazmadan önce mevcut tabloyu
`data/ajan1-cikti-onceki.csv` olarak saklar (Hilal'in seçimi, 27 Aralık). Ortanca Ajan 2'nin
kullandığı satırlardan hesaplanır: aynı eleme işlevi (`ajan2_analiz.eleme_gerekcesi`: elenmiş satır,
aynı boy #183, fiyat bandı, stok, KDV) kullanılır; böylece rapor Ajan 2'nin ortancasını açıklar.

Uyarılar (karar vermez, yalnız işaretler; eşikler yargıdır, ölçüme dayanmaz):
- **az rakip:** aynı boyda yüksek/orta güvenli rakip AZ_RAKIP'ten az. Birkaç uç ürün ortancayı
  tek başına belirleyebilir. Aynı eşik aynı koşuda derin toplamayı da tetikler (calistir.py).
- **vitrin değişti:** önceki koşudaki ürünlerin VITRIN_ORTAK_ORANI'ndan azı bugün de var.
- **düşük güven etkisi:** düşük güvenli satırlar çıkarılınca ortanca DEGISIM_ESIGI'nden fazla
  değişiyor. #194'te Wella bu uyarıyla, kelime kuralı olmadan da yakalanırdı.

Rapor yalnız insanlar içindir (çalışma raporu ve `data/ajan1-degisim-nedeni.csv`); Ajan 2 ve
Ajan 3'ün girdisi ve mesaj biçimi değişmez.
"""
import csv
import shutil
import statistics
from decimal import Decimal, InvalidOperation

from . import ortak

ONCEKI = ortak.KOK / "data" / "ajan1-cikti-onceki.csv"
CIKTI = ortak.KOK / "data" / "ajan1-degisim-nedeni.csv"
KATALOG = ortak.KOK / "data" / "urun-listesi-web.csv"

AZ_RAKIP = 10              # aynı boyda bundan az yüksek/orta güvenli rakip: "az rakip"
VITRIN_ORTAK_ORANI = 0.5   # önceki ürünlerin yarısından azı bugün de varsa: "vitrin değişti"
DEGISIM_ESIGI = 0.05       # %5'ten küçük ortanca farkı "aynı düzey" sayılır (calistir.DEGISIM_ESIGI)
ORNEK_AD = 5               # giren/çıkan ürünlerden rapora yazılan örnek ad sayısı

ALANLAR = ["urun", "boy", "onceki_n", "simdi_n", "onceki_ortanca", "simdi_ortanca", "degisim_yuzde",
           "ortak_n", "ortak_fiyati_degisen", "ortak_onceki_ortanca", "ortak_simdi_ortanca",
           "giren_n", "giren_ortanca", "cikan_n", "cikan_ortanca", "kuralla_cikan_n",
           "guvenilir_n", "dusuk_guven_n", "dusuksuz_ortanca", "vitrin_disi_n", "vitrin_ortanca",
           "uyarilar", "sonuc"]


def _ajan2():
    # Ajan 2'nin eleme kuralları burada yeniden yazılmaz; Ajan 2 değişirse rapor da onu izler.
    from .. import ajan2_analiz
    return ajan2_analiz


def katalog(yol=KATALOG):
    """Ürün -> (bizim liste fiyatı, bizim boy ya da None)."""
    a2 = _ajan2()
    with open(yol, encoding="utf-8", newline="") as f:
        return {r["urun"]: (Decimal(r["liste_fiyati"]), a2.boy_ayristir(r.get("birim_miktar")))
                for r in csv.DictReader(f)}


def gecerli_satirlar(satirlar, urun, kat):
    """Ajan 2'nin ortancaya aldığı satırlar (bozuk fiyatlı satır sayılmaz)."""
    if urun not in kat:
        return []
    fiyat, boy = kat[urun]
    a2, sonuc = _ajan2(), []
    for s in satirlar:
        if s.get("bizim_urun") != urun:
            continue
        try:
            if a2.eleme_gerekcesi(s, fiyat, boy) is None:
                sonuc.append(s)
        except (KeyError, InvalidOperation, ValueError, TypeError):
            continue
    return sonuc


def guvenilir_say(satirlar, urun, kat):
    """Aynı boyda yüksek/orta güvenli rakip sayısı (derin toplama tetiği için)."""
    return len({s["urun_url"] for s in gecerli_satirlar(satirlar, urun, kat) if s.get("eslesme_guveni") != "dusuk"})


def _ortanca(satirlar):
    fiyatlar = [float(s["liste_fiyati"]) for s in satirlar]
    return round(statistics.median(fiyatlar), 2) if fiyatlar else None


def _tl(x):
    return "-" if x is None else f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".").replace(",00", "")


def _fark(a, b):
    return None if not a or b is None else (b - a) / a


def urun_nedeni(urun, onceki, simdi, kat, tanim=None, vitrin_disi=frozenset()):
    """Bir ürün için ayrıştırma. onceki/simdi: tablo satırları (bütün ürünler olabilir)."""
    fiyat, boy = kat[urun]
    o = {s["urun_url"]: s for s in gecerli_satirlar(onceki, urun, kat)}
    n = {s["urun_url"]: s for s in gecerli_satirlar(simdi, urun, kat)}
    # Önceki koşuda olup bugünkü kurallarla hariç kalan ürünler vitrin değişimi sayılmaz.
    kuralla = set()
    if tanim and urun in tanim:
        kuralla = {u for u, s in o.items() if u not in n and ortak.eslestir(s["rakip_urun_adi"], tanim[urun])[0] == "haric"}
    ortak_url = o.keys() & n.keys()
    giren = n.keys() - o.keys()
    cikan = o.keys() - n.keys() - kuralla
    degisen = [u for u in ortak_url if o[u]["liste_fiyati"] != n[u]["liste_fiyati"]]
    dusuk = [s for s in n.values() if s.get("eslesme_guveni") == "dusuk"]
    guvenilir = [s for s in n.values() if s.get("eslesme_guveni") != "dusuk"]
    vitrin = [s for u, s in n.items() if u not in vitrin_disi]

    d = {
        "urun": urun, "boy": a2_boy(boy),
        "onceki_n": len(o), "simdi_n": len(n),
        "onceki_ortanca": _ortanca(o.values()), "simdi_ortanca": _ortanca(n.values()),
        "ortak_n": len(ortak_url), "ortak_fiyati_degisen": len(degisen),
        "ortak_onceki_ortanca": _ortanca([o[u] for u in ortak_url]),
        "ortak_simdi_ortanca": _ortanca([n[u] for u in ortak_url]),
        "giren_n": len(giren), "giren_ortanca": _ortanca([n[u] for u in giren]),
        "cikan_n": len(cikan), "cikan_ortanca": _ortanca([o[u] for u in cikan]),
        "kuralla_cikan_n": len(kuralla),
        "guvenilir_n": len(guvenilir), "dusuk_guven_n": len(dusuk),
        "dusuksuz_ortanca": _ortanca(guvenilir),
        "vitrin_disi_n": len(n) - len(vitrin), "vitrin_ortanca": _ortanca(vitrin),
    }
    oran = _fark(d["onceki_ortanca"], d["simdi_ortanca"])
    d["degisim_yuzde"] = None if oran is None else round(oran * 100, 1)

    uyarilar = []
    if len(guvenilir) < AZ_RAKIP:
        uyarilar.append(f"az rakip ({len(guvenilir)} yüksek/orta güvenli, eşik {AZ_RAKIP})")
    if o and len(ortak_url) < VITRIN_ORTAK_ORANI * len(o):
        uyarilar.append(f"vitrin değişti (önceki {len(o)} üründen bugün de olan: {len(ortak_url)})")
    df = _fark(d["simdi_ortanca"], d["dusuksuz_ortanca"])
    if dusuk and df is not None and abs(df) > DEGISIM_ESIGI:
        uyarilar.append(f"düşük güven etkisi ({len(dusuk)} düşük güvenli satır çıkınca ortanca "
                        f"{_tl(d['simdi_ortanca'])} → {_tl(d['dusuksuz_ortanca'])} TL)")
    d["uyarilar"] = uyarilar
    d["sonuc"] = _sonuc(d, oran)
    d["giren_ornek"] = [n[u]["rakip_urun_adi"] for u in sorted(giren, key=lambda u: -float(n[u]["liste_fiyati"]))[:ORNEK_AD]]
    d["cikan_ornek"] = [o[u]["rakip_urun_adi"] for u in sorted(cikan, key=lambda u: -float(o[u]["liste_fiyati"]))[:ORNEK_AD]]
    d["kuralla_cikan_ornek"] = [o[u]["rakip_urun_adi"] for u in sorted(kuralla)][:ORNEK_AD]
    return d


def a2_boy(boy):
    return _ajan2().boy_metni(boy) if boy else "tümü"


def _sonuc(d, oran):
    """Tek cümlelik açıklama; hüküm vermez, kaynağı söyler."""
    if not d["onceki_n"]:
        return "Önceki koşuda bu ürünün geçerli satırı yok; karşılaştırılamadı."
    if not d["simdi_n"]:
        return "Bu koşuda geçerli satır yok; karşılaştırılamadı."
    bas = f"Ortanca {_tl(d['onceki_ortanca'])} → {_tl(d['simdi_ortanca'])} TL"
    if abs(oran) < DEGISIM_ESIGI:
        return bas + " (aynı düzey)."
    yuzde = f"{abs(d['degisim_yuzde']):.1f}".replace(".", ",")
    bas += f" ({'+' if oran > 0 else '-'}%{yuzde})."
    ortak_oran = _fark(d["ortak_onceki_ortanca"], d["ortak_simdi_ortanca"])
    kume = []
    if d["giren_n"]:
        kume.append(f"giren {d['giren_n']} ürün (ortanca {_tl(d['giren_ortanca'])} TL)")
    if d["cikan_n"]:
        kume.append(f"çıkan {d['cikan_n']} ürün (ortanca {_tl(d['cikan_ortanca'])} TL)")
    if d["kuralla_cikan_n"]:
        kume.append(f"bugünkü kurallarla elenen {d['kuralla_cikan_n']} ürün")
    kume_metni = ", ".join(kume)
    if not d["ortak_n"]:
        return f"{bas} İki koşuda ortak ürün yok; ürün kümesi tamamen değişti: {kume_metni}."
    ortak_metni = (f"İki koşuda ortak {d['ortak_n']} üründe fiyatı değişen: {d['ortak_fiyati_degisen']} "
                   f"(ortak ortanca {_tl(d['ortak_onceki_ortanca'])} → {_tl(d['ortak_simdi_ortanca'])} TL)")
    if ortak_oran is None or abs(ortak_oran) < DEGISIM_ESIGI:
        if not d["giren_n"] and not d["cikan_n"] and d["kuralla_cikan_n"]:
            return f"{bas} {ortak_metni}; değişim fiyattan değil eşleşme kuralı değişikliğinden: {kume_metni}."
        return f"{bas} {ortak_metni}; değişim fiyattan değil ürün kümesinden: {kume_metni}." if kume else f"{bas} {ortak_metni}."
    if kume:
        return f"{bas} {ortak_metni}; değişimin bir kısmı fiyattan, bir kısmı ürün kümesinden: {kume_metni}."
    return f"{bas} {ortak_metni}; değişim fiyattan."


def hesapla(onceki, simdi, urunler, tanim=None, kat=None, vitrin_disi=None):
    """Toplanan ürünler için ayrıştırma listesi. Boy tanımı olmayan ürünler bütün rakiplerle."""
    kat = kat if kat is not None else katalog()
    vitrin_disi = vitrin_disi or {}
    return [urun_nedeni(u, onceki, simdi, kat, tanim, frozenset(vitrin_disi.get(u, ())))
            for u in sorted(urunler) if u in kat]


def onceki_sakla(tablo, yol=ONCEKI):
    """Tablo yazılmadan önce mevcut tabloyu karşılaştırma tabanı olarak saklar."""
    if tablo.exists():
        yol.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tablo, yol)
        return True
    return False


def yaz(nedenler, yol=CIKTI):
    yol.parent.mkdir(parents=True, exist_ok=True)
    with open(yol, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=ALANLAR, extrasaction="ignore")
        w.writeheader()
        for d in nedenler:
            w.writerow({**d, "uyarilar": "; ".join(d["uyarilar"]),
                        **{k: ("" if d[k] is None else d[k]) for k in ALANLAR if k not in ("uyarilar",)}})


def ozet_satirlari(nedenler):
    """Konsol için: yalnız uyarısı ya da ortanca değişimi olan ürünler."""
    for d in nedenler:
        if d["uyarilar"] or (d["degisim_yuzde"] is not None and abs(d["degisim_yuzde"]) >= DEGISIM_ESIGI * 100):
            ek = f" UYARI: {'; '.join(d['uyarilar'])}" if d["uyarilar"] else ""
            yield f"{d['urun']} ({d['boy']}): {d['sonuc']}{ek}"


def main(argv=None):
    """Elle: python -m src.ajan1.neden [ONCEKI_CSV] [SIMDI_CSV] (varsayılan: onceki ve güncel tablo)."""
    import sys
    argv = sys.argv[1:] if argv is None else argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    once_yol = argv[0] if len(argv) > 0 else ONCEKI
    simdi_yol = argv[1] if len(argv) > 1 else ortak.KOK / "data" / "ajan1-cikti.csv"
    oku = lambda y: list(csv.DictReader(open(y, encoding="utf-8", newline="")))
    onceki, simdi = oku(once_yol), oku(simdi_yol)
    urunler = {s["bizim_urun"] for s in simdi} | {s["bizim_urun"] for s in onceki}
    nedenler = hesapla(onceki, simdi, urunler, ortak.eslesme_tanimlari())
    for satir in ozet_satirlari(nedenler):
        print(satir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
