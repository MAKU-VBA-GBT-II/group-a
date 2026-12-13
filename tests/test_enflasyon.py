"""Enflasyon düzeltmesi (src/enflasyon.py) testleri."""
import tempfile
import unittest
from pathlib import Path

from src.enflasyon import Enflasyon, _ay


class EnflasyonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = Enflasyon()

    def test_zincir_tuik_birikimli_oranlariyla_tutar(self):
        # Aylık değişimler zincirlenince TÜİK'in açıkladığı birikimli oranlar çıkmalı
        # (yuvarlamadan en fazla 0,1 puan fark): veri dosyasında eksik ya da yanlış ay yok.
        for eski, yeni, resmi in [("2025-12", "2026-11", 28.94),   # Kasım 2026, Aralık'a göre
                                  ("2025-11", "2026-11", 30.08),   # Kasım 2026, yıllık
                                  ("2024-12", "2025-12", 30.89),   # Aralık 2025, yıllık
                                  ("2024-12", "2025-11", 29.74)]:  # Kasım 2025, Aralık'a göre
            c, _ = self.e.carpan(eski, yeni)
            self.assertAlmostEqual((c - 1) * 100, resmi, delta=0.1, msg=f"{eski} → {yeni}")

    def test_veri_aylari_eksiksiz(self):
        aylar = sorted(self.e.degisimler)
        self.assertEqual(aylar[0], "2024-01")
        beklenen = [f"{y}-{m:02d}" for y in range(2024, 2027) for m in range(1, 13)]
        self.assertEqual(aylar, beklenen[:len(aylar)])           # arada atlanan ay yok

    def test_bugunun_tl_ve_aciklanmamis_ay(self):
        tutar, ay = self.e.bugunun_tl(100, "2026-10-15", "2026-11")
        self.assertEqual((tutar, ay), (101.11, "2026-11"))      # Kasım'da %1,11
        _, ay = self.e.bugunun_tl(100, "2026-03-09", "2099-01")
        self.assertEqual(ay, self.e.son)                         # açıklanmamış ay → son açıklanan
        with self.assertRaises(ValueError):
            self.e.bugunun_tl(100, "2019-05")                    # verinin öncesi uydurulmaz

    def test_reel_degisim(self):
        # Ekim'de 100 TL, Kasım'da 101,11 TL: fiyat tam enflasyon kadar artmış, reel değişim 0
        self.assertAlmostEqual(self.e.reel_degisim(100, "2026-10", 101.11, "2026-11"), 0, places=4)
        self.assertLess(self.e.reel_degisim(100, "2026-10", 100, "2026-11"), 0)   # sabit fiyat = reel düşüş

    def test_tarih_bicimleri(self):
        self.assertEqual(_ay("2026-12-12T19:52:56+03:00"), "2026-12")
        self.assertEqual(_ay("2026-03"), "2026-03")
        with self.assertRaises(ValueError):
            _ay("12.03.2026")

    def test_baska_veri_dosyasi(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "t.csv"
            yol.write_text("ay,aylik_degisim_yuzde,kaynak\n2026-01,10,x\n2026-02,10,x\n", encoding="utf-8")
            e = Enflasyon(yol)
            self.assertEqual(e.bugunun_tl(100, "2026-01", "2026-02"), (110.0, "2026-02"))


if __name__ == "__main__":
    unittest.main()
