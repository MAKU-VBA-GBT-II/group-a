"""Ajan 1 D&R site parçası (src/ajan1/dr.py) testleri.

Kart satırları 26 Aralık'ta D&R'ın Roman ve Çocuk ve Gençlik kategori sayfalarında dr.KART_JS
çalıştırılarak alındı (Hilal'in bilgisayarındaki tarayıcı).
"""
import unittest
from unittest import mock

from src.ajan1 import calistir, dr, ortak

SEPETTE = ["Sepette", "250,00 TL", "157,25 TL"]                      # Portakal ve Ekmek Bıçağı
DUZ = ["220,50 TL"]                                                   # Saç Örgüsü
INDIRIM = ["Son 10 Günün En Düşük Fiyatı", "%10", "266,06 TL", "239,56 TL"]   # Muhabbet


class FiyatOkuma(unittest.TestCase):
    def test_duz_fiyat(self):
        f = dr.kart_fiyatlari(DUZ, "Saç Örgüsü")
        self.assertEqual((f["liste"], f["indirimli"], f["ham"]), (220.5, None, "220,50 TL"))
        self.assertEqual((f["kosullu"], f["bilinmeyen"]), ([], []))

    def test_herkese_acik_indirim_karsilastirmaya_girer(self):
        f = dr.kart_fiyatlari(INDIRIM, "Muhabbet", ["266,06 TL"])
        self.assertEqual((f["liste"], f["indirimli"], f["ham"]), (266.06, 239.56, "239,56 TL"))
        self.assertTrue(f["ustu_cizili_dogrulandi"])
        self.assertEqual(f["bilinmeyen"], [])   # "Son 10 Günün En Düşük Fiyatı" şart değil

    def test_sepette_dogrulanana_kadar_kosullu(self):
        # Hilal (26 Aralık): "doğrulayınca şartsız say". O zamana kadar normal fiyat kullanılır.
        with mock.patch.object(dr, "SEPETTE_DOGRULANDI", False):
            f = dr.kart_fiyatlari(SEPETTE, "Portakal ve Ekmek Bıçağı", ["250,00 TL"])
        self.assertEqual((f["liste"], f["indirimli"], f["ham"]), (250.0, None, "250,00 TL"))
        self.assertEqual(f["kosullu"], [("Sepette (şartsız olduğu doğrulanmadı)", "157,25 TL")])

    def test_sepette_dogrulaninca_indirimli(self):
        with mock.patch.object(dr, "SEPETTE_DOGRULANDI", True):
            f = dr.kart_fiyatlari(SEPETTE, "Portakal ve Ekmek Bıçağı", ["250,00 TL"])
        self.assertEqual((f["liste"], f["indirimli"], f["kosullu"]), (250.0, 157.25, []))

    def test_varsayilan_sepette_dogrulanmamis(self):
        self.assertFalse(dr.SEPETTE_DOGRULANDI)

    def test_kosullu_ve_bilinmeyen_etiket(self):
        f = dr.kart_fiyatlari(["300,00 TL", "Kredi Kartına Özel", "270,00 TL", "Yılbaşı Fırsatı", "260,00 TL"], "X")
        self.assertEqual(f["liste"], 300.0)
        self.assertEqual(f["kosullu"], [("Kredi Kartına Özel", "270,00 TL")])
        self.assertEqual(f["bilinmeyen"], [("Yılbaşı Fırsatı", "260,00 TL")])

    def test_fiyatsiz_kart(self):
        self.assertIsNone(dr.kart_fiyatlari(["Gelince Haber Ver"], "X"))

    def test_tek_fiyatli_sepette_kutusu_bilinmeyen(self):
        f = dr.kart_fiyatlari(["Sepette", "157,25 TL"], "X")
        self.assertIsNone(f)


class SiteTanimi(unittest.TestCase):
    def test_d_r_ajan1_sitelerinde(self):
        self.assertIn(dr, calistir.SITELER)

    def test_kategoriler_eslesme_tanimlariyla_uyusuyor(self):
        # Kategori kuralı yalnız sitedeki kategori adı eşleşme tanımındakiyle aynıysa çalışır.
        tanim = ortak.eslesme_tanimlari()
        for urun, (kat_adi, adres) in dr.KATEGORILER.items():
            self.assertEqual(tanim[urun]["site_kategori"], ("D&R", kat_adi), urun)
            self.assertTrue(adres.startswith(dr.ALAN + "/kategori/"), urun)

    def test_ders_kitabi_alinmiyor(self):
        self.assertNotIn("Ders Kitabı", dr.KATEGORILER)

    def test_kategori_ve_sayfa_adresleri_robots_serbest(self):
        # 26 Aralık robots.txt'sinden ilgili kurallar: sıralama filtresi ve arama yasak.
        robots = ortak.Robots("User-agent: *\nDisallow: /search?\nDisallow: /Catalog/Search?\n"
                              "Disallow: /*?SortOrder=\nDisallow: /search/\nDisallow: /cart\n")
        for _, adres in dr.KATEGORILER.values():
            for n in (1, 2, 3):
                self.assertTrue(robots.izin_var_mi(dr.sayfa_adresi(adres, n)[len(dr.ALAN):]))
        self.assertFalse(robots.izin_var_mi("/kategori/kitap/edebiyat/roman/grupno=00211?SortOrder=1&Page=2"))

    def test_sayfa_adresi(self):
        taban = dr.KATEGORILER["Roman"][1]
        self.assertEqual(dr.sayfa_adresi(taban, 1), taban)
        self.assertEqual(dr.sayfa_adresi(taban, 3), taban + "?Page=3")

    def test_bas_isim_kurali_kitapta_yok(self):
        self.assertFalse(dr.BAS_ISIM_KURALI)


class KitapEslesmesi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.T = ortak.eslesme_tanimlari()

    def esle(self, urun, ad):
        return ortak.eslestir(ad, self.T[urun], dr.KATEGORILER[urun][0], None, (), urun)

    def test_kategori_sayfasindaki_kitap_dahil(self):
        self.assertEqual(self.esle("Roman", "Portakal ve Ekmek Bıçağı")[0], "dahil")
        self.assertEqual(self.esle("Deneme", "Sisifos Söyleni")[0], "dahil")
        self.assertEqual(self.esle("Şiir Kitabı", "Bütün Şiirleri - Orhan Veli")[0], "dahil")
        # Baş isim kuralı uygulanmadığı için adında "masal" geçen roman da romandır.
        self.assertEqual(self.esle("Roman", "Bir Masal Kitabı")[0], "dahil")

    def test_set_haric(self):
        self.assertEqual(self.esle("Çocuk Kitabı", "Harry Potter 25. Yıl Özel Set"), ("haric", "set"))

    def test_baska_kategori_adi_kategori_kurali_calistirmaz(self):
        self.assertEqual(ortak.eslestir("Sisifos Söyleni", self.T["Deneme"], "Roman", None, (), "Deneme")[0],
                         "kararsiz")

    def test_kitap_takimi_ve_seti_coklu_paket(self):
        for ad in ("Cin Ali Serisi - 10 Kitap Takım", "Birhan Keskin Seti 5 Kitap Takım - Hediyeli",
                   "R. F. Kuang Koleksiyon Seti"):
            self.assertEqual(ortak.eleme_gerekcesi("Roman", ad, 300.0, 299.0, "var"), "çoklu paket", ad)

    def test_seri_cildi_tek_kitap(self):
        self.assertEqual(ortak.eleme_gerekcesi("Çocuk Kitabı", "Harry Potter ve Felsefe Taşı - 1.Kitap",
                                               250.0, 179.0, "var"), "")


if __name__ == "__main__":
    unittest.main()
