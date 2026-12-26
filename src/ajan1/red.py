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
import statistics
from decimal import Decimal, InvalidOperation
from pathlib import Path

from . import ortak

# satir[N].alan ya da yalnız satir[N]: Ajan 2, sütun sayısı tutmayan satırı alan adı olmadan
# gönderir (ajan2_analiz._satir_sorunlari: "sütun sayısı tutmuyor; alan alan bakılamaz").
SATIR = re.compile(r"^satir\[(\d+)\](?:\.(\w+))?$")
ADRES = re.compile(r"https://www\.[a-z.]+/[^\s,\"]+")
URUN_NO = re.compile(r"(?:-(?:p-)?|urunno=)(\d{5,})/?$")   # Gratis ...-p-10019034, IKEA ...-80499199, D&R .../urunno=0002231787001
FIYAT_IPUCU = re.compile(r"^\d+(?:[.,]\d{1,2})?$")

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


def plan_cikar(zarf, satirlar, bilinen_urunler, tanimlar=None, site_urunleri=None):
    """Sorunlu alanları ürünlere bağlar.

    satirlar: tablodaki satırlar (csv.DictReader sırası; satir[N] = CSV'nin N. satırı, başlık 1).
    tanimlar: docs/eslesme-tanimlari.md (bozuk satırın ürününü adresinden bulmak için).
    site_urunleri: site alan adı -> o siteden toplanan ürünlerimiz (ör. IKEA -> Masa Lambası).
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
            elif ad is None:
                _bozuk_satir(kayit, no, satirlar, bilinen_urunler, tanimlar or {}, site_urunleri or {}, plan)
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


def bozuk_mu(satir):
    """csv.DictReader'ın sütun sayısı tutmayan satırı: fazla değerler None anahtarında,
    eksik sütunlar None değerinde (Ajan 2'nin aynı kontrolü)."""
    return None in satir or any(v is None for v in satir.values())


def _degerler(satir):
    for k, v in satir.items():
        if isinstance(v, list):
            yield from v
        elif v is not None:
            yield v


def _katla(metin):
    """Türkçe harfleri adres yazımına indirger: adresler 'sampuan', tanımlar 'şampuan' yazar."""
    tablo = str.maketrans("şŞıİğĞüÜöÖçÇ", "ssiigguuoocc")
    return " " + re.sub(r"[^a-z0-9]+", " ", metin.translate(tablo).lower()).strip() + " "


def _adresten_ad(adres):
    son = adres.rstrip("/").rsplit("/", 1)[-1]
    return URUN_NO.sub("", son).replace("-", " ")


def _adresten_urunler(adres, tanimlar, bilinen):
    """Adresteki ürün adını eşleşme tanımlarının dahil/hariç ifadeleriyle karşılaştırır."""
    ad = _katla(_adresten_ad(adres))
    bulunan = set()
    for urun in bilinen:
        t = tanimlar.get(urun)
        if not t:
            continue
        if any(_katla(h) in ad for h in t.get("haric", [])):
            continue
        if any(_katla(d) in ad for d in t.get("dahil", [])):
            bulunan.add(urun)
    return bulunan


def _fiyat_ipucu(satir, satirlar, bilinen):
    """Hilal'in önerisi (6 Aralık): bozuk satırdaki fiyat hangi ürünlerimizin fiyat aralığına
    düşüyor? Yalnız rapora yazılır; karar adresle verilir, çünkü aralıklar örtüşür ve bozuk
    satırda fiyat da kaymış olabilir."""
    araliklar = {}
    for r in satirlar:
        if bozuk_mu(r) or r.get("bizim_urun") not in bilinen:
            continue
        f = _sayi(r.get("indirimli_fiyat") or r.get("liste_fiyati"))
        if f is not None:
            araliklar.setdefault(r["bizim_urun"], []).append(f)
    fiyatlar = [_sayi(v) for v in _degerler(satir) if FIYAT_IPUCU.match(str(v).strip())]
    fiyatlar = [f for f in fiyatlar if f]
    if not fiyatlar:
        return None
    f = max(fiyatlar)
    uyan = sorted(u for u, l in araliklar.items() if min(l) <= f <= max(l))
    medyan = {u: float(statistics.median(l)) for u, l in araliklar.items() if u in uyan}
    return {"fiyat": float(f), "araligina_dusen_urunler": uyan, "medyanlar": medyan,
            "not": "yalnız ipucu; aralıklar örtüşür, karar adresten verilir"}


def _bozuk_satir(kayit, no, satirlar, bilinen, tanimlar, site_urunleri, plan):
    """Sütun sayısı tutmayan satır (Ali'nin #150 incelemesi, 2. bulgu; C kuralı).

    Sütunlar kaymış olabileceği için bizim_urun sütununa güvenilmez. Sıra:
    1. satırdaki ürün adresinin numarası, tablonun sağlam satırlarında aranır;
    2. bulunamazsa adresin sitesi tek ürünümüze aitse o ürün (IKEA → Masa Lambası);
    3. o da olmazsa adresteki ürün adı eşleşme tanımlarıyla karşılaştırılır;
    4. hiçbiri sonuç vermezse ya da adres yoksa her şey yeniden toplanır.
    Fiyat aralığı yalnız ipucu olarak rapora yazılır.
    """
    satir = satirlar[no - 2]
    kayit.update(satir=no, bozuk=True)
    ipucu = _fiyat_ipucu(satir, satirlar, bilinen)
    if ipucu:
        kayit["fiyat_ipucu"] = ipucu
    adres = next((m.group(0) for v in _degerler(satir) for m in [ADRES.search(str(v))] if m), None)
    urunler, yol = set(), None
    if adres:
        kayit["urun_url"] = adres.split("?")[0]
        no_ = URUN_NO.search(kayit["urun_url"])
        if no_:
            urunler = {r["bizim_urun"] for r in satirlar
                       if not bozuk_mu(r) and r.get("bizim_urun") in bilinen
                       and (URUN_NO.search(r.get("urun_url", "")) or [None, None])[1] == no_.group(1)}
            yol = "ürün numarası tablonun sağlam satırlarında bulundu"
        if not urunler:
            alan = re.match(r"https://(?:www\.)?([^/]+)", adres).group(1)
            tek = next((u for a, u in site_urunleri.items() if alan.endswith(a) and len(u) == 1), None)
            if tek:
                urunler, yol = set(tek), "site yalnız bu ürünümüz için taranıyor"
        if not urunler:
            urunler, yol = _adresten_urunler(adres, tanimlar, bilinen), "adresteki ürün adı eşleşme tanımlarına uydu"
    if urunler:
        plan["urunler"] |= urunler
        kayit.update(karar="yeniden_toplama", urun=sorted(urunler)[0] if len(urunler) == 1 else sorted(urunler),
                     neden=f"sütun sayısı tutmuyor; ürün {yol}")
    else:
        plan["tam"] = True
        kayit.update(karar="tam_toplama",
                     neden="sütun sayısı tutmuyor ve satırın hangi ürüne ait olduğu adresinden bulunamadı; "
                           "hepsi yeniden toplanır")


def _sayi(deger):
    """Tablodaki '239.50' de, ham metindeki '239,00 TL' ya da '₺1.299,90' da okunur
    (Ali'nin #150 incelemesi, 3. bulgu)."""
    metin = str(deger or "").strip()
    if not metin:
        return None
    if re.fullmatch(r"\d+(?:\.\d+)?", metin):
        return Decimal(metin)
    sayi = ortak.fiyat_oku(metin)
    try:
        return Decimal(str(sayi)).quantize(Decimal("0.01")) if sayi is not None else None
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
    yeni_url = {(r["bizim_urun"], r["urun_url"]): r for r in yeni_satirlar if not bozuk_mu(r)}
    toplanan = {k.split("/", 1)[1] for k, v in toplama_raporu.get("kategori", {}).items()
                if "site_kategorisi" in v}
    basarisiz = {b.get("urun"): b for b in toplama_raporu.get("basarisiz", [])}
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
        elif any(u in basarisiz or u not in toplanan for u in _liste(k["urun"])):
            s["sonuc"] = "toplanamadi"
            b = next((basarisiz[u] for u in _liste(k["urun"]) if u in basarisiz), {})
            # Neden ve öneri (hata_nedeni) zarfı üreten ajana da gider: sorun sitede mi, Ajan 1'de mi?
            s["neden"] = b.get("aciklama") or "ürün yeniden toplanamadı; ayrıntı toplama raporunda"
            if b.get("oneri"):
                s["oneri"] = b["oneri"]
        elif k.get("bozuk"):
            # Ürün yeniden toplandı, bozuk satır tablodan atıldı; ürün sayfadaysa satırı yeniden yazıldı.
            yeni = [yeni_url.get((u, k.get("urun_url"))) for u in _liste(k["urun"])]
            s["sonuc"] = "duzeltildi" if any(yeni) else "satir_cikti"
            if not any(yeni):
                s["neden"] = "bozuk satır atıldı; ürün yeniden toplamada sayfada bulunamadı ya da elendi"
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


def _liste(urun):
    return urun if isinstance(urun, list) else [urun]


def ozet_satiri(rapor):
    s = rapor["ozet"]
    parca = ", ".join(f"{k}: {v}" for k, v in sorted(s.items()))
    ek = f"; iletilmeli: {', '.join(rapor['iletilmesi_onerilen'])}" if rapor["iletilmesi_onerilen"] else ""
    return f"Red yanıtı — {rapor['sorunlu_alan_sayisi']} sorunlu alan ({parca}){ek}"
