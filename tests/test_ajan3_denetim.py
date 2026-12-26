"""Ajan 3 denetim kodu testleri (#116). Bütün girdiler sentetik test verisidir.

python3 -m unittest discover -s tests -p 'test_ajan3_denetim.py'
"""

import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "src"))
import ajan3_denetim as a3  # noqa: E402

def katalog_yaz(yol, boylar=None):
    """data/urun-listesi-web.csv'nin kopyası; birim_miktar yalnız `boylar` ile verilir. Sentetik örnek veri
    (ornek-ajan1.csv) gerçek ürün listesindeki boylarla uyumlu değildir; boy kuralı testleri kendi boyunu verir."""
    with (KOK / "data/urun-listesi-web.csv").open(encoding="utf-8", newline="") as f:
        okuyucu = csv.DictReader(f)
        alanlar = list(okuyucu.fieldnames)
        satirlar = list(okuyucu)
    if "birim_miktar" not in alanlar:
        alanlar.append("birim_miktar")
    Path(yol).parent.mkdir(parents=True, exist_ok=True)
    with Path(yol).open("w", encoding="utf-8", newline="") as f:
        yazici = csv.DictWriter(f, alanlar, lineterminator="\n")
        yazici.writeheader()
        for satir in satirlar:
            satir["birim_miktar"] = (boylar or {}).get(satir["urun"], "")
            yazici.writerow(satir)
    return Path(yol)


REFERANS = "2026-11-29T18:00:00+03:00"
URETIM = "2026-11-29T17:00:00+03:00"


class Ajan3Test(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        self.tmp = Path(gecici.name)
        with (KOK / "data/ornek-ajan1.csv").open(encoding="utf-8", newline="") as f:
            self.satirlar = list(csv.DictReader(f))
        self.veri = json.loads((KOK / "data/ajan2-cikti-ornek.json").read_text(encoding="utf-8"))
        self.zarf = json.loads((KOK / "data/ajan2-zarf-ornek.json").read_text(encoding="utf-8"))

    def tablo(self, ad, deger_alani, satirlar):
        """satirlar: (urun, deger) ya da (urun, deger, kaynak, zaman). None → dosya verilmez."""
        if satirlar is None:
            return None
        yol = self.tmp / ad
        with yol.open("w", encoding="utf-8", newline="") as f:
            yazici = csv.writer(f, lineterminator="\n")
            yazici.writerow(["urun", deger_alani, "kaynak", "uretim_zamani"])
            for s in satirlar:
                yazici.writerow(s if len(s) == 4 else (*s, "sentetik_test:birim", URETIM))
        return yol

    def calistir(self, referans=REFERANS, fiyat=None, maliyet=None, md5=None, canli=None, ek=()):
        ajan1, girdi, zarf = self.tmp / "a1.csv", self.tmp / "a2.json", self.tmp / "a2-zarf.json"
        with ajan1.open("w", encoding="utf-8", newline="") as f:
            yazici = csv.DictWriter(f, list(self.satirlar[0]), lineterminator="\n")
            yazici.writeheader()
            yazici.writerows(self.satirlar)
        girdi.write_text(json.dumps(self.veri, ensure_ascii=False), encoding="utf-8")
        zarf.write_text(json.dumps(self.zarf, ensure_ascii=False), encoding="utf-8")
        argv = ["--girdi", str(girdi), "--zarf", str(zarf), "--ajan1", str(ajan1),
                "--ajan1_md5", md5 or hashlib.md5(ajan1.read_bytes()).hexdigest(),
                "--rapor", str(self.tmp / "rapor.json"), "--nihai_rapor", str(self.tmp / "nihai.json"),
                "--cikis_zarf", str(self.tmp / "zarf.json"), "--iz_klasoru", str(self.tmp / "runs")]
        for secenek, yol in (("--fiyat", self.tablo("fiyat.csv", "onerilen_fiyat_tl", fiyat)),
                             ("--maliyet", self.tablo("maliyet.csv", "birim_maliyet_tl", maliyet))):
            if yol:
                argv += [secenek, str(yol)]
        if canli is not None:
            argv += ["--canli_kontrol", str(self.canli_tablosu(canli))]
        if referans:
            argv += ["--referans", referans]
        argv += ["--urun_listesi", str(katalog_yaz(self.tmp / "liste/urun-listesi-web.csv", getattr(self, "boylar", None)))]
        return a3.main(argv + list(ek))

    def canli_tablosu(self, satirlar):
        """satirlar: (urun, urun_url, sayfa_fiyati, kaynak, zaman)."""
        yol = self.tmp / "canli.csv"
        with yol.open("w", encoding="utf-8", newline="") as f:
            yazici = csv.writer(f, lineterminator="\n")
            yazici.writerow(a3.CANLI_ALANLARI)
            yazici.writerows(satirlar)
        return yol

    def gercek_veri(self):
        """Sentetik örneği 'gerçek veri' biçimine çevirir (ağ isteği yok). Çekim zamanını döner."""
        gecici = tempfile.TemporaryDirectory(dir=KOK / "tests")  # gerçek veride CSV repo içinde olmalı
        self.addCleanup(gecici.cleanup)
        self.tmp = Path(gecici.name)
        simdi = datetime.now(a3.TR).replace(microsecond=0)
        cekim = (simdi - timedelta(hours=2)).isoformat()
        yeni_adres = {}
        for satir in self.satirlar:
            eski = satir["urun_url"]
            satir["urun_url"] = yeni_adres[eski] = (eski.replace("ikea.example", "ikea.com.tr")
                                                    .replace("koctas.example", "koctas.com.tr")
                                                    .replace("gratis.example", "gratis.com"))
            satir["cekilme_zamani"], satir["arac"] = cekim, "playwright"
        self.veri["veri_turu"] = "web_ve_sentetik_siparis"
        for urun in self.veri["urunler"]:
            for kayit in urun["kaynaklar"]:
                if kayit["kaynak"] in yeni_adres:
                    kayit.update(kaynak=yeni_adres[kayit["kaynak"]], uretim_zamani=cekim)
        return simdi

    def sampuan_kontrolu(self, an, **degisen):
        satir = next(s for s in self.satirlar if s["bizim_urun"] == "Şampuan")
        kayit = {"urun": "Şampuan", "urun_url": satir["urun_url"], "sayfa_fiyati_tl": "239.00",
                 "kaynak": "sentetik_test:elle-kontrol", "uretim_zamani": an.isoformat()}
        kayit.update(degisen)
        return tuple(kayit[a] for a in a3.CANLI_ALANLARI)

    def oku(self, ad):
        yol = self.tmp / ad
        return json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else None

    def red_bekle(self, hedef, alan, **girdiler):
        self.assertEqual(self.calistir(**girdiler), 2)
        zarf = self.oku("zarf.json")
        self.assertEqual((zarf["durum"], zarf["hedef_ajan"]), ("red", hedef))
        self.assertIn(alan, zarf["sorunlu_alanlar"])
        self.assertIsNone(self.oku("rapor.json"))
        self.assertIsNone(self.oku("nihai.json"))

    def beklemede_bekle(self, neden, **girdiler):
        self.assertEqual(self.calistir(**girdiler), 3)
        self.assertIn(neden, self.oku("rapor.json")["bekleme_nedeni"])
        self.assertIsNone(self.oku("zarf.json"))
        self.assertIsNone(self.oku("nihai.json"))

    def test_kar_esigi_gecince_nihai_rapor_ve_onay_zarfi(self):
        self.assertEqual(self.calistir(fiyat=[("Şampuan", "250.00")], maliyet=[("Şampuan", "220.00")]), 0)
        zarf, rapor = self.oku("zarf.json"), self.oku("nihai.json")
        self.assertEqual((zarf["durum"], zarf["hedef_ajan"], zarf["sorunlu_alanlar"]), ("onay", None, []))
        self.assertEqual(rapor["zarf"], zarf)
        self.assertEqual([u["urun"] for u in rapor["urunler"]], ["Şampuan"])
        kalem = rapor["urunler"][0]
        self.assertEqual((kalem["birim_kar_tl"], kalem["esik_tl"], kalem["karar"]), (30.0, 0.0, "onay"))
        self.assertEqual(len(rapor["ajan1_csv"]["md5"]), 32)
        self.assertEqual(rapor["yapilmayan_kontroller"], [a3.CANLI])
        self.assertIsNone(self.oku("rapor.json"))
        self.assertEqual(len(list((self.tmp / "runs").glob("*-onay.json"))), 1)

    def test_ayni_urunde_tekrar_eden_adres_ajan1e_doner(self):
        self.satirlar.append(dict(self.satirlar[0]))
        self.red_bekle("ajan1", f"satir[{len(self.satirlar) + 1}].urun_url")
        self.assertEqual(self.oku("zarf.json")["sorunlu_alanlar"], [f"satir[{len(self.satirlar) + 1}].urun_url"])

    def test_farkli_urunde_ayni_adres_kabul_edilir(self):
        a = self.satirlar[0]
        no, b = next((n, s) for n, s in enumerate(self.satirlar, 2) if s["bizim_urun"] != a["bizim_urun"])
        for urun in self.veri["urunler"]:
            for kayit in urun["kaynaklar"]:
                if kayit["kaynak"] == b["urun_url"] and f"satır {no};" in kayit["secim"]:
                    kayit["kaynak"] = a["urun_url"]
        b["urun_url"], b["rakip_site"] = a["urun_url"], a["rakip_site"]
        self.assertEqual(self.calistir(), 3)  # red yok; fiyat ve maliyet verilmediği için beklemede

    def test_sifir_ve_negatif_kar_ajan2ye_doner_ve_tum_alanlar_listelenir(self):
        fiyat = [("Şampuan", "220.00"), ("Masa Lambası", "100.00")]
        maliyet = [("Şampuan", "220.00"), ("Masa Lambası", "150.00")]
        self.red_bekle("ajan2", "fiyat.satir[2].onerilen_fiyat_tl", fiyat=fiyat, maliyet=maliyet)
        self.assertIn("fiyat.satir[3].onerilen_fiyat_tl", self.oku("zarf.json")["sorunlu_alanlar"])

    def test_bir_kurus_kar_onaylanir(self):
        self.assertEqual(self.calistir(fiyat=[("Şampuan", "220.01")], maliyet=[("Şampuan", "220.00")]), 0)

    def test_md5_uyusmazsa_ajan1e_doner(self):
        self.red_bekle("ajan1", "ajan1_csv.md5", md5="0" * 32)

    def test_maliyet_dosyasi_yoksa_kar_denetlenmeden_onay_verilir(self):
        self.assertEqual(self.calistir(fiyat=[("Şampuan", "250.00")]), 0)
        rapor, zarf = self.oku("nihai.json"), self.oku("zarf.json")
        self.assertEqual((zarf["durum"], rapor["kar_denetimi"], rapor["maliyet_dosyasi"]), ("onay", "yapilmadi", None))
        self.assertIn(a3.MALIYET_YOK_NOTU, zarf["gerekce"])
        self.assertIn(a3.MALIYET_YOK_NOTU, rapor["kar_denetimi_notu"])
        self.assertNotIn("kâr eşiği", rapor["gecen_kontroller"])
        self.assertTrue(any("kâr eşiği" in k for k in rapor["yapilmayan_kontroller"]))
        kalem = rapor["urunler"][0]
        self.assertEqual((kalem["urun"], kalem["kar_denetimi"]), ("Şampuan", "yapilmadi"))
        for alan in ("birim_maliyet_tl", "birim_kar_tl", "esik_tl", "maliyet_kaynagi"):
            self.assertNotIn(alan, kalem)  # TL kâr görünmez

    def test_maliyetsiz_onayda_eyleme_uymayan_fiyat_yine_red(self):
        self.red_bekle("ajan2", "fiyat.satir[2].onerilen_fiyat_tl", fiyat=[("Şampuan", "270.00")])

    def test_maliyetsiz_onayda_veri_topla_urunu_onaylanmaz(self):
        self.beklemede_bekle("Masa Lambası için Ajan 2 eylemi veri_topla", fiyat=[("Masa Lambası", "500.00")])

    def test_maliyet_kismen_girildiyse_yalniz_girilen_urun_denetlenir(self):
        self.assertEqual(self.calistir(fiyat=[("Şampuan", "250.00"), ("Saklama Kabı Seti", "639.00")],
                                       maliyet=[("Şampuan", "220.00")]), 0)
        rapor = self.oku("nihai.json")
        kalemler = {k["urun"]: k for k in rapor["urunler"]}
        self.assertEqual(kalemler["Şampuan"]["kar_denetimi"], "yapildi")
        self.assertEqual(kalemler["Şampuan"]["birim_kar_tl"], 30.0)
        self.assertEqual(kalemler["Saklama Kabı Seti"]["kar_denetimi"], "yapilmadi")
        self.assertNotIn("birim_kar_tl", kalemler["Saklama Kabı Seti"])
        self.assertEqual(rapor["kar_denetimi"], "kismen")
        self.assertIn("kâr eşiği", rapor["gecen_kontroller"])
        self.assertIn("Saklama Kabı Seti", rapor["kar_denetimi_notu"])

    def test_maliyetli_urun_zararina_fiyatta_maliyetsiz_urun_onay_olsa_da_red(self):
        self.red_bekle("ajan2", "fiyat.satir[2].onerilen_fiyat_tl",
                       fiyat=[("Şampuan", "200.00"), ("Saklama Kabı Seti", "639.00")],
                       maliyet=[("Şampuan", "220.00")])

    def test_fiyat_yoksa_beklemede(self):
        self.beklemede_bekle("önerilen fiyat girdisi yok", maliyet=[("Şampuan", "220.00")])

    def test_bos_fiyat_dosyasi_onay_uretmez(self):
        self.beklemede_bekle("önerilen fiyat girdisi yok", fiyat=[], maliyet=[("Şampuan", "220.00")])

    def test_veri_topla_urununa_fiyat_verilirse_kismi_onay_yok(self):
        self.beklemede_bekle("Masa Lambası için Ajan 2 eylemi veri_topla",
                             fiyat=[("Şampuan", "250.00"), ("Masa Lambası", "500.00")],
                             maliyet=[("Şampuan", "220.00")])

    def test_gecersiz_maliyet_onay_uretmez(self):
        durumlar = [[("Şampuan", "-1")], [("Şampuan", "NaN")], [("Şampuan", "220.001")],
                    [("Şampuan", "220", "", URETIM)], [("Şampuan", "220", "k", "2026-11-29T17:00:00")],
                    [("Şampuan", "220"), ("Şampuan", "10")]]
        for maliyet in durumlar:
            with self.subTest(maliyet=maliyet):
                self.beklemede_bekle("maliyet", fiyat=[("Şampuan", "250.00")], maliyet=maliyet)

    def test_gecersiz_fiyat_ve_bilinmeyen_urun_ajan2ye_doner(self):
        maliyet = [("Şampuan", "220.00")]
        self.red_bekle("ajan2", "fiyat.satir[2].onerilen_fiyat_tl", fiyat=[("Şampuan", "0")], maliyet=maliyet)
        self.red_bekle("ajan2", "fiyat.satir[2].urun", fiyat=[("Olmayan", "250.00")], maliyet=maliyet)

    def test_denetim_bekliyor_yalniz_maliyet_varsa_kabul_edilir(self):
        self.veri["urunler"][2]["oneri"]["kar_durumu"] = "denetim_bekliyor"
        self.assertEqual(self.calistir(fiyat=[("Şampuan", "250.00")], maliyet=[("Şampuan", "220.00")]), 0)
        self.red_bekle("ajan2", "urunler[2].oneri.kar_durumu")

    def test_kaynak_ve_hesap_hatasi_kardan_once_gelir(self):
        girdi = dict(fiyat=[("Şampuan", "200.00")], maliyet=[("Şampuan", "220.00")])
        self.veri["urunler"][0]["ciro"] += 1
        self.red_bekle("ajan2", "urunler[0].ciro", **girdi)
        self.satirlar[0]["para_birimi"] = "USD"
        self.red_bekle("ajan1", "satir[2].para_birimi", **girdi)

    def test_onceki_onay_sonraki_redde_silinir(self):
        girdi = dict(fiyat=[("Şampuan", "250.00")], maliyet=[("Şampuan", "220.00")])
        self.assertEqual(self.calistir(**girdi), 0)
        self.red_bekle("ajan1", "ajan1_csv.md5", md5="0" * 32, **girdi)
        self.assertEqual(self.oku("zarf.json")["durum"], "red")

    def test_dogru_girdi_beklemede_kalir_onay_uretmez(self):
        self.assertEqual(self.calistir(), 3)
        self.assertEqual(self.oku("rapor.json")["durum"], "beklemede")
        self.assertIsNone(self.oku("zarf.json"))
        self.assertEqual(len(list((self.tmp / "runs").glob("*-beklemede.json"))), 1)

    def test_isaretlenmemis_bant_disi_satir_medyana_girmez(self):
        self.satirlar[1]["elendi"] = ""  # 1499 TL > 3 x 399 TL
        self.assertEqual(self.calistir(), 3)

    def test_bant_siniri_medyana_dahildir(self):
        self.satirlar[1].update(elendi="", liste_fiyati="1197.00", ham_fiyat_metni="₺1.197,00")
        self.red_bekle("ajan2", "urunler[0].rakip_medyan_fiyati")

    def test_try_disi_para_birimi_ajan1e_doner(self):
        self.satirlar[0]["para_birimi"] = "USD"
        self.red_bekle("ajan1", "satir[2].para_birimi")

    def test_degistirilmis_medyan_ajan2ye_doner(self):
        self.veri["urunler"][0]["rakip_medyan_fiyati"] += 1
        self.red_bekle("ajan2", "urunler[0].rakip_medyan_fiyati")

    def test_degistirilmis_iliski_ajan2ye_doner(self):
        self.veri["iliskiler"]["pearson_fark_adet"] = 0.5
        self.red_bekle("ajan2", "iliskiler.pearson_fark_adet")

    def test_eksik_kaynak_ajan2ye_doner(self):
        self.veri["urunler"][0]["kaynaklar"].pop()
        self.red_bekle("ajan2", "urunler[0].kaynaklar")

    def test_maliyetsiz_kar_iddiasi_reddedilir(self):
        self.veri["urunler"][1]["oneri"]["kar_durumu"] = "denetim_bekliyor"
        self.red_bekle("ajan2", "urunler[1].oneri.kar_durumu")

    def test_sonlu_olmayan_sayi_reddedilir(self):
        self.veri["urunler"][0]["ciro"] = float("nan")
        self.red_bekle("ajan2", "girdi")

    def test_ajan2_red_zarfi_kabul_edilmez(self):
        self.zarf["durum"] = "red"
        self.red_bekle("ajan2", "girdi")

    def test_ham_fiyat_izi_ajan1e_doner(self):
        self.satirlar[0]["ham_fiyat_metni"] = "₺701,00"
        self.red_bekle("ajan1", "satir[2].ham_fiyat_metni")

    def test_baska_alan_adi_ajan1e_doner(self):
        self.satirlar[0]["urun_url"] = "https://ikea.example.com/urun/lamba-a"
        self.red_bekle("ajan1", "satir[2].urun_url")

    def test_bauhaus_alan_adi_kabul_edilir_baskasi_reddedilir(self):
        self.assertTrue(a3.alan_adi_uyumlu({"rakip_site": "Bauhaus", "urun_url": "https://www.bauhaus.com.tr/urun/x", "arac": "playwright"}))
        self.assertFalse(a3.alan_adi_uyumlu({"rakip_site": "Bauhaus", "urun_url": "https://www.ikea.com.tr/urun/x", "arac": "playwright"}))
        self.assertFalse(a3.alan_adi_uyumlu({"rakip_site": "Bauhaus", "urun_url": "https://kotubauhaus.com.tr/urun/x", "arac": "playwright"}))

    def test_bayat_veri_ajan1e_doner(self):
        self.assertEqual(self.calistir("2026-12-01T12:00:00+03:00"), 2)
        zarf = self.oku("zarf.json")
        self.assertEqual(zarf["hedef_ajan"], "ajan1")
        self.assertIn("satir[2].cekilme_zamani", zarf["sorunlu_alanlar"])

    def test_iki_ajan_da_hataliysa_once_ajan1(self):
        self.satirlar[0]["liste_fiyati"] = "NaN"
        self.veri["urunler"][0]["ciro"] = 1
        self.red_bekle("ajan1", "satir[2].liste_fiyati")

    def test_gercek_veride_referans_kullanilamaz_ve_eski_sonuc_silinir(self):
        self.assertEqual(self.calistir(), 3)
        for satir in self.satirlar:
            satir["arac"] = "playwright"
        with self.assertRaises(SystemExit) as hata:
            self.calistir()
        self.assertEqual(hata.exception.code, 1)
        self.assertIsNone(self.oku("rapor.json"))
        self.assertIsNone(self.oku("zarf.json"))


    def test_veri_topla_urunu_kar_yeterli_olsa_da_beklemede(self):
        self.beklemede_bekle("Masa Lambası için Ajan 2 eylemi veri_topla",
                             fiyat=[("Şampuan", "250.00"), ("Masa Lambası", "1000.00")],
                             maliyet=[("Şampuan", "220.00"), ("Masa Lambası", "1.00")])

    def test_veri_topla_urununde_esik_alti_kar_yine_red(self):
        self.red_bekle("ajan2", "fiyat.satir[2].onerilen_fiyat_tl",
                       fiyat=[("Masa Lambası", "100.00")], maliyet=[("Masa Lambası", "150.00")])

    def test_bozuk_adres_cokmeden_ajan1e_doner(self):
        self.satirlar[0]["urun_url"] = "https://[bozuk"
        self.red_bekle("ajan1", "satir[2].urun_url")

    def test_yanlis_tipte_oneri_alani_cokmeden_ajan2ye_doner(self):
        asil = json.dumps(self.veri)
        for alan in ("eylem", "kar_durumu"):
            for deger in (["x"], {"a": 1}, 5, None):
                with self.subTest(alan=alan, deger=deger):
                    self.veri = json.loads(asil)
                    self.veri["urunler"][0]["oneri"][alan] = deger
                    self.red_bekle("ajan2", f"urunler[0].oneri.{alan}")

    def test_float_a_sigmayan_sayi_cokmeden_ajan2ye_doner(self):
        self.veri["urunler"][0]["satis_adedi"] = 10 ** 400
        self.red_bekle("ajan2", "urunler[0].satis_adedi")


    def test_bulunamayan_girdi_yolu_kullanim_hatasi_ve_eski_sonuc_silinir(self):
        girdi = dict(fiyat=[("Şampuan", "250.00")], maliyet=[("Şampuan", "220.00")])
        for secenek in ("--fiyat", "--maliyet", "--canli_kontrol"):
            for yol in (str(self.tmp / "YOK.csv"), str(self.tmp), ""):
                with self.subTest(secenek=secenek, yol=yol):
                    self.assertEqual(self.calistir(**girdi), 0)
                    with self.assertRaises(SystemExit) as hata:
                        self.calistir(**girdi, ek=[secenek, yol])
                    self.assertEqual(hata.exception.code, 1)
                    for ad in ("zarf.json", "nihai.json", "rapor.json"):
                        self.assertIsNone(self.oku(ad))

    def test_fiyati_koru_yalniz_liste_fiyatina_esitse_onaylanir(self):
        maliyet = [("Saklama Kabı Seti", "300.00")]
        for deger in ("639", "639.00"):
            self.assertEqual(self.calistir(fiyat=[("Saklama Kabı Seti", deger)], maliyet=maliyet), 0)
        for deger in ("900.00", "638.99", "639.01"):
            with self.subTest(deger=deger):
                self.red_bekle("ajan2", "fiyat.satir[2].onerilen_fiyat_tl",
                               fiyat=[("Saklama Kabı Seti", deger)], maliyet=maliyet)

    def test_kampanya_yalniz_liste_fiyatindan_dusukse_onaylanir(self):
        maliyet = [("Şampuan", "220.00")]
        self.assertEqual(self.calistir(fiyat=[("Şampuan", "268.99")], maliyet=maliyet), 0)
        for deger in ("269.00", "300.00"):
            with self.subTest(deger=deger):
                self.red_bekle("ajan2", "fiyat.satir[2].onerilen_fiyat_tl",
                               fiyat=[("Şampuan", deger)], maliyet=maliyet)

    def test_fiyati_artir_liste_ustu_ve_medyan_alti_onaylanir(self):
        oneriler = {"Şampuan": ("fiyati_artir", a3.Decimal("269.00"), a3.Decimal("310.00"))}
        maliyet = {"Şampuan": {"deger": a3.Decimal("220.00"), "kaynak": "kullanici", "uretim_zamani": URETIM}}
        for deger in ("269.01", "300.00", "310.00"):
            with self.subTest(onay=deger):
                fiyatlar = {"Şampuan": {"deger": a3.Decimal(deger), "satir": 2, "kaynak": "test", "uretim_zamani": URETIM}}
                kalemler, eksikler = a3.kar_denetimi(oneriler, fiyatlar, [], maliyet, [])
                self.assertEqual(eksikler, [])
                self.assertEqual(kalemler[0]["onerilen_fiyat_tl"], float(deger))
                self.assertEqual(kalemler[0]["kar_denetimi"], "yapildi")
                # Maliyetsiz onay da geçer, TL kâr yazılmaz (#184)
                kalemler_yok, eksikler_yok = a3.kar_denetimi(oneriler, fiyatlar, [], {}, [])
                self.assertEqual(eksikler_yok, [])
                self.assertEqual(kalemler_yok[0]["kar_denetimi"], "yapilmadi")
                self.assertNotIn("birim_kar_tl", kalemler_yok[0])
        for deger in ("250.00", "269.00", "310.01"):
            with self.subTest(red=deger):
                fiyatlar = {"Şampuan": {"deger": a3.Decimal(deger), "satir": 2, "kaynak": "test", "uretim_zamani": URETIM}}
                with self.assertRaises(a3.Red) as hata:
                    a3.kar_denetimi(oneriler, fiyatlar, [], maliyet, [])
                self.assertEqual(hata.exception.hedef, "ajan2")
                self.assertEqual(hata.exception.alanlar, ["fiyat.satir[2].onerilen_fiyat_tl"])
                self.assertIn("fiyati_artir", str(hata.exception))

    def test_eyleme_uymayan_fiyat_maliyet_eksik_olsa_da_red(self):
        self.red_bekle("ajan2", "fiyat.satir[2].onerilen_fiyat_tl", fiyat=[("Şampuan", "300.00")])

    def test_gercek_veride_canli_kontrol_kaydi_yoksa_beklemede(self):
        self.gercek_veri()
        self.beklemede_bekle("Şampuan için geçerli canlı fiyat kontrol kaydı yok", referans=None,
                             fiyat=[("Şampuan", "250.00")], maliyet=[("Şampuan", "220.00")])

    def test_gercek_veride_gecerli_canli_kontrol_kaydiyla_onay(self):
        simdi = self.gercek_veri()
        self.assertEqual(self.calistir(None, fiyat=[("Şampuan", "250.00")], maliyet=[("Şampuan", "220.00")],
                                       canli=[self.sampuan_kontrolu(simdi)]), 0)
        rapor = self.oku("nihai.json")
        self.assertEqual(rapor["yapilmayan_kontroller"], [])
        self.assertIn(a3.CANLI_KAYDI, rapor["gecen_kontroller"])
        self.assertEqual(rapor["urunler"][0]["canli_kontrol"][0]["sayfa_fiyati_tl"], 239.0)

    def test_maliyet_yokken_gecerli_canli_kayit_nihai_raporda_gorunur(self):
        simdi = self.gercek_veri()
        self.assertEqual(self.calistir(None, fiyat=[("Şampuan", "250.00")],
                                       canli=[self.sampuan_kontrolu(simdi)]), 0)
        rapor = self.oku("nihai.json")
        self.assertIn(a3.CANLI_KAYDI, rapor["gecen_kontroller"])
        self.assertEqual(rapor["kar_denetimi"], "yapilmadi")
        self.assertEqual(rapor["urunler"][0]["canli_kontrol"][0]["sayfa_fiyati_tl"], 239.0)

    def test_maliyet_yokken_eksik_canli_kayit_da_yazilir(self):
        self.gercek_veri()
        self.beklemede_bekle("Şampuan için geçerli canlı fiyat kontrol kaydı yok", referans=None,
                             fiyat=[("Şampuan", "250.00")])
        rapor = self.oku("rapor.json")
        self.assertIn(a3.CANLI, rapor["yapilmayan_kontroller"])
        self.assertNotIn("canli_kontrol", rapor)

    def test_gercek_veride_sentetik_maliyet_onayda_belirtilir(self):
        simdi = self.gercek_veri()
        self.assertEqual(self.calistir(None, fiyat=[("Şampuan", "250.00")], maliyet=[("Şampuan", "220.00")],
                                       canli=[self.sampuan_kontrolu(simdi)]), 0)
        self.assertIn(a3.SENTETIK_MALIYET, self.oku("nihai.json")["maliyet_notu"])
        self.assertIn("En duyarlı ürün Şampuan", self.oku("nihai.json")["maliyet_notu"])
        self.assertIn(a3.SENTETIK_MALIYET, self.oku("zarf.json")["gerekce"])

    def test_gercek_veride_sentetik_maliyet_red_ve_beklemede_belirtilir(self):
        self.gercek_veri()
        self.red_bekle("ajan2", "fiyat.satir[2].onerilen_fiyat_tl", referans=None,
                       fiyat=[("Şampuan", "250.00")], maliyet=[("Şampuan", "250.00")])
        self.assertIn(a3.SENTETIK_MALIYET, self.oku("zarf.json")["gerekce"])
        self.assertEqual(self.calistir(None, fiyat=[("Şampuan", "250.00")], maliyet=[("Şampuan", "220.00")]), 3)
        self.assertEqual(self.oku("rapor.json")["maliyet_notu"], a3.SENTETIK_MALIYET)

    def test_sentetik_olmayan_maliyette_not_yazilmaz(self):
        simdi = self.gercek_veri()
        self.assertEqual(self.calistir(None, fiyat=[("Şampuan", "250.00")],
                                       maliyet=[("Şampuan", "220.00", "tedarikci:fatura-1", URETIM)],
                                       canli=[self.sampuan_kontrolu(simdi)]), 0)
        self.assertNotIn("maliyet_notu", self.oku("nihai.json"))

    def test_gecersiz_canli_kontrol_kaydi_onay_uretmez(self):
        simdi = self.gercek_veri()
        durumlar = {
            "baska adres": dict(urun_url="https://www.gratis.com/urun/baska"),
            "bos kaynak": dict(kaynak=""),
            "bozuk fiyat": dict(sayfa_fiyati_tl="239,00"),
            "saat dilimsiz": dict(uretim_zamani=simdi.replace(tzinfo=None).isoformat()),
            "gelecekte": dict(uretim_zamani=(simdi + timedelta(hours=1)).isoformat()),
            "cekimden once": dict(uretim_zamani=(simdi - timedelta(hours=3)).isoformat()),
            "bayat": dict(uretim_zamani=(simdi - timedelta(hours=73)).isoformat()),
        }
        for ad, degisen in durumlar.items():
            with self.subTest(ad):
                self.beklemede_bekle("canlı kontrol dosyasında satır 2 geçersiz", referans=None,
                                     fiyat=[("Şampuan", "250.00")], maliyet=[("Şampuan", "220.00")],
                                     canli=[self.sampuan_kontrolu(simdi, **degisen)])

    def test_bir_urunun_canli_kaydi_eksikse_kismi_onay_yok(self):
        simdi = self.gercek_veri()
        self.beklemede_bekle("Saklama Kabı Seti için geçerli canlı fiyat kontrol kaydı yok", referans=None,
                             fiyat=[("Şampuan", "250.00"), ("Saklama Kabı Seti", "639.00")],
                             maliyet=[("Şampuan", "220.00"), ("Saklama Kabı Seti", "300.00")],
                             canli=[self.sampuan_kontrolu(simdi)])

    def test_onay_raporu_karara_baglanmayan_urunleri_listeler(self):
        self.assertEqual(self.calistir(fiyat=[("Şampuan", "250.00")], maliyet=[("Şampuan", "220.00")]), 0)
        rapor = self.oku("nihai.json")
        kararsiz = {k["urun"]: k["eylem"] for k in rapor["karara_baglanmayan_urunler"]}
        self.assertEqual(kararsiz, {"Masa Lambası": "veri_topla", "Saklama Kabı Seti": "fiyati_koru"})
        self.assertIn("Masa Lambası (veri_topla)", rapor["zarf"]["gerekce"])
        self.assertIn("Saklama Kabı Seti (önerilen fiyat yok)", self.oku("zarf.json")["gerekce"])

    def test_gercek_veride_iki_sayfali_urunde_ikisine_de_bakilmali(self):
        simdi = self.gercek_veri()
        kontroller = [(s["bizim_urun"], s["urun_url"], s["indirimli_fiyat"] or s["liste_fiyati"],
                       "sentetik_test:elle-kontrol", simdi.isoformat()) for s in self.satirlar if s["bizim_urun"] == "Saklama Kabı Seti"]
        girdi = dict(referans=None, fiyat=[("Saklama Kabı Seti", "639.00")],
                     maliyet=[("Saklama Kabı Seti", "300.00")])
        for canli in (kontroller[:1], kontroller[:1] * 2):  # aynı sayfa iki kez sayılmaz
            self.beklemede_bekle("Saklama Kabı Seti için canlı fiyat kontrol kaydı yetersiz: 1/2",
                                 canli=canli, **girdi)
        self.assertEqual(self.calistir(canli=kontroller, **girdi), 0)
        self.assertEqual(self.oku("nihai.json")["yapilmayan_kontroller"], [])

    def test_canli_kontrolde_en_cok_uc_sayfa_istenir(self):
        ornek = next(s for s in self.satirlar if s["bizim_urun"] == "Şampuan")
        satirlar = [dict(ornek, urun_url=f"https://gratis.example/urun/{n}") for n in range(5)]
        canli = {"Şampuan": [{"urun_url": s["urun_url"]} for s in satirlar[:3]]}
        self.assertEqual(a3.canli_sayisi("Şampuan", a3.Decimal("269"), satirlar, canli), (3, 3))
        self.assertEqual(a3.canli_sayisi("Şampuan", a3.Decimal("269"), satirlar, {}), (3, 0))

    def test_sayfa_fiyati_uyusmazsa_ajan2_hatasindan_once_ajan1e_doner(self):
        simdi = self.gercek_veri()
        self.veri["urunler"][0]["ciro"] += 1
        self.red_bekle("ajan1", "satir[6].liste_fiyati", referans=None,
                       canli=[self.sampuan_kontrolu(simdi, sayfa_fiyati_tl="249.00")])

    def test_kampanya_satirinda_fiyat_farki_yeniden_toplama_notu_tasir(self):
        an = datetime.fromisoformat(URETIM)
        satir = next(s for s in self.satirlar if s["bizim_urun"] == "Şampuan")
        for tur, beklenen in (("liste", False), ("kampanya", True)):
            with self.subTest(fiyat_turu=tur):
                satir["fiyat_turu"] = tur
                self.red_bekle("ajan1", "satir[6].liste_fiyati",
                               canli=[self.sampuan_kontrolu(an, sayfa_fiyati_tl="249.00")])
                self.assertEqual("kampanya bitmiş olabilir" in self.oku("zarf.json")["gerekce"], beklenen)

    def test_sentetik_veride_uyusmayan_canli_kayit_da_red(self):
        an = datetime.fromisoformat(URETIM)
        self.red_bekle("ajan1", "satir[6].liste_fiyati",
                       canli=[self.sampuan_kontrolu(an, sayfa_fiyati_tl="249.00")])


    # ---------------------------------------------------------------- #186 ara fiyat ve sayılı red

    ARA = "ajan2-cikti.json: urun=Şampuan; ara_fiyat; reddedilen="

    def ara_satir(self, fiyat, reddedilen, urun="Şampuan"):
        return (urun, fiyat, f"ajan2-cikti.json: urun={urun}; ara_fiyat; reddedilen={reddedilen}", URETIM)

    def test_red_mesaji_reddedilen_fiyati_ve_nedeni_sayiyla_yazar(self):
        self.red_bekle("ajan2", "fiyat.satir[2].onerilen_fiyat_tl",
                       fiyat=[("Şampuan", "200.00")], maliyet=[("Şampuan", "220.00")])
        gerekce = self.oku("zarf.json")["gerekce"]
        self.assertIn("Şampuan: reddedilen fiyat 200.00 TL, 200.00 − 220.00 = -20.00 TL", gerekce)
        self.assertIn("birim maliyet 220.00 TL", gerekce)

    def test_ara_fiyat_ayni_kurallarla_denetlenir_ve_onaylanir(self):
        self.assertEqual(self.calistir(fiyat=[self.ara_satir("254.00", "239.00")],
                                       maliyet=[("Şampuan", "220.00")]), 0)
        kalem = self.oku("nihai.json")["urunler"][0]
        self.assertEqual((kalem["birim_kar_tl"], kalem["reddedilen_fiyatlar_tl"], kalem["denenen_fiyatlar_tl"]),
                         (34.0, [239.0], [239.0, 254.0]))

    def test_ara_fiyat_son_reddedilenle_liste_fiyatinin_ortasi_olmali(self):
        self.red_bekle("ajan2", "fiyat.satir[2].onerilen_fiyat_tl",
                       fiyat=[self.ara_satir("255.00", "239.00")], maliyet=[("Şampuan", "220.00")])
        self.assertIn("(son reddedilen 239.00 TL + liste 269.00 TL) ÷ 2 = 254.00 TL olmalı",
                      self.oku("zarf.json")["gerekce"])

    def test_ikinci_ara_fiyat_son_reddedileni_kullanir_ve_yarim_kurus_yukari_yuvarlanir(self):
        self.assertEqual(self.calistir(fiyat=[self.ara_satir("261.50", "239.00|254.00")],
                                       maliyet=[("Şampuan", "220.00")]), 0)
        self.assertEqual(self.oku("nihai.json")["urunler"][0]["denenen_fiyatlar_tl"], [239.0, 254.0, 261.5])
        self.assertEqual(self.calistir(fiyat=[self.ara_satir("254.01", "239.01")],
                                       maliyet=[("Şampuan", "220.00")]), 0)  # 254,005 → 254,01

    def test_reddedilen_ara_fiyat_sayiyla_bildirilir(self):
        self.red_bekle("ajan2", "fiyat.satir[2].onerilen_fiyat_tl",
                       fiyat=[self.ara_satir("254.00", "239.00")], maliyet=[("Şampuan", "254.00")])
        self.assertIn("reddedilen ara fiyat 254.00 TL, 254.00 − 254.00 = 0.00 TL",
                      self.oku("zarf.json")["gerekce"])

    def test_ara_fiyat_yalniz_kampanya_ya_da_artirma_eyleminde_olur(self):
        self.red_bekle("ajan2", "fiyat.satir[2].onerilen_fiyat_tl",
                       fiyat=[self.ara_satir("639.00", "600.00", urun="Saklama Kabı Seti")])
        self.assertIn("ara fiyat yalnız kampanya_test_et ya da fiyati_artir", self.oku("zarf.json")["gerekce"])

    # ---------------------------------------------------------------- #183 aynı boy

    def test_boy_ayristir_birimleri_cevirir_ml_ile_gram_karismaz(self):
        self.assertEqual(a3.boy_ayristir("0,3 l"), a3.boy_ayristir("300 ml"))
        self.assertEqual(a3.boy_ayristir("1 kg"), a3.boy_ayristir("1000 gr"))
        self.assertNotEqual(a3.boy_ayristir("300 ml"), a3.boy_ayristir("300 gr"))
        for yok in ("", None, "1 adet", "1 set (3 parça)", "büyük"):
            self.assertIsNone(a3.boy_ayristir(yok))

    def test_medyana_yalniz_ayni_boydaki_rakip_girer(self):
        satir = dict(next(s for s in self.satirlar if s["bizim_urun"] == "Şampuan"))
        bizim = a3.Decimal("269")
        for boy, girer in (("400 ml", True), ("0,4 l", True), ("500 ml", False), ("400 gr", False), ("", False)):
            with self.subTest(boy=boy):
                satir["birim_miktar"] = boy
                self.assertEqual(a3.medyana_girer(satir, bizim, a3.boy_ayristir("400 ml")), girer)
        self.assertTrue(a3.medyana_girer(satir, bizim))  # boyu olmayan ürün: davranış değişmez

    def test_farkli_boy_ortancaya_karisirsa_red(self):
        self.boylar = {"Şampuan": "300 ml"}  # örnek rakip 400 ml
        self.assertEqual(self.calistir(fiyat=[("Şampuan", "250.00")], maliyet=[("Şampuan", "220.00")]), 2)
        alanlar = self.oku("zarf.json")["sorunlu_alanlar"]
        self.assertIn("urunler[2].kullanilan_rakip_sayisi", alanlar)
        self.assertIn("urunler[2].rakip_medyan_fiyati", alanlar)

    def test_ayni_boyda_yeterli_rakip_yoksa_eylem_veri_topla_olmali(self):
        self.boylar = {"Şampuan": "400 ml"}  # 1 aynı boy rakip, en az 3 gerekir
        self.assertEqual(self.calistir(fiyat=[("Şampuan", "250.00")], maliyet=[("Şampuan", "220.00")]), 2)
        zarf = self.oku("zarf.json")
        self.assertIn("urunler[2].oneri.eylem", zarf["sorunlu_alanlar"])
        self.assertIn("400 ml boyunda 1 geçerli rakip var, en az 3 gerekir", zarf["gerekce"])

    def test_ayni_boy_veri_topla_ve_rapor_boy_ile_rakip_sayisini_gosterir(self):
        self.boylar = {"Şampuan": "400 ml"}
        sampuan = next(u for u in self.veri["urunler"] if u["urun"] == "Şampuan")
        sampuan["oneri"].update(eylem="veri_topla", kar_durumu="maliyet_eksik",
                                gerekce="Veri yetersiz: 400 ml boyunda 1 geçerli rakip var, en az 3 gerekir.")
        self.beklemede_bekle("Masa Lambası için Ajan 2 eylemi veri_topla",
                             fiyat=[("Masa Lambası", "500.00")])
        urunler = {u["urun"]: u for u in self.oku("rapor.json")["urunler"]}
        self.assertEqual((urunler["Şampuan"]["boy"], urunler["Şampuan"]["sayilar"]["kullanilan_rakip_sayisi"]),
                         ("400 ml", 1))
        self.assertIsNone(urunler["Saklama Kabı Seti"]["boy"])
        self.assertIsNone(urunler["Masa Lambası"]["boy"])

    def test_boylu_urun_onayda_karsilastirilan_boyu_ve_rakip_sayisini_yazar(self):
        self.boylar = {"Şampuan": "400 ml"}
        sampuan = next(u for u in self.veri["urunler"] if u["urun"] == "Şampuan")
        sampuan["oneri"].update(eylem="veri_topla", kar_durumu="maliyet_eksik",
                                gerekce="Veri yetersiz: 400 ml boyunda 1 geçerli rakip var, en az 3 gerekir.")
        self.assertEqual(self.calistir(fiyat=[("Saklama Kabı Seti", "639.00")]), 0)
        kalem = self.oku("nihai.json")["urunler"][0]
        self.assertEqual((kalem["urun"], kalem["karsilastirilan_boy"], kalem["karsilastirilan_rakip_sayisi"]),
                         ("Saklama Kabı Seti", None, 2))


class KonsolKodlamaTest(unittest.TestCase):
    """Windows konsolu UTF-8 değilken (cp1252/ascii) ekrana → ve Türkçe yazmak çökmemeli (#158)."""

    AJAN1 = KOK / "data/ornek-ajan1.csv"
    MD5 = hashlib.md5(AJAN1.read_bytes()).hexdigest()

    def calistir(self, kodlama, referans=REFERANS, md5=None, ek=()):
        env = dict(os.environ, PYTHONIOENCODING=kodlama)
        with tempfile.TemporaryDirectory() as gecici:
            tmp = Path(gecici)
            komut = [
                sys.executable, str(KOK / "src/ajan3_denetim.py"),
                "--girdi", str(KOK / "data/ajan2-cikti-ornek.json"),
                "--zarf", str(KOK / "data/ajan2-zarf-ornek.json"),
                "--ajan1", str(self.AJAN1),
                "--ajan1_md5", md5 or self.MD5,
                "--referans", referans,
                "--rapor", str(tmp / "rapor.json"),
                "--nihai_rapor", str(tmp / "nihai.json"),
                "--cikis_zarf", str(tmp / "zarf.json"),
                "--iz_klasoru", str(tmp / "runs"),
                "--urun_listesi", str(katalog_yaz(tmp / "liste/urun-listesi-web.csv")),
                *ek,
            ]
            return subprocess.run(komut, cwd=KOK, env=env, capture_output=True)

    def test_onay_beklemede_ve_red_satirlari_dar_konsolda_dogru_cikis_koduyla_biter(self):
        fiyat_ve_maliyet = ["--fiyat", str(KOK / "data/ajan3-fiyat-ornek.csv"),
                            "--maliyet", str(KOK / "data/ajan3-maliyet-ornek.csv")]
        for kodlama in ("cp1252", "ascii"):
            with self.subTest(kodlama=kodlama):
                onay = self.calistir(kodlama, ek=fiyat_ve_maliyet)
                self.assertEqual(onay.returncode, 0, onay.stderr.decode("utf-8", "replace"))
                self.assertIn("ONAY: Şampuan.".encode("utf-8"), onay.stdout)

                bekle = self.calistir(kodlama)
                self.assertEqual(bekle.returncode, 3, bekle.stderr.decode("utf-8", "replace"))
                self.assertIn("BEKLEMEDE: veri kontrolleri geçti".encode("utf-8"), bekle.stdout)

                red = self.calistir(kodlama, md5="0" * 32)
                self.assertEqual(red.returncode, 2, red.stderr.decode("utf-8", "replace"))
                self.assertIn("RED → ajan1:".encode("utf-8"), red.stdout)

    def test_kullanim_hatasi_turkce_harflerle_cokmeden_1_ile_cikar(self):
        for kodlama in ("cp1252", "ascii"):
            with self.subTest(kodlama=kodlama):
                sonuc = self.calistir(kodlama, referans="tarih-degil")
                self.assertEqual(sonuc.returncode, 1)
                self.assertIn("Hata: --referans saat dilimli ISO 8601 olmalı".encode("utf-8"), sonuc.stderr)


if __name__ == "__main__":
    unittest.main()
