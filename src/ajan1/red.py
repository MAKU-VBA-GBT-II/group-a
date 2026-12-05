"""Red zarfını okur, yeniden toplama planı çıkarır ve red yanıt raporunu yazar (#142).

Çekirdek, Ajan 2 ya da Ajan 3'ün `hedef_ajan: "ajan1"` red zarfını
`runs/<oturum>/tur-<n>-red-*.json` olarak arşivleyip Ajan 1'e iletir
(docs/cagri-sozlesmesi.md §3). Ajan 1:

1. zarftaki `sorunlu_alanlar`ı tablodaki satırlara ve ürünlere bağlar,
2. yalnız ilgili ürünleri yeniden toplar (dosyanın tamamını ilgilendiren bir sorunda hepsini),
3. ne yaptığını bir **red yanıt raporuna** yazar: hangi alanları ele aldı, ne değişti,
   neyi düzeltemedi ve sorun Ajan 1'de görünmüyorsa hangi ajana iletilmesi gerektiği.

Ajan 1 başka ajana doğrudan mesaj göndermez: yanıt raporunu dosyaya yazar, Çekirdek taşır
(Hilal'in önerisi, 5 Aralık: "toplasın ve hataları ilgili ajanlara rapor olarak göndersin").
"""
import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

SATIR = re.compile(r"^satir\[(\d+)\]\.(\w+)$")

# Yeniden toplanınca değişmesi beklenen, sayfadan okunan alanlar.
VERI_ALANLARI = {"cekilme_zamani", "liste_fiyati", "indirimli_fiyat", "ham_fiyat_metni", "fiyat_turu",
                 "para_birimi", "urun_url", "rakip_urun_adi", "bulma_yolu", "stok_durumu", "rozet"}
FIYAT_ALANLARI = {"liste_fiyati", "indirimli_fiyat", "ham_fiyat_metni"}
# Dosyanın tamamını ilgilendiren, yalnız tam toplamayla düzelen sorunlar.
DOSYA_ALANLARI = {"girdi", "ajan1_csv.md5", "ajan1_csv.yol"}


class GecersizZarf(ValueError):
    """Zarf okunamıyor ya da Ajan 1'e gönderilmiş bir red değil."""


def zarf_oku(yol):
    try:
        zarf = json.loads(Path(yol).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise GecersizZarf(f"red zarfı okunamadı: {e}") from e
    if not isinstance(zarf, dict) or zarf.get("durum") != "red":
        raise GecersizZarf("zarf bir red zarfı değil (durum != red)")
    if zarf.get("hedef_ajan") != "ajan1":
        raise GecersizZarf(f"zarf Ajan 1'e gönderilmemiş (hedef_ajan = {zarf.get('hedef_ajan')!r})")
    if not isinstance(zarf.get("sorunlu_alanlar"), list) or not zarf["sorunlu_alanlar"]:
        raise GecersizZarf("red zarfında sorunlu_alanlar boş")
    return zarf


def plan_cikar(zarf, satirlar, bilinen_urunler):
    """Sorunlu alanları ürünlere bağlar.

    satirlar: tablodaki satırlar (csv.DictReader sırası; satir[N] = CSV'nin N. satırı, başlık 1).
    Dönüş: {"tam": bool, "urunler": set, "alanlar": [...] (her alan için karar)}.
    """
    plan = {"tam": False, "urunler": set(), "alanlar": []}
    for alan in zarf["sorunlu_alanlar"]:
        kayit = {"alan": alan}
        m = SATIR.match(str(alan))
        if alan in DOSYA_ALANLARI:
            plan["tam"] = True
            kayit.update(karar="tam_toplama", neden="sorun tablonun tamamını ilgilendiriyor")
        elif m:
            no, ad = int(m.group(1)), m.group(2)
            if not 2 <= no < len(satirlar) + 2:
                kayit.update(karar="ele_alinamadi", neden=f"tabloda {no}. satır yok ({len(satirlar) + 1} satır)")
            else:
                satir = satirlar[no - 2]
                urun = satir["bizim_urun"]
                kayit.update(satir=no, urun=urun, urun_url=satir["urun_url"], eski=satir.get(ad, ""))
                if urun not in bilinen_urunler:
                    kayit.update(karar="ele_alinamadi", neden=f"{urun} Ajan 1'in topladığı ürünlerden değil")
                elif ad in VERI_ALANLARI:
                    plan["urunler"].add(urun)
                    kayit["karar"] = "yeniden_toplama"
                else:
                    plan["urunler"].add(urun)
                    kayit.update(karar="yeniden_toplama",
                                 neden=f"{ad} sayfadan okunan bir alan değil; yine de ürün yeniden toplandı")
        else:
            kayit.update(karar="ajan1_disi",
                         neden="alan Ajan 1 tablosuna ait değil; Ajan 1 bunu düzeltemez")
        plan["alanlar"].append(kayit)
    return plan


def _sayi(deger):
    try:
        return Decimal(str(deger).replace(",", ".")) if str(deger).strip() else None
    except InvalidOperation:
        return None


def kaynak_ajan(zarf, zarf_yolu):
    """Zarfı üreten ajan: zarfta yazıyorsa oradan, yoksa Çekirdeğin arşiv adından
    (`tur-<n>-red-<kaynak>-to-<hedef>.json`, cagri-sozlesmesi.md §3)."""
    if zarf.get("kaynak_ajan"):
        return zarf["kaynak_ajan"]
    m = re.search(r"red-(ajan\d)-to-", Path(zarf_yolu).name)
    return m.group(1) if m else "zarfı üreten ajan"


def yanit_raporu(zarf, zarf_yolu, plan, yeni_satirlar, toplama_raporu):
    """Yeniden toplamadan sonra her sorunlu alanın sonucunu yazar.

    yeni_satirlar: yeniden toplamadan sonraki tablo. toplama_raporu: calistir'ın raporu.
    """
    yeni_url = {(r["bizim_urun"], r["urun_url"]): r for r in yeni_satirlar}
    toplanan = {k.split("/", 1)[1] for k, v in toplama_raporu.get("kategori", {}).items()
                if "site_kategorisi" in v}
    basarisiz = {b.get("urun") for b in toplama_raporu.get("basarisiz", [])}
    sonuclar, iletilecek = [], set()
    kaynak = kaynak_ajan(zarf, zarf_yolu)
    for k in plan["alanlar"]:
        s = dict(k)
        if k["karar"] == "ajan1_disi":
            s["sonuc"] = "iletilmeli"
            s["oneri"] = "Çekirdek bu alanı zarfı üreten ajana geri iletmeli."
            iletilecek.add(kaynak)
        elif k["karar"] == "ele_alinamadi":
            s["sonuc"] = "ele_alinamadi"
        elif k["karar"] == "tam_toplama":
            s["sonuc"] = "duzeltildi" if not toplama_raporu.get("basarisiz") else "kismen"
        elif k["urun"] in basarisiz or k["urun"] not in toplanan:
            s["sonuc"] = "toplanamadi"
            s["neden"] = "ürün yeniden toplanamadı; ayrıntı toplama raporunda"
        else:
            ad = k["alan"].split(".", 1)[1]
            yeni = yeni_url.get((k["urun"], k["urun_url"]))
            if yeni is None:
                s["sonuc"] = "satir_cikti"
                s["neden"] = "ürün yeniden toplamada sayfada bulunamadı ya da elendi; satır tablodan çıktı"
            else:
                s["yeni"] = yeni.get(ad, "")
                if ad == "cekilme_zamani":
                    s["sonuc"] = "duzeltildi"
                elif ad in FIYAT_ALANLARI and _sayi(s["eski"]) is not None and _sayi(s["eski"]) == _sayi(s["yeni"]):
                    # Sayfa aynı fiyatı gösteriyor: veri Ajan 1'de değil, karşılaştırılan kayıtta farklı.
                    s["sonuc"] = "degismedi"
                    s["oneri"] = ("Yeniden toplanan fiyat tablodakiyle aynı. Sorun Ajan 1 verisinde "
                                  "görünmüyor; karşılaştırılan kayıt (ör. canlı kontrol) yenilenmeli.")
                    iletilecek.add(kaynak)
                else:
                    s["sonuc"] = "duzeltildi" if str(s["eski"]) != str(s["yeni"]) else "degismedi"
        sonuclar.append(s)
    say = {}
    for s in sonuclar:
        say[s["sonuc"]] = say.get(s["sonuc"], 0) + 1
    return {
        "tur": "red_yanit",
        "zarf": str(zarf_yolu),
        "kaynak_ajan": kaynak,
        "gelen_gerekce": zarf.get("gerekce", ""),
        "sorunlu_alan_sayisi": len(zarf["sorunlu_alanlar"]),
        "yeniden_toplanan_urunler": sorted(plan["urunler"]) if not plan["tam"] else "tamamı",
        "ozet": say,
        "iletilmesi_onerilen": sorted(iletilecek),
        "alanlar": sonuclar,
    }


def ozet_satiri(rapor):
    s = rapor["ozet"]
    parca = ", ".join(f"{k}: {v}" for k, v in sorted(s.items()))
    ek = f"; iletilmeli: {', '.join(rapor['iletilmesi_onerilen'])}" if rapor["iletilmesi_onerilen"] else ""
    return f"Red yanıtı — {rapor['sorunlu_alan_sayisi']} sorunlu alan ({parca}){ek}"
