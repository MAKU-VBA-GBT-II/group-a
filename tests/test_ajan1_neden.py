"""Değişim nedeni raporu, karar 13 ve aynı koşuda derin toplama (Hilal, 27 Aralık, #194).

Ağa çıkmaz. Rakamlar #194'teki gerçek durumdan sadeleştirildi: Şampuan 300 ml'de ortak ürünlerin
fiyatı değişmedi, ortanca giren 756 TL'lik Wella Professionals satırlarıyla yükseldi.

Çalıştırma: python3 -m pytest -q tests/test_ajan1_neden.py
"""
import csv
import json
import sys
import tempfile
import types
import unittest
from decimal import Decimal
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from src.ajan1 import calistir, gratis, neden, ortak  # noqa: E402

KATALOG = {"Şampuan": (Decimal("269"), (Decimal("300"), "ml"))}


def satir(url, fiyat, ad="Elseve Şampuan 300 ml", boy="300 ml", guven="yuksek", elendi=""):
    return {k: "" for k in ortak.SUTUNLAR} | {
        "bizim_urun": "Şampuan", "kategori": "Kozmetik", "rakip_urun_adi": ad, "urun_url": url,
        "liste_fiyati": f"{fiyat:.2f}", "birim_miktar": boy, "eslesme_guveni": guven, "elendi": elendi,
        "stok_durumu": "var", "kdv_dahil": "evet", "fiyat_turu": "liste", "para_birimi": "TRY"}


class Karar13(unittest.TestCase):
    """Profesyonel salon serileri Şampuan'a eşleşmez; market ürünündeki tekil 'Professional' eşleşir."""

    @classmethod
    def setUpClass(cls):
        cls.t = ortak.eslesme_tanimlari()["Şampuan"]

    def test_wella_professionals_haric(self):
        self.assertEqual(ortak.eslestir("Wella Professionals Invigo Balance Derinlemesine Temizleyici Şampuan 300 ml", self.t),
                         ("haric", "professionals"))

    def test_loreal_professionnel_ve_turkce_profesyonel_haric(self):
        self.assertEqual(ortak.eslestir("L'Oréal Professionnel Serie Expert Şampuan 300 ml", self.t)[0], "haric")
        self.assertEqual(ortak.eslestir("Profesyonel Keratin Bakım Şampuanı 500 ml", self.t)[0], "haric")

    def test_bioblas_professional_eslesir(self):
        # Tuana'nın etiketli setinde doğru eşleşme (test_2aralik no 15); tekil "professional" bu yüzden yok.
        self.assertEqual(ortak.eslestir("Bioblas Professional Siyah Sarımsak Şampuanı 1000 ml", self.t)[0], "dahil")


class DegisimNedeni(unittest.TestCase):
    def setUp(self):
        self.onceki = [satir("/a", 239), satir("/b", 239), satir("/c", 299), satir("/d", 289), satir("/e", 289),
                       satir("/f", 279), satir("/g", 374), satir("/h", 299), satir("/i", 279), satir("/j", 239)]

    def test_urun_kumesi_degisimi(self):
        # Ortak üç ürünün fiyatı aynı; dört pahalı ürün girdi, yedi ürün vitrinden çıktı.
        simdi = [satir("/a", 239), satir("/b", 239), satir("/c", 299), satir("/k", 384)] + \
                [satir(f"/w{i}", 756, ad=f"Salon {i} Şampuan 300 ml", guven="dusuk") for i in range(4)]
        d = neden.urun_nedeni("Şampuan", self.onceki, simdi, KATALOG)
        self.assertEqual((d["ortak_n"], d["ortak_fiyati_degisen"], d["giren_n"], d["cikan_n"]), (3, 0, 5, 7))
        self.assertEqual(d["simdi_ortanca"], 570.0)
        self.assertEqual(d["dusuksuz_ortanca"], 269.0)
        self.assertIn("ürün kümesinden", d["sonuc"])
        metin = "; ".join(d["uyarilar"])
        for u in ("az rakip", "vitrin değişti", "düşük güven etkisi"):
            self.assertIn(u, metin)

    def test_fiyat_degisimi(self):
        simdi = [{**s, "liste_fiyati": f"{float(s['liste_fiyati']) * 1.3:.2f}"} for s in self.onceki]
        d = neden.urun_nedeni("Şampuan", self.onceki, simdi, KATALOG)
        self.assertEqual((d["ortak_n"], d["ortak_fiyati_degisen"], d["giren_n"], d["cikan_n"]), (10, 10, 0, 0))
        self.assertTrue(d["sonuc"].endswith("değişim fiyattan."), d["sonuc"])

    def test_kural_degisikligi_vitrin_degisimi_sayilmaz(self):
        # #194'ten karar 13'lü yeniden koşuya: Wella vitrinde ama artık eşleşmiyor.
        kalan = [satir("/a", 239), satir("/b", 239), satir("/c", 299)]
        wella = [satir(f"/w{i}", 756, ad="Wella Professionals Invigo Şampuan 300 ml", guven="dusuk") for i in range(4)]
        d = neden.urun_nedeni("Şampuan", kalan + wella, kalan, KATALOG, ortak.eslesme_tanimlari())
        self.assertEqual((d["kuralla_cikan_n"], d["cikan_n"], d["giren_n"]), (4, 0, 0))
        self.assertIn("eşleşme kuralı değişikliğinden", d["sonuc"])

    def test_ajan2_ile_ayni_satirlar(self):
        # Farklı boy, elenmiş satır ve bant dışı fiyat ortancaya girmez (Ajan 2'nin eleme_gerekcesi).
        simdi = self.onceki + [satir("/x", 219, boy="500 ml"), satir("/y", 100, elendi="fiyat bandı dışı"),
                               satir("/z", 900)]
        self.assertEqual(len(neden.gecerli_satirlar(simdi, "Şampuan", KATALOG)), 10)

    def test_onceki_yoksa_karsilastirilamaz(self):
        d = neden.urun_nedeni("Şampuan", [], self.onceki, KATALOG)
        self.assertIn("karşılaştırılamadı", d["sonuc"])

    def test_csv_yazilir(self):
        yol = Path(tempfile.mkdtemp()) / "n.csv"
        neden.yaz([neden.urun_nedeni("Şampuan", self.onceki, self.onceki, KATALOG)], yol)
        r = list(csv.DictReader(open(yol, encoding="utf-8")))
        self.assertEqual(list(r[0]), neden.ALANLAR)
        self.assertEqual(r[0]["boy"], "300 ml")


class AyniKosudaDerin(unittest.TestCase):
    """Vitrin 100'e takıldı ve 300 ml'de az güvenilir rakip var: aynı koşuda 200'e kadar okunur."""

    def kartlar(self, n, bas=0):
        def ad(i):
            return f"Marka{i} Bakım Şampuanı {'300' if i % 20 == 0 else '400'} ml"
        return [{"ad": ad(i), "url": f"/s{i}-p-{i}", "satirlar": [ad(i), "279,00 TL"], "rozet": [], "ustu_cizili": [],
                 "bulma_yolu": "https://www.gratis.com/x s.1", "cekilme_zamani": ortak.simdi()}
                for i in range(bas, bas + n)]

    def calistir(self, derin_kart):
        tmp = Path(tempfile.mkdtemp())
        acilan = []

        def oku(sayfa, urun, robots, bekleyici, iz, sinir):
            acilan.append(sinir)
            return "Şampuanlar", self.kartlar(100 if sinir <= 100 else derin_kart)

        yanit = types.SimpleNamespace(status=200, text=lambda: "")
        baglam = types.SimpleNamespace(request=types.SimpleNamespace(get=lambda u: yanit), new_page=lambda: None)
        tarayici = types.SimpleNamespace(new_context=lambda **k: baglam, close=lambda: None)

        class Ctx:
            def __enter__(self):
                return types.SimpleNamespace(chromium=types.SimpleNamespace(launch=lambda **k: tarayici))

            def __exit__(self, *a):
                return False

        pw = types.ModuleType("playwright.sync_api")
        pw.sync_playwright = Ctx
        eski = gratis.kategori_oku, calistir.CIKTI, calistir.RAPOR_KLASORU
        gratis.kategori_oku, calistir.CIKTI, calistir.RAPOR_KLASORU = oku, tmp / "c.csv", tmp / "r"
        sys.modules["playwright.sync_api"] = pw
        try:
            calistir.main(["--urun", "Şampuan", "--derin_yok"])
        finally:
            gratis.kategori_oku, calistir.CIKTI, calistir.RAPOR_KLASORU = eski
            sys.modules.pop("playwright.sync_api", None)
        rapor = json.loads(next((tmp / "r").glob("*.json")).read_text(encoding="utf-8"))
        return rapor, acilan, tmp

    def test_az_rakipte_derin_okunur_ve_vitrin_disi_ayrilir(self):
        rapor, acilan, tmp = self.calistir(derin_kart=200)
        self.assertEqual(acilan, [100, 200])
        k = rapor["derin_ayni_kosu"][0]
        # Vitrinde 5, derinde 10 adet 300 ml (her 20. kart).
        self.assertEqual((k["sonuc"], k["guvenilir_once"], k["guvenilir_sonra"]), ("yapıldı", 5, 10))
        d = next(x for x in rapor["degisim_nedeni"]["urunler"] if x["urun"] == "Şampuan")
        self.assertEqual((d["simdi_n"], d["vitrin_disi_n"]), (10, 5))
        self.assertFalse((tmp / neden.ONCEKI.name).exists())   # ilk koşu: saklanacak tablo yoktu
        self.assertTrue((tmp / neden.CIKTI.name).exists())

    def test_kategoride_fazlasi_yoksa_vitrin_sonucu_kalir(self):
        rapor, acilan, _ = self.calistir(derin_kart=100)
        self.assertEqual(acilan, [100, 200])
        self.assertTrue(rapor["derin_ayni_kosu"][0]["sonuc"].startswith("yapılmadı"))


if __name__ == "__main__":
    unittest.main()
