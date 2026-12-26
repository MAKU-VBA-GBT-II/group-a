"""Derin toplama planı: Ajan 2'nin "veri yetersiz" dediği ürünlerde 100 sınırını aşmak (Hilal, 26 Aralık).

Kural 3'e göre kategori başına en fazla 100 ürün okunur (ajan1-alma). Gratis'te Şampuan, Parfüm,
Güneş Kremi ve Ruj kategorileri her taramada bu sınıra takılıyor. Ajan 2 aynı boyda yeterli rakip
bulamazsa ürüne `veri_topla` (veri yetersiz) der (#183) ve fiyat kararı verilemez.

Bir sonraki toplamada sınır yalnız şu durumda, yalnız o site ve ürün için DERIN_SINIR'a çıkar:
1. Ajan 2'nin son çıktısında ürünün eylemi `veri_topla`,
2. bu çıktı DERIN_TAZELIK_GUN günden eski değil,
3. o site ve ürün için son toplama gerçekten 100 sınırına takılmış.
3. madde, sınır yükseltmenin işe yaramayacağı yerleri dışarıda tutar: IKEA ve Bauhaus'ta Masa
Lambası kategorisinin tamamı zaten okunuyor (93 ve 97 ürün), sınırı yükseltmek yeni rakip getirmez.

Sözleşme değişmez: tablo aynı 19 sütunla yazılır, yalnız satır sayısı artabilir. Ajan 3'ün canlı
kontrolünde gereken sayfa sayısı sabit bir üst sınırla kısıtlı olduğu için onun işi uzamaz.
Plan ve gerekçesi çalışma raporuna (`derin_toplama`) yazılır.
"""
import json
from datetime import datetime, timedelta
from pathlib import Path

from . import ortak

DERIN_SINIR = 200
DERIN_TAZELIK_GUN = 7


def _json(yol):
    try:
        return json.loads(Path(yol).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def veri_topla_urunleri(ajan2, simdi):
    """Ajan 2 çıktısından (ürün -> gerekçe, notlar). Eski ya da okunamayan çıktı kullanılmaz."""
    if ajan2 is None:
        return {}, ["Ajan 2 çıktısı yok ya da okunamadı; derin toplama yapılmadı"]
    try:
        uretim = datetime.fromisoformat(str(ajan2.get("uretim_zamani")))
    except ValueError:
        return {}, ["Ajan 2 çıktısında üretim zamanı okunamadı; derin toplama yapılmadı"]
    if uretim.tzinfo is None:
        return {}, ["Ajan 2 çıktısının üretim zamanında saat dilimi yok; derin toplama yapılmadı"]
    yas = simdi - uretim
    if yas > timedelta(days=DERIN_TAZELIK_GUN) or yas < timedelta(0):
        return {}, [f"Ajan 2 çıktısı ({ajan2.get('uretim_zamani')}) {DERIN_TAZELIK_GUN} günlük pencerenin "
                    "dışında; derin toplama yapılmadı"]
    urunler = {}
    for u in ajan2.get("urunler") or []:
        oneri = u.get("oneri") if isinstance(u, dict) else None
        if isinstance(oneri, dict) and oneri.get("eylem") == "veri_topla" and u.get("urun"):
            urunler[u["urun"]] = oneri.get("gerekce", "")
    return urunler, []


def son_kart_sayilari(rapor_klasoru):
    """(site, ürün) -> son toplamada okunan kart sayısı ve raporun adı. Yeni rapordan eskiye bakılır;
    kısmi toplamada o ürün yoksa daha eski rapora geçilir. Red yanıt raporları toplama raporu değildir."""
    sayilar = {}
    for yol in sorted(Path(rapor_klasoru).glob("*.json"), reverse=True):
        rapor = _json(yol)
        if not isinstance(rapor, dict) or not isinstance(rapor.get("kategori"), dict):
            continue
        for anahtar, v in rapor["kategori"].items():
            site, _, urun = anahtar.partition("/")
            if (site, urun) not in sayilar and isinstance(v, dict) and isinstance(v.get("okunan_kart"), int):
                sayilar[(site, urun)] = {"kart": v["okunan_kart"], "rapor": yol.name}
    return sayilar


def plan_cikar(ajan2_yolu, rapor_klasoru, siteler, simdi=None):
    """Dönüş: ({(site, ürün): {"sinir", "neden", ...}}, notlar)."""
    simdi = simdi or datetime.fromisoformat(ortak.simdi())
    urunler, notlar = veri_topla_urunleri(_json(ajan2_yolu) if ajan2_yolu else None, simdi)
    if not urunler:
        return {}, notlar
    kartlar = son_kart_sayilari(rapor_klasoru)
    plan = {}
    for modul in siteler:
        for urun in modul.KATEGORILER:
            if urun not in urunler:
                continue
            son = kartlar.get((modul.SITE, urun))
            if son is None:
                notlar.append(f"{modul.SITE} / {urun}: Ajan 2 veri yetersiz dedi, ama önceki toplama raporu "
                              "yok; sınır değişmedi")
            elif son["kart"] < ortak.URUN_SINIRI:
                notlar.append(f"{modul.SITE} / {urun}: Ajan 2 veri yetersiz dedi, ama son toplamada kategorinin "
                              f"tamamı okundu ({son['kart']} ürün); sınırı yükseltmek yeni rakip getirmez")
            else:
                plan[(modul.SITE, urun)] = {
                    "sinir": DERIN_SINIR,
                    "neden": f"Ajan 2 veri_topla: {urunler[urun]}",
                    "son_toplama": f"{son['kart']} ürün, {son['rapor']} (100 sınırına takıldı)",
                }
    return plan, notlar


def rapora(plan, notlar, ajan2_yolu):
    """Çalışma raporuna yazılacak biçim."""
    kaynak = Path(ajan2_yolu) if ajan2_yolu else None
    if kaynak is not None and kaynak.is_absolute() and kaynak.is_relative_to(ortak.KOK):
        kaynak = kaynak.relative_to(ortak.KOK)
    return {
        "kaynak": kaynak.as_posix() if kaynak is not None else None,
        "sinir": DERIN_SINIR,
        "tazelik_gun": DERIN_TAZELIK_GUN,
        "uygulanan": {f"{s}/{u}": v for (s, u), v in sorted(plan.items())},
        "notlar": notlar,
    }
