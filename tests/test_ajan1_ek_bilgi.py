"""Ajan 1 ek bilgi dosyası (src/ajan1/ek_bilgi.py) testleri: paket, kampanya türü, kargo."""
import shutil
import tempfile
import unittest
from pathlib import Path

from src.ajan1 import ek_bilgi, ortak


def ana(ad="X Şampuan 400 ml", liste="300.00", indirimli="", tur="liste", site="Gratis",
        url="https://www.gratis.com/x-p-1", urun="Şampuan"):
    return {k: "" for k in ortak.SUTUNLAR} | {
        "bizim_urun": urun, "rakip_urun_adi": ad, "liste_fiyati": liste, "indirimli_fiyat": indirimli,
        "fiyat_turu": tur, "rakip_site": site, "urun_url": url, "cekilme_zamani": "2026-12-26T10:00:00+03:00"}


class Paket(unittest.TestCase):
    def test_paket_kaliplari(self):
        ornekler = {
            "Elidor Şampuan 2x400 ml": ("coklu", 2, "400 ml"),
            "Şampuan 400 ml x 3": ("coklu", 3, "400 ml"),
            "Kalem 3'lü": ("coklu", 3, ""),
            "Mum 6 Adet": ("coklu", 6, ""),
            "Cin Ali Serisi - 10 Kitap Takım": ("coklu", 10, ""),
            "İkili Bakım Paketi": ("coklu", 2, ""),
            "Ruj Seti": ("set", None, ""),
            "R. F. Kuang Koleksiyon Seti": ("set", None, ""),
            "Clear Şampuan 350 ml": ("tek", 1, "350 ml"),
            "Kalem 1 Adet": ("tek", 1, "1 adet"),
            "Harry Potter ve Felsefe Taşı - 1.Kitap": ("tek", 1, ""),
        }
        for ad, beklenen in ornekler.items():
            self.assertEqual(ek_bilgi.paket(ad), beklenen, ad)

    def test_coklu_paket_kurali_ile_tutarli(self):
        # Çoklu paket diye elenen her adın ek bilgide de tek olmaması beklenir.
        for ad in ("Elidor Şampuan 2x400 ml", "Kalem 3'lü", "Mum 6 Adet", "Ruj Seti", "Cin Ali Serisi - 10 Kitap Takım"):
            self.assertTrue(ortak.COKLU.search(ortak._kucuk(ad)), ad)
            self.assertNotEqual(ek_bilgi.paket(ad)[0], "tek", ad)


class Satir(unittest.TestCase):
    def test_birim_basi_fiyat_ve_kaynak(self):
        r = ek_bilgi.satir(ana("Elidor Şampuan 2x400 ml", "300.00", "240.00", "indirimli"), [], "")
        self.assertEqual((r["paket_adedi"], r["birim_basi_fiyat"]), ("2", "120.00"))
        self.assertEqual(r["kaynak"], r["urun_url"])
        self.assertEqual(r["uretim_zamani"], "2026-12-26T10:00:00+03:00")
        self.assertEqual(r["kampanya_turu"], "indirim")

    def test_set_adedi_bilinmiyor(self):
        r = ek_bilgi.satir(ana("Ruj Seti"), [], "")
        self.assertEqual((r["paket_turu"], r["paket_adedi"], r["birim_basi_fiyat"]), ("set", "", ""))

    def test_kosullu_fiyat_turleri(self):
        kosullu = [("Gold&Platinum Ozel Fiyat", "240,00 TL"), ("Sepette (şartsız olduğu doğrulanmadı)", "210,00 TL"),
                   ("2. Ürün %50", "225,00 TL"), ("Kupona Özel", "230,00 TL")]
        r = ek_bilgi.satir(ana(tur="kampanya", indirimli="280.00"), kosullu, "")
        self.assertEqual(r["kampanya_turu"], "kampanya;kart_uyelik;sepette_dogrulanmadi;coklu_alim;kupon")
        self.assertEqual(r["kosullu_fiyat"], "210.00")

    def test_kargo(self):
        self.assertEqual(ek_bilgi.satir(ana(), [], "Kargo Bedava")["kargo"], "ucretsiz")
        self.assertEqual(ek_bilgi.satir(ana(), [], "")["kargo"], "")

    def test_alanlar(self):
        self.assertEqual(list(ek_bilgi.satir(ana(), [], "")), ek_bilgi.ALANLAR)


class Birlestirme(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_kismi_toplamada_eski_satirlar_kalir_tabloda_olmayan_atilir(self):
        eski = [ek_bilgi.satir(ana(urun="Ruj", url="https://www.gratis.com/ruj-p-1"), [], ""),
                ek_bilgi.satir(ana(url="https://www.gratis.com/eski-p-2"), [], ""),
                ek_bilgi.satir(ana(urun="Ruj", url="https://www.gratis.com/kalkan-p-3"), [], "")]
        yeni = [ek_bilgi.satir(ana(url="https://www.gratis.com/yeni-p-4"), [], "")]
        tablo = [ana(urun="Ruj", url="https://www.gratis.com/ruj-p-1"), ana(url="https://www.gratis.com/yeni-p-4")]
        sonuc = ek_bilgi.birlestir(eski, yeni, {("Şampuan", "Gratis")}, tablo)
        self.assertEqual([r["urun_url"] for r in sonuc],
                         ["https://www.gratis.com/ruj-p-1", "https://www.gratis.com/yeni-p-4"])

    def test_yaz_oku(self):
        yol = self.tmp / "ek.csv"
        satirlar = [ek_bilgi.satir(ana(), [], "Kargo Bedava")]
        ek_bilgi.yaz(satirlar, yol)
        self.assertEqual(ek_bilgi.oku(yol), satirlar)
        self.assertEqual(ek_bilgi.oku(self.tmp / "yok.csv"), [])


if __name__ == "__main__":
    unittest.main()
