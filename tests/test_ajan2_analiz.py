"""Ajan 2 analiz betiği (src/ajan2_analiz.py) için testler. Issue #115.

Çalıştırma: python3 -m unittest discover -s tests -p 'test_ajan2_analiz.py'
"""
import csv
from decimal import Decimal
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "src"))
import ajan2_analiz as a2  # noqa: E402
import subprocess  # noqa: E402

# Sığ klonda (git clone --depth 1) son commit zamanı gerçek değişiklik zamanı değildir;
# kaynak zamanını sabit değerle karşılaştıran testler tam geçmiş ister (#143).
SIG_KLON = subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=KOK,
                          capture_output=True, text=True).stdout.strip() == "true"
TAM_GECMIS = unittest.skipIf(SIG_KLON, "sığ klon: kaynak zamanları için tam Git geçmişi gerekir (git fetch --unshallow)")

ORNEK = KOK / "data/ornek-ajan1.csv"
REFERANS = "2026-11-29T18:00:00+03:00"


def boysuz_katalog(test):
    """Örnek Ajan 1 verisi (#112, 29 Kasım) boy kuralından (#183) önce yazıldı: tek şampuan rakibi 400 ml.
    Ürün listesindeki boy (Şampuan 300 ml) bu örnekte bütün şampuan rakiplerini eler. Boyla ilgisi olmayan
    testler katalogdaki birim_miktar'ı yok sayar; boy kuralının kendisi AyniBoyTest'te gerçek boyla denenir."""
    gercek = a2.alma

    def alma(*arg, **kw):
        satirlar, katalog = gercek(*arg, **kw)
        return satirlar, {ad: {**s, "birim_miktar": ""} for ad, s in katalog.items()}
    yama = mock.patch.object(a2, "alma", side_effect=alma)
    yama.start()
    test.addCleanup(yama.stop)


class Ajan2Test(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        boysuz_katalog(self)
        with ORNEK.open(encoding="utf-8", newline="") as f:
            self.satirlar = list(csv.DictReader(f))

    def calistir(self, satirlar=None, referans=REFERANS):
        girdi = ORNEK
        if satirlar is not None:
            girdi = self.tmp / "girdi.csv"
            with girdi.open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=a2.ALANLAR)
                w.writeheader()
                w.writerows(satirlar)
        kod = a2.main(["--girdi", str(girdi), "--referans", referans,
                       "--cikti", str(self.tmp / "cikti.json"), "--zarf", str(self.tmp / "zarf.json"), "--fiyat", str(self.tmp / "fiyat.csv"),
                       "--iz_klasoru", str(self.tmp / "runs")])
        zarf = json.loads((self.tmp / "zarf.json").read_text(encoding="utf-8"))
        cikti_yolu = self.tmp / "cikti.json"
        cikti = json.loads(cikti_yolu.read_text(encoding="utf-8")) if cikti_yolu.exists() else None
        return kod, zarf, cikti

    @TAM_GECMIS
    def test_ornek_girdi_sozlesme_ornegini_uretir(self):
        kod, zarf, cikti = self.calistir()
        self.assertEqual(kod, 0)
        self.assertEqual((zarf["durum"], zarf["hedef_ajan"], zarf["sorunlu_alanlar"]), ("onay", "ajan3", []))
        beklenen = json.loads((KOK / "data/ornek-ajan2.json").read_text(encoding="utf-8"))
        for d in (cikti, beklenen):
            for u in d["urunler"]:
                u["oneri"].pop("gerekce")
        self.assertEqual(cikti, beklenen)
        self.assertEqual(len(list((self.tmp / "runs").glob("*-onay.json"))), 1)

    def fiyat_oku(self):
        with (self.tmp / "fiyat.csv").open(encoding="utf-8", newline="") as f:
            okuyucu = csv.DictReader(f)
            return okuyucu.fieldnames, list(okuyucu)

    def test_karsilastirma_liste_fiyatiyla_indirim_ayri_not(self):
        """12 Aralık kararı (#169): bant ve medyan rakibin normal fiyatıyla; indirim yalnız not."""
        satirlar = [dict(s) for s in self.satirlar]
        sampuan = next(s for s in satirlar if s["bizim_urun"] == "Şampuan")
        # %60 indirim: indirimli fiyat bandın (0,3 × 269 = 80,70) altında, liste fiyatı bant içinde
        sampuan.update(liste_fiyati="239.00", indirimli_fiyat="79.00", fiyat_turu="kampanya",
                       ham_fiyat_metni="₺79,00")
        kod, zarf, cikti = self.calistir(satirlar)
        self.assertEqual(kod, 0)
        u = next(x for x in cikti["urunler"] if x["urun"] == "Şampuan")
        self.assertEqual((u["rakip_medyan_fiyati"], u["kullanilan_rakip_sayisi"], u["elenen_rakip_sayisi"]),
                         (239.0, 1, 0))
        self.assertEqual(u["kampanya_notu"], {"indirimli_rakip_sayisi": 1, "indirimli_pay_yuzde": 100.0,
                                              "ortalama_indirim_yuzde": 66.95, "indirimli_medyan_fiyati": 79.0})
        self.assertEqual(u["oneri"]["eylem"], "kampanya_test_et")  # %12,55: indirim öneriyi değiştirmez
        self.assertIn("geçici indirim karşılaştırmaya alınmadı", u["oneri"]["gerekce"])
        kayit = next(k for k in u["kaynaklar"] if k["kaynak"] == sampuan["urun_url"])
        self.assertIn("kampanya_notu.indirimli_medyan_fiyati", kayit["alanlar"])
        self.assertTrue(kayit["secim"].endswith("; liste_fiyati; indirimli_fiyat"))

    def test_indirimsiz_urunde_kampanya_notu_bos(self):
        kod, zarf, cikti = self.calistir()
        self.assertEqual(kod, 0)
        u = next(x for x in cikti["urunler"] if x["urun"] == "Şampuan")
        self.assertEqual(u["kampanya_notu"], {"indirimli_rakip_sayisi": 0, "indirimli_pay_yuzde": 0.0,
                                              "ortalama_indirim_yuzde": None, "indirimli_medyan_fiyati": None})
        self.assertNotIn("indirimde", u["oneri"]["gerekce"])

    def test_onerilen_fiyat_eylemle_uyumlu(self):
        kod, zarf, cikti = self.calistir()
        self.assertEqual(kod, 0)
        alanlar, satirlar = self.fiyat_oku()
        self.assertEqual(alanlar, ["urun", "onerilen_fiyat_tl", "kaynak", "uretim_zamani"])
        fiyatlar = {s["urun"]: s for s in satirlar}
        for u in cikti["urunler"]:
            eylem = u["oneri"]["eylem"]
            if eylem == "veri_topla":
                self.assertNotIn(u["urun"], fiyatlar)
                continue
            s = fiyatlar[u["urun"]]
            self.assertRegex(s["onerilen_fiyat_tl"], r"^[0-9]+\.[0-9]{2}$")
            self.assertEqual(s["uretim_zamani"], cikti["uretim_zamani"])
            fiyat = float(s["onerilen_fiyat_tl"])
            if eylem == "fiyati_koru":
                self.assertEqual(fiyat, u["bizim_liste_fiyati"])
                self.assertIn("liste_fiyati", s["kaynak"])
            elif eylem == "fiyati_artir":  # #185: liste üstü, medyanı geçmez
                self.assertEqual(fiyat, u["rakip_medyan_fiyati"])
                self.assertGreater(fiyat, u["bizim_liste_fiyati"])
                self.assertTrue(s["kaynak"].endswith("; rakip_medyan_fiyati; fiyati_artir"))
            else:
                self.assertEqual(fiyat, u["rakip_medyan_fiyati"])
                self.assertLess(fiyat, u["bizim_liste_fiyati"])
                self.assertIn("rakip_medyan_fiyati", s["kaynak"])
        self.assertEqual(len(satirlar), sum(u["oneri"]["eylem"] != "veri_topla" for u in cikti["urunler"]))

    def test_kampanya_fiyati_rakip_medyani(self):
        u = {"urun": "X", "bizim_liste_fiyati": 1000.0, "rakip_medyan_fiyati": 849.5,
             "oneri": {"eylem": "kampanya_test_et"}}
        k = {"urun": "Y", "bizim_liste_fiyati": 250.0, "rakip_medyan_fiyati": 245.0,
             "oneri": {"eylem": "fiyati_koru"}}
        v = {"urun": "Z", "bizim_liste_fiyati": 399.0, "rakip_medyan_fiyati": None,
             "oneri": {"eylem": "veri_topla"}}
        satirlar = a2.onerilen_fiyatlar([u, k, v], "c.json", "l.csv", REFERANS)
        self.assertEqual([(s["urun"], s["onerilen_fiyat_tl"]) for s in satirlar],
                         [("X", "849.50"), ("Y", "250.00")])

    def test_redde_eski_fiyat_dosyasi_silinir(self):
        self.assertEqual(self.calistir()[0], 0)
        self.assertTrue((self.tmp / "fiyat.csv").exists())
        kod, zarf, _ = self.calistir(referans="2026-12-05T12:00:00+03:00")
        self.assertEqual((kod, zarf["durum"]), (2, "red"))
        self.assertFalse((self.tmp / "fiyat.csv").exists())

    def test_cikti_yolu_girdiyle_ya_da_baska_ciktiyla_cakisamaz(self):
        girdi = self.tmp / "girdi.csv"
        girdi.write_bytes(ORNEK.read_bytes())
        c, z, f = (str(self.tmp / ad) for ad in ("c.json", "z.json", "f.csv"))
        for cikti, zarf_, fiyat in ((c, z, str(girdi)), (c, z, c), (c, c, f), (str(girdi), z, f)):
            with self.assertRaises(SystemExit) as hata:
                a2.main(["--girdi", str(girdi), "--referans", REFERANS, "--cikti", cikti, "--zarf", zarf_,
                         "--fiyat", fiyat, "--iz_klasoru", str(self.tmp / "runs")])
            self.assertEqual(hata.exception.code, 1)
            self.assertEqual(girdi.read_bytes(), ORNEK.read_bytes())

    def test_ayni_urunde_tekrarlanan_adres_reddedilir(self):
        satirlar = [dict(s) for s in self.satirlar]
        kopya = dict(satirlar[0])
        satirlar.append(kopya)
        kod, zarf, cikti = self.calistir(satirlar)
        self.assertEqual((kod, zarf["durum"], zarf["hedef_ajan"]), (2, "red", "ajan1"))
        self.assertEqual(zarf["sorunlu_alanlar"], [f"satir[{len(satirlar) + 1}].urun_url"])
        self.assertIsNone(cikti)
        bozuk = dict(kopya, urun_url="https://gratis.example/search?q=sampuan")
        kod, zarf, _ = self.calistir(satirlar + [bozuk, dict(bozuk)])
        self.assertEqual(len(zarf["sorunlu_alanlar"]), len(set(zarf["sorunlu_alanlar"])))

    def test_farkli_urunde_ayni_adres_kabul_edilir(self):
        satirlar = [dict(s) for s in self.satirlar]
        a, b = satirlar[0], next(s for s in satirlar if s["bizim_urun"] != satirlar[0]["bizim_urun"])
        b["urun_url"], b["rakip_site"] = a["urun_url"], a["rakip_site"]
        kod, zarf, _ = self.calistir(satirlar)
        self.assertEqual((kod, zarf["durum"]), (0, "onay"), zarf)

    @TAM_GECMIS
    def test_git_z_zaman_bicimi_normalize_edilir(self):
        from unittest import mock
        gercek = a2.subprocess.run

        def sahte(komut, **kw):
            sonuc = gercek(komut, **kw)
            if "log" in komut:
                sonuc.stdout = sonuc.stdout.strip().replace("+00:00", "Z") + "\n"
            return sonuc
        with mock.patch.object(a2.subprocess, "run", side_effect=sahte):
            self.test_ornek_girdi_sozlesme_ornegini_uretir()
        self.assertEqual(a2.datetime.fromisoformat("2026-11-24T12:25:43+00:00").isoformat(),
                         "2026-11-24T12:25:43+00:00")

    def test_tam_72_saat_gecerli_bir_saniye_fazlasi_red(self):
        # en eski satır 2026-11-27T15:00 → sınır 2026-11-30T15:00
        self.assertEqual(self.calistir(referans="2026-11-30T15:00:00+03:00")[0], 0)
        kod, zarf, cikti = self.calistir(referans="2026-11-30T15:00:01+03:00")
        self.assertEqual(kod, 2)
        self.assertEqual((zarf["durum"], zarf["hedef_ajan"]), ("red", "ajan1"))
        self.assertIn("satir[2].cekilme_zamani", zarf["sorunlu_alanlar"])
        self.assertIsNone(cikti)  # red durumunda çıktı yazılmaz

    def test_gelecek_tarih_ve_bozuk_zaman_red(self):
        kod, zarf, _ = self.calistir(referans="2026-11-27T14:00:00+03:00")
        self.assertEqual(kod, 2)
        for zaman in ("dün", "2026-11-27T15:00:00"):
            satirlar = [dict(s) for s in self.satirlar]
            satirlar[1]["cekilme_zamani"] = zaman
            kod, zarf, _ = self.calistir(satirlar)
            self.assertEqual((kod, zarf["sorunlu_alanlar"]), (2, ["satir[3].cekilme_zamani"]))

    def test_eksik_zorunlu_alan_ve_bilinmeyen_urun_red(self):
        satirlar = [dict(s) for s in self.satirlar]
        satirlar[0]["urun_url"] = ""
        satirlar[2]["bizim_urun"] = "Olmayan Ürün"
        kod, zarf, _ = self.calistir(satirlar)
        self.assertEqual(kod, 2)
        self.assertEqual(zarf["sorunlu_alanlar"], ["satir[2].urun_url", "satir[4].bizim_urun"])

    def test_bos_ve_yanlis_baslikli_girdi_red(self):
        kod, zarf, _ = self.calistir([])
        self.assertEqual((kod, zarf["sorunlu_alanlar"]), (2, ["girdi"]))
        yanlis = self.tmp / "yanlis.csv"
        yanlis.write_text("a,b\n1,2\n", encoding="utf-8")
        with self.assertRaises(a2.Red):
            a2.alma(yanlis, KOK / "data/urun-listesi-web.csv", a2.datetime.fromisoformat(REFERANS))

    def test_arama_sayfasi_bulma_yolu_ham_fiyat_ve_elendi_red(self):
        satirlar = [dict(s) for s in self.satirlar]
        satirlar[0]["urun_url"] = "https://ikea.example/search?q=lamba"
        satirlar[1]["bulma_yolu"] = "https://ikea.example/kategori/masa-lambalari"
        satirlar[2]["ham_fiyat_metni"] = "₺699,00"   # indirimli 599 olmalı
        satirlar[3]["elendi"] = "pahalı"
        kod, zarf, _ = self.calistir(satirlar)
        self.assertEqual(kod, 2)
        self.assertEqual(zarf["sorunlu_alanlar"], ["satir[2].urun_url", "satir[3].bulma_yolu",
                                                   "satir[4].ham_fiyat_metni", "satir[5].elendi"])

    def test_nan_fiyat_red_ve_eski_cikti_silinir(self):
        self.assertEqual(self.calistir()[0], 0)  # önce onaylı çıktı ve zarf oluşur
        satirlar = [dict(s) for s in self.satirlar]
        satirlar[0]["liste_fiyati"] = "NaN"
        satirlar[1]["indirimli_fiyat"] = "NaN"
        kod, zarf, cikti = self.calistir(satirlar)
        self.assertEqual(kod, 2)
        self.assertIn("satir[2].liste_fiyati", zarf["sorunlu_alanlar"])
        self.assertIn("satir[3].indirimli_fiyat", zarf["sorunlu_alanlar"])
        self.assertIsNone(cikti)

    def test_alan_adi_rakip_site_ile_uyumlu(self):
        satirlar = [dict(s) for s in self.satirlar]
        satirlar[0]["urun_url"] = "https://koctas.example/urun/lamba-a"  # rakip_site IKEA
        kod, zarf, _ = self.calistir(satirlar)
        self.assertEqual((kod, zarf["sorunlu_alanlar"]), (2, ["satir[2].urun_url"]))

    def test_referans_gercek_veride_kabul_edilmez(self):
        satirlar = [dict(s) for s in self.satirlar]
        for s in satirlar:
            s["arac"] = "playwright"
        self.calistir()  # eski onaylı dosyalar
        with self.assertRaises(SystemExit):
            self.calistir(satirlar)
        self.assertFalse((self.tmp / "cikti.json").exists())
        self.assertFalse((self.tmp / "zarf.json").exists())

    def test_siparis_donemi_birlikte_ve_sirali_olmali(self):
        ortak = ["--girdi", str(ORNEK), "--referans", REFERANS, "--cikti", str(self.tmp / "c.json"),
                 "--zarf", str(self.tmp / "z.json"), "--fiyat", str(self.tmp / "fiyat.csv"), "--iz_klasoru", str(self.tmp / "runs")]
        for ek in (["--baslangic", "2026-07-01", "--bitis", "2026-01-01"], ["--baslangic", "2026-01-01"],
                   ["--bitis", "2026-07-01"], ["--baslangic", "dün", "--bitis", "2026-07-01"]):
            with self.assertRaises(SystemExit):
                a2.main(ortak + ek)
        self.assertEqual(a2.main(ortak + ["--baslangic", "2026-01-05", "--bitis", "2026-01-05"]), 0)

    def test_kullanim_hatasi_1_doner_ve_eski_onay_zarfi_kalmaz(self):
        ortak = ["--girdi", str(ORNEK), "--cikti", str(self.tmp / "cikti.json"),
                 "--zarf", str(self.tmp / "zarf.json"), "--fiyat", str(self.tmp / "fiyat.csv"), "--iz_klasoru", str(self.tmp / "runs")]
        for ek in (["--referans", REFERANS, "--baslangic", "2026-07-01", "--bitis", "2026-01-01"],
                   ["--referans", REFERANS, "--baslangic", "2026-01-01"],
                   ["--referans", REFERANS, "--baslangic", "dün", "--bitis", "2026-07-01"],
                   ["--referans", "2026-11-29T18:00:00"], ["--referans", "yarın"]):
            self.assertEqual(self.calistir()[0], 0)  # eski onay zarfı ve çıktı
            with self.assertRaises(SystemExit) as hata:
                a2.main(ortak + ek)
            self.assertEqual(hata.exception.code, 1, ek)
            self.assertFalse((self.tmp / "zarf.json").exists(), ek)
            self.assertFalse((self.tmp / "cikti.json").exists(), ek)
            self.assertFalse((self.tmp / "fiyat.csv").exists(), ek)

    def test_alan_adi_sonek_eslesmesi(self):
        f = a2._site_uyumlu
        self.assertTrue(f("https://www.ikea.com.tr/urun/x", "IKEA"))
        self.assertTrue(f("https://ikea.com.tr/urun/x", "IKEA"))
        self.assertFalse(f("https://ikea.example.com/urun/x", "IKEA"))
        self.assertFalse(f("https://kotuikea.com.tr/urun/x", "IKEA"))
        self.assertFalse(f("https://ikea.example/urun/x", "IKEA"))  # sentetik değilse
        self.assertTrue(f("https://ikea.example/urun/x", "IKEA", sentetik=True))
        self.assertTrue(f("https://www.dr.com.tr/urun/x", "D&R"))
        self.assertTrue(f("https://www.bauhaus.com.tr/urun/x", "Bauhaus"))  # ikinci kaynak (Masa Lambası)
        self.assertFalse(f("https://www.ikea.com.tr/urun/x", "Bauhaus"))
        self.assertFalse(f("https://kotubauhaus.com.tr/urun/x", "Bauhaus"))

    def test_stok_yok_ve_kdv_haric_medyana_girmez(self):
        satirlar = [dict(s) for s in self.satirlar]
        satirlar[2]["stok_durumu"] = "yok"      # Saklama set-a
        satirlar[3]["kdv_dahil"] = "hayir"      # Saklama set-b
        _, _, cikti = self.calistir(satirlar)
        saklama = next(u for u in cikti["urunler"] if u["urun"] == "Saklama Kabı Seti")
        self.assertIsNone(saklama["rakip_medyan_fiyati"])
        self.assertIsNone(saklama["fiyat_farki_yuzde"])
        self.assertEqual((saklama["kullanilan_rakip_sayisi"], saklama["elenen_rakip_sayisi"]), (0, 2))
        self.assertEqual(saklama["oneri"]["eylem"], "veri_topla")
        secimler = [k["secim"] for k in saklama["kaynaklar"]]
        self.assertTrue(any("elendi: stok yok" in s for s in secimler))
        self.assertTrue(any("KDV temeli" in s for s in secimler))
        self.assertEqual(cikti["iliskiler"]["urun_sayisi"], 2)

    def test_saklama_kabi_seti_istisnasi(self):
        satirlar = [dict(s) for s in self.satirlar]
        satirlar[2]["elendi"] = "çoklu paket"
        _, _, cikti = self.calistir(satirlar)
        saklama = next(u for u in cikti["urunler"] if u["urun"] == "Saklama Kabı Seti")
        self.assertEqual(saklama["kullanilan_rakip_sayisi"], 2)

    def test_masa_lambasi_sinirlamasi_veri_topla(self):
        _, _, cikti = self.calistir()
        lamba = next(u for u in cikti["urunler"] if u["urun"] == "Masa Lambası")
        self.assertEqual(lamba["oneri"]["eylem"], "veri_topla")
        self.assertIn("karar 5", lamba["oneri"]["gerekce"])
        self.assertEqual(lamba["elenen_rakip_sayisi"], 1)

    def test_tek_urunde_pearson_null(self):
        _, _, cikti = self.calistir([self.satirlar[4]])
        self.assertEqual(cikti["iliskiler"]["urun_sayisi"], 1)
        self.assertIsNone(cikti["iliskiler"]["pearson_fark_adet"])
        self.assertIsNone(cikti["iliskiler"]["pearson_fark_ciro"])

    def test_kar_iddiasi_yok(self):
        _, _, cikti = self.calistir()
        self.assertTrue(all(u["oneri"]["kar_durumu"] == "maliyet_eksik" for u in cikti["urunler"]))

    @TAM_GECMIS
    def test_dosya_zamani_repo_ici_goreli_yol_ve_depo_disi_mtime(self):
        self.assertEqual(a2.dosya_zamani(KOK / "data/urun-listesi-web.csv"), "2026-12-26T00:31:50+00:00")
        dis = self.tmp / "dis.csv"
        dis.write_text("x\n", encoding="utf-8")
        self.assertRegex(a2.dosya_zamani(dis), r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+03:00$")



class Ajan3RedTest(unittest.TestCase):
    """Ajan 3'ten hedef_ajan: ajan2 red → --red_zarfi ile düzeltilmiş çıktı (#143)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        boysuz_katalog(self)

    def ajan2(self, red=None, max_geri_gonderme=None):
        argv = ["--girdi", str(ORNEK), "--referans", REFERANS, "--cikti", str(self.tmp / "cikti.json"),
                "--zarf", str(self.tmp / "zarf.json"), "--fiyat", str(self.tmp / "fiyat.csv"),
                "--iz_klasoru", str(self.tmp / "runs")]
        if max_geri_gonderme is not None:
            argv += ["--max_geri_gonderme", str(max_geri_gonderme)]
        if red is not None:
            argv += ["--red_zarfi", str(red)]
        kod = a2.main(argv)
        oku = lambda ad: json.loads((self.tmp / ad).read_text(encoding="utf-8"))  # noqa: E731
        with (self.tmp / "fiyat.csv").open(encoding="utf-8", newline="") as f:
            fiyat = {s["urun"]: s for s in csv.DictReader(f)}
        return kod, oku("zarf.json"), oku("cikti.json"), fiyat

    def red_yaz(self, ad, alanlar, hedef="ajan2"):
        yol = self.tmp / ad
        yol.write_text(json.dumps({"durum": "red", "hedef_ajan": hedef, "gerekce": "Şampuan: birim kâr eşik altı",
                                   "sorunlu_alanlar": alanlar}, ensure_ascii=False), encoding="utf-8")
        return yol

    def eylem(self, cikti, ad):
        return next(u["oneri"] for u in cikti["urunler"] if u["urun"] == ad)

    def test_kampanya_reddi_ara_fiyat_sonra_liste_sonra_geri_cekilir(self):
        _, _, cikti, fiyat = self.ajan2()
        self.assertEqual(self.eylem(cikti, "Şampuan")["eylem"], "kampanya_test_et")
        self.assertEqual(fiyat["Şampuan"]["onerilen_fiyat_tl"], "239.00")
        # Ajan 3 satır numarası: başlık 1, Saklama Kabı Seti 2, Şampuan 3
        kod, zarf, cikti, fiyat = self.ajan2(self.red_yaz("tur-1.json", ["fiyat.satir[3].onerilen_fiyat_tl"]))
        self.assertEqual((kod, zarf["durum"], zarf["hedef_ajan"]), (0, "onay", "ajan3"))
        oneri = self.eylem(cikti, "Şampuan")
        self.assertEqual(oneri["eylem"], "kampanya_test_et")  # (239 + 269) ÷ 2 = 254 hâlâ liste altı
        self.assertTrue(oneri["gerekce"].startswith(a2.RED_ISARETI))
        self.assertIn("reddettiği fiyatlar sırayla: 239.00 TL (son red: Şampuan: birim kâr eşik altı)", oneri["gerekce"])
        self.assertIn("(239.00 + 269.00) ÷ 2 = 254.00 TL", oneri["gerekce"])
        self.assertEqual(fiyat["Şampuan"]["onerilen_fiyat_tl"], "254.00")
        self.assertTrue(fiyat["Şampuan"]["kaynak"].endswith("; ara_fiyat; reddedilen=239.00"))
        self.assertIn("Şampuan kampanya_test_et → ara fiyat 254.00 TL", zarf["gerekce"])
        self.assertEqual(fiyat["Saklama Kabı Seti"]["onerilen_fiyat_tl"], "724.00")  # fiyati_artir, dokunulmadı
        # 2. tur: ara fiyat da reddedildi, varsayılan üst sınır 2 → hak bitti, liste fiyatı korunur
        kod, zarf, cikti, fiyat = self.ajan2(self.red_yaz("tur-2.json", ["fiyat.satir[3].onerilen_fiyat_tl"]))
        oneri = self.eylem(cikti, "Şampuan")
        self.assertEqual((kod, oneri["eylem"]), (0, "fiyati_koru"))
        self.assertIn("reddettiği fiyatlar sırayla: 239.00 TL, 254.00 TL", oneri["gerekce"])
        self.assertIn("ara fiyat hakkı bitti", oneri["gerekce"])
        self.assertEqual(fiyat["Şampuan"]["onerilen_fiyat_tl"], "269.00")
        self.assertIn("liste_fiyati", fiyat["Şampuan"]["kaynak"])
        # 3. tur: liste fiyatı da reddedildi → öneri geri çekilir
        kod, zarf, cikti, fiyat = self.ajan2(self.red_yaz("tur-3.json", ["fiyat.satir[3].onerilen_fiyat_tl"]))
        self.assertEqual(kod, 0)
        self.assertNotIn("Şampuan", fiyat)
        self.assertIn("Saklama Kabı Seti", fiyat)
        self.assertTrue(self.eylem(cikti, "Şampuan")["gerekce"].startswith(a2.RED_ISARETI))
        iz = json.loads(sorted((self.tmp / "runs").glob("*-onay.json"))[-1].read_text(encoding="utf-8"))
        self.assertEqual(iz["ajan3_reddi"]["sorunlu_alanlar"], ["fiyat.satir[3].onerilen_fiyat_tl"])
        self.assertEqual(iz["ajan3_reddi"]["duzeltmeler"][0]["karar"], "geri_cek")

    def test_ust_sinir_buyukse_ara_fiyat_yeniden_ortalanir(self):
        self.ajan2(max_geri_gonderme=3)
        self.ajan2(self.red_yaz("tur-1.json", ["fiyat.satir[3].onerilen_fiyat_tl"]), 3)  # 254
        _, _, cikti, fiyat = self.ajan2(self.red_yaz("tur-2.json", ["fiyat.satir[3].onerilen_fiyat_tl"]), 3)
        self.assertEqual(fiyat["Şampuan"]["onerilen_fiyat_tl"], "261.50")  # (254 + 269) ÷ 2
        self.assertTrue(fiyat["Şampuan"]["kaynak"].endswith("; ara_fiyat; reddedilen=239.00|254.00"))
        _, _, cikti, fiyat = self.ajan2(self.red_yaz("tur-3.json", ["fiyat.satir[3].onerilen_fiyat_tl"]), 3)
        self.assertEqual(fiyat["Şampuan"]["onerilen_fiyat_tl"], "269.00")
        self.assertIn("239.00 TL, 254.00 TL, 261.50 TL", self.eylem(cikti, "Şampuan")["gerekce"])

    def test_onceki_tur_duzeltmesi_baska_urunun_reddinde_korunur(self):
        self.ajan2()
        self.ajan2(self.red_yaz("tur-1.json", ["fiyat.satir[3].onerilen_fiyat_tl"]))  # Şampuan → ara 254
        _, _, cikti, fiyat = self.ajan2(self.red_yaz("tur-2.json", ["fiyat.satir[2].onerilen_fiyat_tl"]))
        self.assertEqual(fiyat["Şampuan"]["onerilen_fiyat_tl"], "254.00")  # 1. tur ara fiyatı kaldı
        self.assertTrue(fiyat["Şampuan"]["kaynak"].endswith("; ara_fiyat; reddedilen=239.00"))
        # artırma fiyatı (724) reddedildi → aşağı doğru ara fiyat (724 + 639) ÷ 2
        self.assertEqual(fiyat["Saklama Kabı Seti"]["onerilen_fiyat_tl"], "681.50")
        self.assertEqual(self.eylem(cikti, "Saklama Kabı Seti")["eylem"], "fiyati_artir")

    def test_cekirdek_onceki_cikti_json_u_silerse_fiyat_dosyasindan_okunur(self):
        """Çekirdek Ajan 2 adımından önce ajan2-cikti.json'u silebilir (#152); fiyat CSV'si kalır."""
        self.ajan2()
        (self.tmp / "cikti.json").unlink()
        kod, zarf, cikti, fiyat = self.ajan2(self.red_yaz("tur-1.json", ["fiyat.satir[3].onerilen_fiyat_tl"]))
        self.assertEqual(fiyat["Şampuan"]["onerilen_fiyat_tl"], "254.00")
        (self.tmp / "cikti.json").unlink()
        kod, zarf, cikti, fiyat = self.ajan2(self.red_yaz("tur-2.json", ["fiyat.satir[3].onerilen_fiyat_tl"]))
        self.assertEqual(self.eylem(cikti, "Şampuan")["eylem"], "fiyati_koru")
        self.assertEqual(fiyat["Şampuan"]["onerilen_fiyat_tl"], "269.00")
        # 3. tur: JSON yine yok; Şampuan liste fiyatıyla yazılmıştı ve reddedildi → geri çekilir
        (self.tmp / "cikti.json").unlink()
        kod, zarf, cikti, fiyat = self.ajan2(self.red_yaz("tur-3.json", ["fiyat.satir[3].onerilen_fiyat_tl"]))
        self.assertEqual(kod, 0)
        self.assertNotIn("Şampuan", fiyat)
        self.assertIn("Saklama Kabı Seti", fiyat)
        # başka ürünün reddinde önceki ara fiyat JSON olmadan da korunur
        self.ajan2()
        (self.tmp / "cikti.json").unlink()
        self.ajan2(self.red_yaz("tur-4.json", ["fiyat.satir[3].onerilen_fiyat_tl"]))
        (self.tmp / "cikti.json").unlink()
        _, _, cikti, fiyat = self.ajan2(self.red_yaz("tur-5.json", ["fiyat.satir[2].onerilen_fiyat_tl"]))
        self.assertEqual(fiyat["Şampuan"]["onerilen_fiyat_tl"], "254.00")
        self.assertEqual(fiyat["Saklama Kabı Seti"]["onerilen_fiyat_tl"], "681.50")
        # JSON yine silinirse artırma yönü CSV'den (ara fiyat reddedilenin altında) okunur
        (self.tmp / "cikti.json").unlink()
        _, _, cikti, fiyat = self.ajan2(self.red_yaz("tur-6.json", ["fiyat.satir[3].onerilen_fiyat_tl"]))
        self.assertEqual(fiyat["Saklama Kabı Seti"]["onerilen_fiyat_tl"], "681.50")
        self.assertEqual(self.eylem(cikti, "Saklama Kabı Seti")["eylem"], "fiyati_artir")

    def test_fiyat_disi_red_yeniden_hesaplar_oneri_degismez(self):
        _, _, ilk, ilk_fiyat = self.ajan2()
        kod, zarf, cikti, fiyat = self.ajan2(self.red_yaz("tur-1.json", ["urunler[0].ciro", "iliskiler.urun_sayisi"]))
        self.assertEqual(kod, 0)
        self.assertEqual(cikti, ilk)
        self.assertEqual(fiyat, ilk_fiyat)
        self.assertIn("fiyat önerisinde değişiklik yok", zarf["gerekce"])

    def test_hedefi_ajan2_olmayan_ya_da_bozuk_zarf_kullanim_hatasi(self):
        for yol in (self.red_yaz("a1.json", ["girdi"], hedef="ajan1"), self.red_yaz("bos.json", []),
                    self.tmp / "yok.json"):
            with self.subTest(yol=yol.name), self.assertRaises(SystemExit) as cm:
                self.ajan2(yol)
            self.assertEqual(cm.exception.code, 1)

    def test_ajan3_ile_uctan_uca_red_ve_duzeltme(self):
        """Gerçek Ajan 3 betiği: kampanya fiyatı maliyetin altında → red ajan2 → düzeltme → onay."""
        maliyet = self.tmp / "maliyet.csv"
        maliyet.write_text("urun,birim_maliyet_tl,kaynak,uretim_zamani\n"
                           "Saklama Kabı Seti,400.00,sentetik_test,2026-11-29T17:00:00+03:00\n"
                           "Şampuan,250.00,sentetik_test,2026-11-29T17:00:00+03:00\n", encoding="utf-8")

        def ajan3():
            komut = [sys.executable, str(KOK / "src/ajan3_denetim.py"), "--girdi", str(self.tmp / "cikti.json"),
                     "--zarf", str(self.tmp / "zarf.json"), "--ajan1", str(ORNEK), "--ajan1_md5", a2.md5(ORNEK),
                     "--fiyat", str(self.tmp / "fiyat.csv"), "--maliyet", str(maliyet),
                     "--referans", "2026-11-29T18:30:00+03:00", "--rapor", str(self.tmp / "ara.json"),
                     "--nihai_rapor", str(self.tmp / "nihai.json"), "--cikis_zarf", str(self.tmp / "z3.json"),
                     "--iz_klasoru", str(self.tmp / "runs3"),
                     "--urun_listesi", str(boysuz_katalog_yaz(self.tmp))]
            kod = subprocess.run(komut, cwd=KOK, capture_output=True, text=True).returncode
            return kod, json.loads((self.tmp / "z3.json").read_text(encoding="utf-8"))

        self.ajan2()
        kod, z3 = ajan3()
        self.assertEqual((kod, z3["durum"], z3["hedef_ajan"]), (2, "red", "ajan2"))
        arsiv = self.tmp / "tur-1-red-ajan3-to-ajan2.json"
        arsiv.write_text((self.tmp / "z3.json").read_text(encoding="utf-8"), encoding="utf-8")
        self.assertEqual(self.ajan2(arsiv)[0], 0)
        kod, z3 = ajan3()
        self.assertEqual((kod, z3["durum"]), (0, "onay"))


class AyniBoyTest(unittest.TestCase):
    """#183: boyu yazan ürün yalnız aynı boydaki rakiplerle karşılaştırılır."""

    def setUp(self):
        with ORNEK.open(encoding="utf-8", newline="") as f:
            self.sablon = next(r for r in csv.DictReader(f) if r["bizim_urun"] == "Şampuan")
        with (KOK / "data/urun-listesi-web.csv").open(encoding="utf-8", newline="") as f:
            self.katalog = {r["urun"]: dict(r) for r in csv.DictReader(f)}

    def satirlar(self, boylar_fiyatlar):
        return [{**self.sablon, "birim_miktar": boy, "liste_fiyati": fiyat,
                 "urun_url": f"{self.sablon['urun_url']}?n={i}"} for i, (boy, fiyat) in enumerate(boylar_fiyatlar)]

    def isle(self, satirlar, boy, asgari=a2.ASGARI_AYNI_BOY_RAKIP):
        katalog = {**self.katalog, "Şampuan": {**self.katalog["Şampuan"], "birim_miktar": boy}}
        urunler, _, _ = a2.isleme(satirlar, katalog, KOK / "data/siparisler-web.csv", ORNEK,
                                  KOK / "data/urun-listesi-web.csv", REFERANS, asgari_rakip=asgari)
        return urunler[0]

    def test_boy_ayristir_birim_cevirir_ml_ile_gr_karismaz(self):
        self.assertEqual(a2.boy_ayristir("300 ml"), (Decimal("300"), "ml"))
        self.assertEqual(a2.boy_ayristir("0,5 L"), (Decimal("500"), "ml"))
        self.assertEqual(a2.boy_ayristir("1 kg"), (Decimal("1000"), "gr"))
        self.assertNotEqual(a2.boy_ayristir("50 ml"), a2.boy_ayristir("50 gr"))
        for metin in ("", "1 adet", "1 set (3 parça)", None):
            self.assertIsNone(a2.boy_ayristir(metin))

    def test_yalniz_ayni_boy_ortancaya_girer(self):
        """Issue örneğinin küçüğü: 300 ml ile 500 ml aynı ortancaya girmez."""
        veri = self.satirlar([("300 ml", "280.00"), ("300 ml", "284.00"), ("300 ml", "290.00"),
                              ("500 ml", "210.00"), ("500 ml", "219.00"), ("", "250.00")])
        u = self.isle(veri, "300 ml")
        self.assertEqual((u["rakip_medyan_fiyati"], u["kullanilan_rakip_sayisi"], u["elenen_rakip_sayisi"]),
                         (284.0, 3, 3))
        self.assertIn("300 ml boyunda 3 rakiple karşılaştırıldı (3 farklı ya da bilinmeyen boy elendi)",
                      u["oneri"]["gerekce"])
        secimler = [k["secim"] for k in u["kaynaklar"]]
        self.assertTrue(any("elendi: farklı boy (500 ml, bizim boy 300 ml)" in x for x in secimler))
        self.assertTrue(any("elendi: boy bilinmiyor" in x for x in secimler))
        u = self.isle(veri, "500 ml", asgari=2)
        self.assertEqual(u["rakip_medyan_fiyati"], 214.5)

    def test_ayni_boyda_az_rakip_veri_yetersiz(self):
        u = self.isle(self.satirlar([("300 ml", "280.00"), ("300 ml", "284.00"), ("500 ml", "219.00")]), "300 ml")
        self.assertEqual(u["oneri"]["eylem"], "veri_topla")
        self.assertIn("Veri yetersiz: 300 ml boyunda 2 geçerli rakip var, en az 3 gerekir", u["oneri"]["gerekce"])
        self.assertEqual(a2.onerilen_fiyatlar([u], "c.json", "k.csv", REFERANS), [])

    def test_boyu_yazmayan_urun_eskisi_gibi(self):
        u = self.isle(self.satirlar([("300 ml", "280.00"), ("500 ml", "219.00")]), "")
        self.assertEqual((u["kullanilan_rakip_sayisi"], u["rakip_medyan_fiyati"]), (2, 249.5))
        self.assertNotIn("boyunda", u["oneri"]["gerekce"])

    def test_asgari_rakip_sifir_kullanim_hatasi(self):
        with self.assertRaises(SystemExit) as cm:
            a2.main(["--girdi", str(ORNEK), "--asgari_rakip", "0"])
        self.assertEqual(cm.exception.code, 1)


class MaliyetGerekcesiTest(unittest.TestCase):
    """#184: maliyet girilmediyse kârlılık denetlenmez; girildiyse Ajan 3 denetler."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        boysuz_katalog(self)
        self.maliyet = self.tmp / "maliyet.csv"
        self.maliyet.write_text("urun,birim_maliyet_tl,kaynak,uretim_zamani\n"
                                "Saklama Kabı Seti,400.00,kullanici,2026-11-29T17:00:00+03:00\n"
                                "Şampuan,200.00,kullanici,2026-11-29T17:00:00+03:00\n", encoding="utf-8")

    def ajan2(self, *ek):
        argv = ["--girdi", str(ORNEK), "--referans", REFERANS, "--cikti", str(self.tmp / "c.json"),
                "--zarf", str(self.tmp / "z.json"), "--fiyat", str(self.tmp / "f.csv"),
                "--iz_klasoru", str(self.tmp / "runs"), *ek]
        self.assertEqual(a2.main(argv), 0)
        return {u["urun"]: u["oneri"] for u in json.loads((self.tmp / "c.json").read_text(encoding="utf-8"))["urunler"]}

    def ajan3(self, maliyet=True):
        komut = [sys.executable, str(KOK / "src/ajan3_denetim.py"), "--girdi", str(self.tmp / "c.json"),
                 "--zarf", str(self.tmp / "z.json"), "--ajan1", str(ORNEK), "--ajan1_md5", a2.md5(ORNEK),
                 "--fiyat", str(self.tmp / "f.csv"), "--referans", "2026-11-29T18:30:00+03:00",
                 "--rapor", str(self.tmp / "ara.json"), "--nihai_rapor", str(self.tmp / "nihai.json"),
                 "--cikis_zarf", str(self.tmp / "z3.json"), "--iz_klasoru", str(self.tmp / "runs3"),
                 "--urun_listesi", str(boysuz_katalog_yaz(self.tmp))]
        if maliyet:
            komut += ["--maliyet", str(self.maliyet)]
        return subprocess.run(komut, cwd=KOK, capture_output=True, text=True).returncode

    def test_maliyet_yoksa_kar_iddiasi_yok(self):
        oneriler = self.ajan2()
        for ad in ("Saklama Kabı Seti", "Şampuan"):
            self.assertEqual(oneriler[ad]["kar_durumu"], "maliyet_eksik")
            self.assertTrue(oneriler[ad]["gerekce"].endswith(a2.MALIYET_YOK))
        self.assertNotIn("Maliyet", oneriler["Masa Lambası"]["gerekce"])  # veri_topla: fiyat önerisi yok

    def test_maliyet_varsa_denetim_bekliyor_ve_ajan3_onaylar(self):
        oneriler = self.ajan2("--maliyet", str(self.maliyet))
        self.assertEqual(oneriler["Şampuan"]["kar_durumu"], "denetim_bekliyor")
        self.assertTrue(oneriler["Şampuan"]["gerekce"].endswith(a2.MALIYET_VAR))
        self.assertEqual(oneriler["Masa Lambası"]["kar_durumu"], "maliyet_eksik")
        self.assertEqual(self.ajan3(), 0)
        iz = json.loads(next((self.tmp / "runs").glob("*-onay.json")).read_text(encoding="utf-8"))
        self.assertIn(a2.goreli(self.maliyet), iz["girdiler"])

    def test_bozuk_maliyet_dosyasi_kullanim_hatasi(self):
        bozuk = self.tmp / "bozuk.csv"
        bozuk.write_text("urun,fiyat\nX,1\n", encoding="utf-8")
        for yol in (bozuk, self.tmp / "yok.csv"):
            with self.subTest(yol=yol.name), self.assertRaises(SystemExit) as cm:
                a2.main(["--girdi", str(ORNEK), "--maliyet", str(yol)])
            self.assertEqual(cm.exception.code, 1)


class UcYonluKararTest(unittest.TestCase):
    """#185: artır / koru / düşür, eşik ±%10, tam %10'da koru."""

    def eylem(self, fark):
        return a2.oneri("Nemlendirici", None if fark is None else Decimal(fark), 7, 1)["eylem"]

    def test_uc_karar_ve_sinirlar(self):
        for fark, beklenen in [("-16.82", "fiyati_artir"), ("-10.01", "fiyati_artir"), ("-10", "fiyati_koru"),
                               ("-3.58", "fiyati_koru"), ("0", "fiyati_koru"), ("10", "fiyati_koru"),
                               ("10.01", "kampanya_test_et"), ("65.61", "kampanya_test_et"), (None, "veri_topla")]:
            with self.subTest(fark=fark):
                self.assertEqual(self.eylem(fark), beklenen)

    def test_artir_gerekcesi_farki_ve_rakip_sayisini_yazar(self):
        o = a2.oneri("Nemlendirici", Decimal("-16.82"), 7, 1)
        self.assertIn("%16.82 düşük (7 rakibe bakıldı)", o["gerekce"])
        self.assertIn("rakip medyanını geçmez", o["gerekce"])

    def test_ajan3_artir_fiyatini_listeden_yuksek_medyandan_yuksek_olmayan_ister(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("a3", KOK / "src/ajan3_denetim.py")
        a3 = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(a3)
        oneri = {"Nemlendirici": ("fiyati_artir", Decimal("559.00"), Decimal("672.00"))}
        maliyet = {"Nemlendirici": {"deger": Decimal("300.00"), "kaynak": "test", "uretim_zamani": REFERANS}}

        def denetle(fiyat):
            f = {"Nemlendirici": {"satir": 2, "deger": Decimal(fiyat), "kaynak": "test", "uretim_zamani": REFERANS}}
            return a3.kar_denetimi(oneri, f, [], maliyet, [])

        self.assertEqual(len(denetle("672.00")[0]), 1)
        for fiyat in ("559.00", "672.01"):
            with self.subTest(fiyat=fiyat), self.assertRaises(a3.Red):
                denetle(fiyat)

    def test_masa_lambasi_artir_olmaz(self):
        self.assertEqual(a2.oneri("Masa Lambası", Decimal("-42.92"), 3, 0)["eylem"], "veri_topla")

    def test_artir_fiyati_listeden_yuksek_medyani_gecmez(self):
        u = {"urun": "Nemlendirici", "bizim_liste_fiyati": 559.0, "rakip_medyan_fiyati": 672.0,
             "oneri": {"eylem": "fiyati_artir"}}
        s = a2.onerilen_fiyatlar([u], "c.json", "k.csv", REFERANS)
        self.assertEqual(s[0]["onerilen_fiyat_tl"], "672.00")
        self.assertTrue(559 < float(s[0]["onerilen_fiyat_tl"]) <= 672)


class AraFiyatTest(unittest.TestCase):
    """#186: red sonrası reddedilen fiyat ile liste fiyatının ortası denenir."""

    RED = {"durum": "red", "hedef_ajan": "ajan2", "sorunlu_alanlar": ["fiyat.satir[2].onerilen_fiyat_tl"],
           "gerekce": "1 alanda denetim düştü: Parfüm: 799.00 − 839.30 = -40.30 TL, birim kâr 0 TL'nin üstünde değil."}

    def parfum(self):
        return [{"urun": "Parfüm", "bizim_liste_fiyati": 1199.0, "rakip_medyan_fiyati": 799.0,
                 "oneri": {"eylem": "kampanya_test_et", "gerekce": "Liste fiyatımız yüksek.",
                           "kar_durumu": "maliyet_eksik"}}]

    def tur(self, onceki_fiyat, reddedilen, max_geri_gonderme=2):
        eylemler, satir = {"Parfüm": "kampanya_test_et"}, {2: "Parfüm"}
        duzeltilmis = {"Parfüm"} if reddedilen else set()
        plan, red, _ = a2.duzeltme_plani(self.RED, eylemler, duzeltilmis, satir,
                                         {"Parfüm": (Decimal(onceki_fiyat), [Decimal(f) for f in reddedilen])},
                                         max_geri_gonderme)
        urunler = self.parfum()
        geri, ara, adimlar = a2.duzeltmeyi_uygula(urunler, plan, red, self.RED["gerekce"], max_geri_gonderme)
        fiyatlar = a2.onerilen_fiyatlar(urunler, "cikti.json", "urun.csv", REFERANS, geri, ara)
        return urunler[0]["oneri"], fiyatlar, adimlar

    def test_issue_ornegi_799_red_999_denenir(self):
        oneri, fiyatlar, adimlar = self.tur("799.00", [])
        self.assertEqual(oneri["eylem"], "kampanya_test_et")
        self.assertEqual(fiyatlar[0]["onerilen_fiyat_tl"], "999.00")
        self.assertIn("799.00 TL (son red: Parfüm: 799.00 − 839.30 = -40.30 TL", oneri["gerekce"])
        self.assertIn("(799.00 + 1199.00) ÷ 2 = 999.00 TL", oneri["gerekce"])
        self.assertEqual(adimlar[0]["reddedilen_fiyatlar"], [799.0])
        # 999 kâr eşiğini geçer (999 − 839,30 > 0): gerçek Ajan 3 denetimi
        a3_kalemler, _ = self._ajan3_kar(fiyatlar[0]["onerilen_fiyat_tl"])
        self.assertEqual(len(a3_kalemler), 1)

    def _ajan3_kar(self, fiyat):
        import importlib.util
        spec = importlib.util.spec_from_file_location("a3", KOK / "src/ajan3_denetim.py")
        a3 = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(a3)
        kalemler, eksikler = a3.kar_denetimi({"Parfüm": ("kampanya_test_et", Decimal("1199.00"))},
                                             {"Parfüm": {"satir": 2, "deger": Decimal(fiyat), "kaynak": "test",
                                                         "uretim_zamani": REFERANS}}, [],
                                             {"Parfüm": {"deger": Decimal("839.30"), "kaynak": "test",
                                                         "uretim_zamani": REFERANS}}, [])
        return kalemler, eksikler

    def test_799_ajan3_reddeder(self):
        with self.assertRaises(Exception) as cm:
            self._ajan3_kar("799.00")
        self.assertEqual(type(cm.exception).__name__, "Red")
        self.assertIn("birim kâr", str(cm.exception.gerekce))

    def test_hak_bitince_liste_fiyati_ve_gerekce(self):
        oneri, fiyatlar, _ = self.tur("999.00", ["799.00"])
        self.assertEqual(oneri["eylem"], "fiyati_koru")
        self.assertEqual(fiyatlar[0]["onerilen_fiyat_tl"], "1199.00")
        self.assertIn("799.00 TL, 999.00 TL", oneri["gerekce"])
        self.assertIn("ara fiyat hakkı bitti", oneri["gerekce"])

    def test_surekli_red_sonsuz_donguye_girmez(self):
        """Üst sınır çok büyük olsa da orta nokta liste fiyatına yaklaşınca liste fiyatı korunur."""
        fiyat, reddedilen = Decimal("799.00"), []
        for tur in range(1, 60):
            oneri, fiyatlar, _ = self.tur(str(fiyat), [str(f) for f in reddedilen], max_geri_gonderme=1000)
            if oneri["eylem"] == "fiyati_koru":
                break
            reddedilen.append(fiyat)
            yeni = Decimal(fiyatlar[0]["onerilen_fiyat_tl"])
            self.assertTrue(fiyat < yeni < Decimal("1199.00"))
            fiyat = yeni
        self.assertEqual(oneri["eylem"], "fiyati_koru")
        self.assertLess(tur, 20)
        self.assertEqual(fiyatlar[0]["onerilen_fiyat_tl"], "1199.00")
        self.assertIn("liste fiyatına çok yakın", oneri["gerekce"])

    def test_max_geri_gonderme_sifir_kullanim_hatasi(self):
        with self.assertRaises(SystemExit) as cm:
            a2.main(["--girdi", str(ORNEK), "--max_geri_gonderme", "0"])
        self.assertEqual(cm.exception.code, 1)


class KonsolKodlamaTest(unittest.TestCase):
    """Windows konsolu UTF-8 değilken (cp1252) ekrana → yazmak çökmemeli (#158)."""

    def calistir(self, girdi, referans, kodlama):
        import os
        import subprocess
        tmp = Path(tempfile.mkdtemp())
        env = dict(os.environ, PYTHONIOENCODING=kodlama)
        return subprocess.run(
            [sys.executable, str(KOK / "src/ajan2_analiz.py"), "--girdi", str(girdi), "--referans", referans,
             "--cikti", str(tmp / "c.json"), "--zarf", str(tmp / "z.json"), "--fiyat", str(tmp / "f.csv"),
             "--iz_klasoru", str(tmp / "r")], cwd=KOK, env=env, capture_output=True)

    def test_onay_ve_red_satiri_dar_konsolda_dogru_cikis_koduyla_biter(self):
        for kodlama in ("cp1252", "ascii"):
            with self.subTest(kodlama=kodlama):
                onay = self.calistir(ORNEK, REFERANS, kodlama)
                self.assertEqual(onay.returncode, 0, onay.stderr.decode("utf-8", "replace"))
                self.assertIn("ONAY → ajan3".encode("utf-8"), onay.stdout)
                red = self.calistir(ORNEK, "2026-12-30T12:00:00+03:00", kodlama)  # 72 saat aşıldı
                self.assertEqual(red.returncode, 2, red.stderr.decode("utf-8", "replace"))
                self.assertIn("RED → ajan1".encode("utf-8"), red.stdout)

    def test_kullanim_hatasi_turkce_harflerle_cokmeden_1_ile_cikar(self):
        sonuc = self.calistir(ORNEK, "tarih-degil", "ascii")
        self.assertEqual(sonuc.returncode, 1)
        self.assertIn("saat dilimli ISO 8601".encode("utf-8"), sonuc.stderr)


def boysuz_katalog_yaz(klasor):
    """Ajan 3 bağımsız bir süreçtir; Ajan 2'nin kendi içindeki katalog yaması ona ulaşmaz. Ajan 3 de #183'ten
    beri boyu ürün listesinden okur, bu yüzden örnek (boysuz) Ajan 1 verisiyle çalışan uçtan uca testlere
    birim_miktar'ı boşaltılmış, aynı adlı (urun-listesi-web.csv) bir kopya `--urun_listesi` ile verilir."""
    with (KOK / "data/urun-listesi-web.csv").open(encoding="utf-8", newline="") as f:
        okuyucu = csv.DictReader(f)
        alanlar, satirlar = list(okuyucu.fieldnames), list(okuyucu)
    if "birim_miktar" not in alanlar:
        alanlar.append("birim_miktar")
    yol = Path(klasor) / "liste/urun-listesi-web.csv"
    yol.parent.mkdir(parents=True, exist_ok=True)
    with yol.open("w", encoding="utf-8", newline="") as f:
        yazici = csv.DictWriter(f, alanlar, lineterminator="\n")
        yazici.writeheader()
        yazici.writerows({**s, "birim_miktar": ""} for s in satirlar)
    return yol


if __name__ == "__main__":
    unittest.main()
