"""Ajan 1 fiyat hafızası (src/ajan1/gecmis.py) testleri."""
import contextlib
import csv
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from src.ajan1 import gecmis

LISTE = {"Nemlendirici": ("Kozmetik", 900.0), "Masa Lambası": ("Ev & Yaşam", 399.0)}


def satir(urun="Nemlendirici", site="Gratis", liste="750.00", indirimli="", elendi="", stok="var",
          zaman="2026-12-12T19:52:56+03:00"):
    return {"bizim_urun": urun, "rakip_site": site, "liste_fiyati": liste, "indirimli_fiyat": indirimli,
            "elendi": elendi, "stok_durumu": stok, "cekilme_zamani": zaman}


class FiyatHafizasiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_bant_normal_fiyata_uygulanir(self):
        # Hilal (12 Aralık): indirimli fiyat ana fiyatımızla kıyaslanmaz. %60 kampanyalı ürün,
        # kampanya fiyatı bandın altında kalsa da normal fiyatı bantta olduğu için özete girer.
        s = satir(liste="750.00", indirimli="200.00", elendi="fiyat bandı dışı")
        self.assertTrue(gecmis.kullanilir_mi(s, 900.0))
        self.assertFalse(gecmis.kullanilir_mi(satir(liste="200.00"), 900.0))     # normal fiyatı da bant dışı
        self.assertFalse(gecmis.kullanilir_mi(satir(elendi="çoklu paket"), 900.0))
        self.assertFalse(gecmis.kullanilir_mi(satir(stok="yok"), 900.0))
        self.assertFalse(gecmis.kullanilir_mi(satir(), None))                    # listemizde olmayan ürün

    def test_ozet_normal_ve_kampanya_ayri(self):
        satirlar = [satir(liste="750.00", indirimli="300.00"), satir(liste="500.00", indirimli="200.00"),
                    satir(liste="600.00"), satir(urun="Masa Lambası", site="IKEA", liste="999.00",
                                                  zaman="2026-12-12T19:50:00+03:00")]
        ozet = {(r["bizim_urun"], r["rakip_site"]): r for r in gecmis.ozetle(satirlar, LISTE, "abc", "teslim")}
        n = ozet[("Nemlendirici", "Gratis")]
        self.assertEqual(n["satir"], 3)
        self.assertEqual(n["normal_medyan"], "600.00")        # normal fiyatlar: 750, 500, 600
        self.assertEqual(n["kampanyali_satir"], 2)
        self.assertEqual(n["kampanyali_pay"], "0.67")
        self.assertEqual(n["ort_indirim_orani"], "0.60")
        self.assertEqual(n["kampanyali_medyan"], "250.00")    # kampanya fiyatları kendi aralarında
        self.assertEqual(n["tarih"], "2026-12-12T19:50:00+03:00")   # tablonun en eski çekilmesi
        lamba = ozet[("Masa Lambası", "IKEA")]
        self.assertEqual((lamba["satir"], lamba["kampanyali_pay"], lamba["ort_indirim_orani"]), (1, "0.00", ""))

    def test_ayni_tablo_iki_kez_eklenmez_ve_tarih_sirali(self):
        yol = self.tmp / "gecmis.csv"
        yeni = gecmis.ozetle([satir(zaman="2026-12-12T19:00:00+03:00")], LISTE, "md5-yeni", "teslim")
        eski = gecmis.ozetle([satir(zaman="2026-12-07T20:00:00+03:00")], LISTE, "md5-eski", "git:ffd754f")
        self.assertEqual(gecmis.ekle(yeni, yol), 1)
        self.assertEqual(gecmis.ekle(yeni, yol), 0)
        self.assertEqual(gecmis.ekle(eski, yol), 1)
        with open(yol, encoding="utf-8", newline="") as f:
            okunan = list(csv.DictReader(f))
        self.assertEqual([r["tablo_md5"] for r in okunan], ["md5-eski", "md5-yeni"])
        self.assertNotIn(b"\r\n", yol.read_bytes())            # LF: her işletim sisteminde aynı dosya

    def test_okunmayan_kampanya_etiketi_rapordan(self):
        rapor = {"teslim": {"md5": "m1"},
                 "kategori": {"Gratis/Nemlendirici": {"bilinmeyen_fiyat_etiketi": [{"etiket": "Kampanya Fiyatı"}] * 3},
                              "IKEA/Masa Lambası": {"bilinmeyen_fiyat_etiketi": []}}}
        (self.tmp / "2026-12-12T18-57-44+03-00.json").write_text(json.dumps(rapor), encoding="utf-8")
        self.assertEqual(gecmis.okunmayan_etiketler("m1", self.tmp), {"Gratis/Nemlendirici": 3})
        self.assertEqual(gecmis.okunmayan_etiketler("baska", self.tmp), {})
        ozet = gecmis.ozetle([satir()], LISTE, "m1", "teslim", {"Gratis/Nemlendirici": 3})
        self.assertEqual(ozet[0]["okunmayan_kampanya_etiketi"], 3)

    def test_ozet_enflasyonla_duzeltilmis(self):
        yol = self.tmp / "gecmis.csv"
        gecmis.ekle(gecmis.ozetle([satir(liste="100.00", zaman="2026-10-15T10:00:00+03:00")],
                                  {"Nemlendirici": ("Kozmetik", 100.0)}, "m", "teslim"), yol)
        cikti = io.StringIO()
        with contextlib.redirect_stdout(cikti):
            gecmis.ozet_yazdir(yol, reel=True)
        self.assertIn("2026-11 TL: 101.11", cikti.getvalue())   # Kasım 2026 TÜFE aylık %1,11


if __name__ == "__main__":
    unittest.main()
