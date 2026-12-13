"""Enflasyon düzeltmesi: farklı aylardaki fiyatları aynı ayın TL'sine çevirir (12 Aralık, Hilal).

Neden: Uzun süredir indirim yapmadığımız bir ürünün eski fiyatını, rakibin bugünkü fiyatıyla
doğrudan kıyaslamak yanıltır; aradaki enflasyon fiyat düzeyini değiştirir. İndirim ORANLARINI
kıyaslarken (ör. bizim %15'imiz, Gratis'in %60'ı) enflasyon gerekmez; fiyat DÜZEYİNİ
kıyaslarken gerekir.

Veri: `data/tufe-aylik.csv`, TÜİK TÜFE aylık % değişimleri (kaynak sütununda; TCMB'nin
yayımladığı tablo). Aylık değişimler zincirlenerek bir endeks kurulur; TÜİK'in 2026'da baz
yılını 2025=100'e geçirmesi zinciri bozmaz, çünkü kullanılan aylık değişimlerdir.
Yeni ay açıklandıkça dosyaya bir satır eklenir (her ayın 3'ünde).

Kullanım:
    python -m src.enflasyon 2262.35 2026-03-09            # o fiyat, son açıklanan ayın TL'siyle
    python -m src.enflasyon 2262.35 2026-03-09 2026-11    # belirli bir ayın TL'siyle
"""
import csv
import sys
from datetime import date, datetime
from pathlib import Path

VERI = Path(__file__).resolve().parents[1] / "data" / "tufe-aylik.csv"


def _ay(x):
    """'2026-03', '2026-03-09', '2026-03-09T19:52:56+03:00', date ya da datetime → '2026-03'."""
    if isinstance(x, (date, datetime)):
        return f"{x.year:04d}-{x.month:02d}"
    s = str(x).strip()
    if len(s) < 7 or s[4] != "-":
        raise ValueError(f"tarih anlaşılamadı: {x!r}")
    return s[:7]


def aylik_degisimler(yol=VERI):
    with open(yol, encoding="utf-8", newline="") as f:
        return {r["ay"]: float(r["aylik_degisim_yuzde"]) for r in csv.DictReader(f)}


def endeks(degisimler):
    """Aylık değişimleri zincirler: ilk aydan önceki ay = 100. {ay: endeks}"""
    deger, sonuc = 100.0, {}
    for ay in sorted(degisimler):
        deger *= 1 + degisimler[ay] / 100
        sonuc[ay] = deger
    return sonuc


class Enflasyon:
    def __init__(self, yol=VERI):
        self.degisimler = aylik_degisimler(yol)
        self.endeks = endeks(self.degisimler)
        self.ilk, self.son = min(self.endeks), max(self.endeks)

    def _endeks(self, ay):
        """Ayın endeksi. Henüz açıklanmamış ay için son açıklanan ay kullanılır (bildirilir)."""
        ay = _ay(ay)
        if ay in self.endeks:
            return self.endeks[ay], ay
        if ay > self.son:
            return self.endeks[self.son], self.son
        raise ValueError(f"{ay} için TÜFE verisi yok (veri {self.ilk} ile {self.son} arası)")

    def carpan(self, eski, yeni=None):
        """eski aydaki 1 TL, yeni ayın kaç TL'sine denk? (yeni boşsa son açıklanan ay)"""
        e, _ = self._endeks(eski)
        y, kullanilan = self._endeks(yeni or self.son)
        return y / e, kullanilan

    def bugunun_tl(self, fiyat, eski, yeni=None):
        """Eski tarihteki fiyatın yeni ayın TL'siyle karşılığı: (tutar, kullanılan ay)."""
        c, kullanilan = self.carpan(eski, yeni)
        return round(fiyat * c, 2), kullanilan

    def reel_degisim(self, eski_fiyat, eski_tarih, yeni_fiyat, yeni_tarih):
        """Enflasyondan arındırılmış değişim oranı (0.10 = enflasyonun %10 üstünde artmış)."""
        duzeltilmis, _ = self.bugunun_tl(eski_fiyat, eski_tarih, yeni_tarih)
        return yeni_fiyat / duzeltilmis - 1


def main(argv=None):
    import argparse
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Fiyatı başka bir ayın TL'sine çevir (TÜİK TÜFE)")
    p.add_argument("fiyat", type=float)
    p.add_argument("tarih", help="fiyatın tarihi (YYYY-AA ya da YYYY-AA-GG)")
    p.add_argument("hedef", nargs="?", default=None, help="hedef ay (boşsa son açıklanan ay)")
    a = p.parse_args(argv)
    enf = Enflasyon()
    tutar, ay = enf.bugunun_tl(a.fiyat, a.tarih, a.hedef)
    istenen = _ay(a.hedef) if a.hedef else ay
    not_ = f" ({istenen} henüz açıklanmadı, {ay} kullanıldı)" if istenen != ay else ""
    print(f"{a.fiyat:.2f} TL ({_ay(a.tarih)}) = {tutar:.2f} TL ({ay} fiyatlarıyla){not_}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
