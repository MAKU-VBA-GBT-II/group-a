"""Ajan 1 derin toplama planı (src/ajan1/derin.py) testleri."""
import json
import shutil
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from src.ajan1 import derin, ortak

SIMDI = datetime.fromisoformat("2026-12-26T10:00:00+03:00")
GRATIS = SimpleNamespace(SITE="Gratis", KATEGORILER={"Ruj": (), "Parfüm": (), "Nemlendirici": ()})
IKEA = SimpleNamespace(SITE="IKEA", KATEGORILER={"Masa Lambası": ()})


def ajan2(eylemler, zaman="2026-12-25T21:00:00+03:00"):
    return {"uretim_zamani": zaman,
            "urunler": [{"urun": u, "oneri": {"eylem": e, "gerekce": f"{u} gerekçesi"}} for u, e in eylemler.items()]}


class DerinToplamaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.raporlar = self.tmp / "runs"
        self.raporlar.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def ajan2_yaz(self, veri):
        yol = self.tmp / "ajan2-cikti.json"
        yol.write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")
        return yol

    def rapor_yaz(self, ad, kartlar):
        veri = {"kategori": {k: {"site_kategorisi": "x", "okunan_kart": n} for k, n in kartlar.items()}}
        (self.raporlar / ad).write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")

    def plan(self, veri):
        return derin.plan_cikar(self.ajan2_yaz(veri), self.raporlar, [GRATIS, IKEA], SIMDI)

    def test_veri_topla_ve_sinira_takilan_urunde_sinir_yukselir(self):
        self.rapor_yaz("2026-12-25T20-00-00+03-00.json", {"Gratis/Ruj": 100, "Gratis/Parfüm": 100})
        plan, _ = self.plan(ajan2({"Ruj": "veri_topla", "Parfüm": "fiyati_koru"}))
        self.assertEqual(set(plan), {("Gratis", "Ruj")})
        self.assertEqual(plan[("Gratis", "Ruj")]["sinir"], derin.DERIN_SINIR)
        self.assertIn("Ruj gerekçesi", plan[("Gratis", "Ruj")]["neden"])

    def test_kategorinin_tamami_okunduysa_sinir_degismez(self):
        # Masa Lambası: IKEA kategorisinin tamamı 93 ürün; sınırı yükseltmek yeni rakip getirmez.
        self.rapor_yaz("2026-12-25T20-00-00+03-00.json", {"IKEA/Masa Lambası": 93})
        plan, notlar = self.plan(ajan2({"Masa Lambası": "veri_topla"}))
        self.assertEqual(plan, {})
        self.assertTrue(any("tamamı okundu" in n for n in notlar))

    def test_eski_ajan2_ciktisi_kullanilmaz(self):
        self.rapor_yaz("2026-12-25T20-00-00+03-00.json", {"Gratis/Ruj": 100})
        plan, notlar = self.plan(ajan2({"Ruj": "veri_topla"}, zaman="2026-12-17T21:19:16+03:00"))
        self.assertEqual(plan, {})
        self.assertTrue(any("günlük pencerenin dışında" in n for n in notlar))

    def test_ajan2_ciktisi_yoksa_plan_bos(self):
        plan, notlar = derin.plan_cikar(self.tmp / "yok.json", self.raporlar, [GRATIS], SIMDI)
        self.assertEqual(plan, {})
        self.assertTrue(notlar)

    def test_saat_dilimsiz_zaman_kullanilmaz(self):
        plan, notlar = self.plan(ajan2({"Ruj": "veri_topla"}, zaman="2026-12-25T21:00:00"))
        self.assertEqual(plan, {})
        self.assertTrue(any("saat dilimi" in n for n in notlar))

    def test_kismi_toplamada_eski_rapora_bakilir_red_yaniti_atlanir(self):
        self.rapor_yaz("2026-12-24T20-00-00+03-00.json", {"Gratis/Ruj": 100})
        self.rapor_yaz("2026-12-25T20-00-00+03-00.json", {"Gratis/Parfüm": 100})   # yalnız Parfüm toplandı
        (self.raporlar / "2026-12-25T21-00-00+03-00-red-yanit.json").write_text(
            json.dumps({"tur": "red_yanit"}), encoding="utf-8")
        plan, _ = self.plan(ajan2({"Ruj": "veri_topla"}))
        self.assertIn(("Gratis", "Ruj"), plan)
        self.assertIn("2026-12-24", plan[("Gratis", "Ruj")]["son_toplama"])

    def test_en_yeni_rapor_gecerlidir(self):
        self.rapor_yaz("2026-12-24T20-00-00+03-00.json", {"Gratis/Ruj": 100})
        self.rapor_yaz("2026-12-25T20-00-00+03-00.json", {"Gratis/Ruj": 60})   # kategori küçülmüş
        plan, _ = self.plan(ajan2({"Ruj": "veri_topla"}))
        self.assertEqual(plan, {})

    def test_rapor_bicimi(self):
        self.rapor_yaz("2026-12-25T20-00-00+03-00.json", {"Gratis/Ruj": 100})
        yol = self.ajan2_yaz(ajan2({"Ruj": "veri_topla"}))
        plan, notlar = derin.plan_cikar(yol, self.raporlar, [GRATIS], SIMDI)
        r = derin.rapora(plan, notlar, yol)
        self.assertEqual(list(r["uygulanan"]), ["Gratis/Ruj"])
        self.assertEqual(r["sinir"], derin.DERIN_SINIR)
        json.dumps(r, ensure_ascii=False)   # rapora yazılabilir olmalı

    def test_varsayilan_sinir_degismedi(self):
        self.assertEqual(ortak.URUN_SINIRI, 100)


if __name__ == "__main__":
    unittest.main()
