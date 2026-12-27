"""Ajan 1 toplama kodu (src/ajan1/) için testler. Issue #114.

Ağa ve tarayıcıya çıkmaz: kart okuma, eşleştirme, eleme, fiyat değişimi notu ve teslim
kontrolleri, sayfalardan alınmış örnek kart satırlarıyla denenir.

Çalıştırma: python3 -m unittest discover -s tests -p 'test_ajan1.py'
"""
from datetime import datetime, timedelta
from pathlib import Path
import sys
import unittest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from src.ajan1 import bauhaus, calistir, gratis, ikea, ortak, teslim  # noqa: E402

TANIM = {  # docs/eslesme-tanimlari.md'deki satırların bu testler için yeterli kısmı
    "Şampuan": {"dahil": ["şampuan", "shampoo"], "haric": ["kuru şampuan", "halı", "car shampoo"],
                "birim": "1 adet; 300–600 ml", "makul": (110.0, 670.0), "gratis_kategori": None},
    "Güneş Kremi": {"dahil": ["güneş", "spf"], "haric": ["güneş sonrası"],
                    "birim": "1 adet; 30–200 ml", "makul": (250.0, 1550.0), "gratis_kategori": None},
    "Masa Lambası": {"dahil": ["masa lambası", "çalışma lambası", "abajur"], "haric": ["abajur başlığı"],
                     "birim": "1 adet", "makul": (160.0, 1000.0), "gratis_kategori": None},
}
LISTE = {"Şampuan": ("Kozmetik", 269.0), "Masa Lambası": ("Ev & Yaşam", 399.0)}


def kart(ad, satirlar, url="/urun-p-1", rozet=(), ustu_cizili=()):
    return {"ad": ad, "url": url, "satirlar": list(satirlar), "rozet": list(rozet),
            "ustu_cizili": list(ustu_cizili), "bulma_yolu": "https://www.gratis.com/x s.1",
            "cekilme_zamani": "2026-11-28T21:50:58+03:00"}


class FiyatOkuma(unittest.TestCase):
    def test_turkce_bicim(self):
        self.assertEqual(ortak.fiyat_oku("1.299,90 TL"), 1299.90)
        self.assertEqual(ortak.fiyat_oku("₺149,5"), 149.50)
        self.assertEqual(ortak.fiyat_oku("2.499₺"), 2499.00)
        self.assertIsNone(ortak.fiyat_oku("fiyat yok"))

    def test_gratis_kosullu_fiyat_karsilastirmaya_girmez(self):
        # Gold&Platinum fiyatı üyeliğe bağlı: yalnız rapora yazılır (ajan1-isleme §1)
        f = gratis.kart_fiyatlari(["Elseve Şampuan 400 ml", "149,00 TL", "Gold&Platinum Ozel Fiyat",
                                   "59,50 TL"], "Elseve Şampuan 400 ml")
        self.assertEqual(f["liste"], 149.0)
        self.assertIsNone(f["indirimli"])
        self.assertEqual(f["kosullu"], [("Gold&Platinum Ozel Fiyat", "59,50 TL")])

    def test_gratis_kampanya_fiyati_sartsiz_sayilir(self):
        # 12 Aralık: sarı "Kampanya Fiyatı" kutusu sepette kartsız uygulanıyor (Hilal doğruladı)
        for satirlar in (["Hada Labo Krem 50 ml", "Kampanya Fiyatı", "300,00 TL", "750,00 TL"],
                         ["Hada Labo Krem 50 ml", "750,00 TL", "Kampanya Fiyatı", "300,00 TL"]):
            f = gratis.kart_fiyatlari(satirlar, "Hada Labo Krem 50 ml")
            self.assertEqual(f["liste"], 750.0)
            self.assertEqual(f["indirimli"], 300.0)
            self.assertEqual(f["ham"], "300,00 TL")
            self.assertTrue(f["kampanya_etiketi"])
            self.assertTrue(f["ustu_cizili_dogrulandi"])
            self.assertEqual(f["bilinmeyen"], [])

    def test_gratis_kart_sartli_kampanya_yine_sartli(self):
        # Şart kutuda yazıyorsa (kart) KOSULLU önce yakalar: karşılaştırmaya girmez
        f = gratis.kart_fiyatlari(["Elseve Şampuan 400 ml", "149,00 TL", "Gratis Kart Kampanya Fiyatı",
                                   "59,50 TL"], "Elseve Şampuan 400 ml")
        self.assertEqual(f["liste"], 149.0)
        self.assertIsNone(f["indirimli"])
        self.assertFalse(f["kampanya_etiketi"])
        self.assertEqual(f["kosullu"], [("Gratis Kart Kampanya Fiyatı", "59,50 TL")])

    def test_ikea_kampanya_bitisi(self):
        s = ["TERTIAL", "çalışma lambası", "1.399₺", "1.199₺", "%14", "indirim",
             "İndirimli fiyat 02.11.26 - 29.11.26 tarihleri arasında geçerlidir."]
        f = ikea.kart_fiyatlari(s, "TERTIAL çalışma lambası")
        self.assertEqual((f["liste"], f["indirimli"], f["ham"]), (1399.0, 1199.0, "1.199₺"))
        self.assertEqual(f["kampanya_bitis"], "2026-11-29")


class Eslestirme(unittest.TestCase):
    def test_kelime_basi(self):
        # "Pahalı" içindeki "halı" hariç kelimesi sayılmaz
        self.assertEqual(ortak.eslestir("Pahalı Şampuan 400 ml", TANIM["Şampuan"])[0], "dahil")
        self.assertEqual(ortak.eslestir("Halı Şampuanı 1 lt", TANIM["Şampuan"])[0], "haric")

    def test_rakamdan_sonra_nitelik(self):
        # "50SPF": nitelikler sayı + birim olarak yazılır (#123 karar 7)
        self.assertEqual(ortak.eslestir("Yüz Kremi 50SPF 50 ml", TANIM["Güneş Kremi"])[0], "dahil")

    def test_es_anlamli_ve_parca(self):
        self.assertEqual(ortak.eslestir("FADO abajur", TANIM["Masa Lambası"])[0], "dahil")
        self.assertEqual(ortak.eslestir("Kumaş abajur başlığı", TANIM["Masa Lambası"])[0], "haric")


class YeniKurallar(unittest.TestCase):
    """#123 kararları 7, 8, 10, 11 — gerçek eşleşme tanımlarıyla (docs/eslesme-tanimlari.md)."""
    @classmethod
    def setUpClass(cls):
        cls.T = ortak.eslesme_tanimlari()
        cls.S = ortak.bas_isim_sozlugu(cls.T, "Kozmetik")

    def e(self, urun, ad, kategori=None):
        return ortak.eslestir(ad, self.T[urun], kategori, self.S, (), urun)

    def test_karar7_turkce_ek_ingilizce_ek_almaz(self):
        self.assertEqual(self.e("Güneş Kremi", "Güneşten Koruyucu Yüz Kremi 50 ml")[0], "dahil")
        self.assertEqual(self.e("Şampuan", "Urban Care Shampoo 250 ml")[0], "dahil")      # "car" + "e" değil
        self.assertEqual(self.e("Şampuan", "Oto Car Shampoo 1 lt")[0], "haric")
        self.assertIsNone(ortak.ifade_deseni("ayt").search("aydınlatıcı"))               # rastgele devam yok

    def test_karar7_buyuk_harfli_ingilizce(self):
        self.assertEqual(self.e("Ruj", "MAYBELLINE LIPSTICK MATTE 05"), ("dahil", True))
        self.assertEqual(self.e("Nemlendirici", "NIGHT CREAM MOISTURIZER 50 ml"), ("dahil", True))

    def test_karar11_bas_isim(self):
        self.assertEqual(self.e("Nemlendirici", "Elseve Nemlendirici Şampuan 400 ml"), ("haric", "baş isim: şampuan"))
        self.assertEqual(self.e("Güneş Kremi", "Güneş Pudrası SPF 30"), ("haric", "baş isim: pudra"))
        self.assertEqual(self.e("Nemlendirici", "Nemlendirici Mat Ruj 05"), ("haric", "baş isim: mat ruj"))
        self.assertEqual(self.e("Güneş Kremi", "Bioderma Güneş Serumu SPF50")[0], "dahil")  # genel isim
        # Tek kelimelik nitelik ("saç") baş isim sayılmaz; tireden sonrası açıklamadır
        self.assertEqual(self.e("Şampuan", "Clear Men Şampuan Yağlı Saç Derisi İçin 350 ml")[0], "dahil")
        self.assertEqual(self.e("Ruj", "Lipstick Balm 09 - Moisturizing Lip Balm")[0], "dahil")
        # Hariç listesi bağlaç kuralından önce gelir (Hilal'in kararı)
        self.assertEqual(self.e("Şampuan", "Dove Şampuan & Saç Kremi 2'si 1 Arada 400 ml"), ("haric", "saç kremi"))
        # Baş ismi belirsizse (genel isim, tamlayan yok) kategori kuralı geçerli
        self.assertEqual(self.e("Nemlendirici", "Yoğun Gece Bakım Kremi 50 ml", "Yüz Nemlendirici Gece Kremleri"),
                         ("dahil", False))

    def test_karar10_spf_cilt_bakim_iki_kategoride(self):
        ad = "Neutrogena Collagen Bank Nemlendirici Gündüz Kremi 30SPF 50 ml"
        self.assertEqual(self.e("Nemlendirici", ad), ("dahil", True))
        self.assertEqual(self.e("Güneş Kremi", ad), ("dahil", "cok_islevli"))
        self.assertEqual(ortak.guven("cok_islevli", True, 600, (250, 1550)), "orta")
        self.assertEqual(self.e("Güneş Kremi", "Koruyucu Nemlendirici Yüz Kremi 50 ml")[0], "haric")  # SPF yok
        satir = {"bizim_urun": "Nemlendirici", "kategori": "Kozmetik", "rakip_urun_adi": ad,
                 "liste_fiyati": "600.00", "indirimli_fiyat": "", "stok_durumu": "var",
                 "urun_url": "https://www.gratis.com/x-p-1"}
        ek, liste = calistir.cok_islevli_satirlar([satir], self.T, ortak.web_liste_fiyatlari(), self.S)
        self.assertEqual([(e["bizim_urun"], e["eslesme_guveni"]) for e in ek], [("Güneş Kremi", "orta")])
        ek2, _ = calistir.cok_islevli_satirlar([satir] + ek, self.T, ortak.web_liste_fiyatlari(), self.S)
        self.assertEqual(ek2, [])   # karar 9: aynı ürün aynı ürünümüzde iki kez yazılmaz


class SemaninOnayNotlari(unittest.TestCase):
    """Sema'nın #126 DQ onayındaki üç not (sonraki toplama için)."""
    @classmethod
    def setUpClass(cls):
        cls.T = ortak.eslesme_tanimlari()
        cls.S = ortak.bas_isim_sozlugu(cls.T, "Kozmetik")

    def e(self, urun, ad):
        return ortak.eslestir(ad, self.T[urun], None, self.S, (), urun)

    def test_set_ve_kit_elenir(self):
        g = lambda urun, ad: ortak.eleme_gerekcesi(urun, ad, 500, 500, "var")
        self.assertEqual(g("Parfüm", "Aryene Blushing Rose Extrait de Parfüm 50 ml + El ve Vücut Losyonu 100 ml"),
                         "çoklu paket")                                        # CSV satır 173
        self.assertEqual(g("Ruj", "Beaulis Must Have It Mini Mat Ruj Kiti 227 Favourites"), "çoklu paket")  # 291
        self.assertEqual(g("Şampuan", "Bioblas Men Kepek + Saç Dökülmesine Karşı Şampuan 360 ml"), "")      # nitelik

    def test_sifatlari_baglayan_ve(self):
        ad = "She Vec Just Protected From Sun Nemlendirici, Onarıcı ve Aydınlatıcı 50+SPF Güneş Kremi 50 ml"
        self.assertEqual(self.e("Güneş Kremi", ad), ("dahil", True))            # 244: asıl kategori
        self.assertEqual(self.e("Nemlendirici", ad), ("haric", "baş isim: güneş"))   # 479 (Hilal'in kararı)
        # İki ürünü bağlayan bağlaç değişmedi
        self.assertEqual([s for _, s in ortak.bas_isimler("Clear Men 3 in 1 Şampuan & Duş Jeli 350 ml", self.S)],
                         ["Şampuan", "başka"])
        self.assertEqual([s for _, s in ortak.bas_isimler(
            "Orien Men 2'si 1 Arada Dökülme Karşıtı Şampuan & Duş Jeli 400 ml", self.S)], ["Şampuan", "başka"])

    def test_bagractan_once_urun_adi(self):
        # Sema'nın #129 notu: bağlaçtan önceki parça ürün adıyla bitiyorsa iki ürün vardır
        for ad in ["X Şampuan ve Canlandırıcı Duş Jeli 400 ml", "X Şampuan & Erkek Duş Jeli 400 ml"]:
            self.assertEqual(self.e("Şampuan", ad), ("dahil", True))
        # "-ıcı" ile biten ad sıfat olabilir; bu ad bölünmez, bir güneş kremidir
        ad = "X Nemlendirici ve Aydınlatıcı Güneş Kremi 50 ml"
        self.assertEqual(self.e("Nemlendirici", ad), ("haric", "baş isim: güneş"))
        self.assertEqual(self.e("Güneş Kremi", ad), ("dahil", True))

    def test_adet_coklu_paket(self):
        g = lambda ad: ortak.eleme_gerekcesi("Şampuan", ad, 300, 300, "var")
        self.assertEqual(g("Old Spice 2 si 1 Arada Captain 400 ml 6 Adet Duş Jeli ve Şampuan"), "çoklu paket")
        self.assertEqual(g("X Şampuan 12 Adet"), "çoklu paket")
        self.assertEqual(g("X Şampuan 400 ml 1 Adet"), "")                   # tek ürün

    def test_hediye_karsilastirmayi_etkilemez(self):
        # Hilal'in #129 kararı: hediye ürünün fiyatı ve türü asıl ürünün kategorisini etkilemez
        self.assertEqual(self.e("Şampuan", "X Şampuan 400 ml Duş Jeli Hediyeli"), ("dahil", True))
        self.assertEqual(self.e("Şampuan", "X Şampuan 400 ml + Saç Kremi Hediyeli"), ("dahil", True))
        self.assertEqual(self.e("Şampuan", "X ŞAMPUAN 400 ML (DUŞ JELİ HEDİYELİ)"), ("dahil", True))
        g = lambda ad: ortak.eleme_gerekcesi("Parfüm", ad, 300, 300, "var")
        self.assertEqual(g("X Parfüm EDP 50 ml + 10 ml Hediye"), "")           # set değil
        self.assertEqual(g("Illusione Lumiere Gift Set (EDP Parfüm 50 ml + Duş Jeli 200 ml)"), "çoklu paket")

    def test_lip_balm_ruj_degil(self):
        # Tuana'nın etiketlemesi (29 Kasım geliştirme seti): renkli dudak balmı ruj değildir
        self.assertEqual(self.e("Ruj", "Golden Rose Glow Kiss Tinted Lip Balm Ruj 02 Strawberry"), ("haric", "lip balm"))
        self.assertEqual(self.e("Ruj", "Loreal Paris Glow Paradise Balm in Lipstick Işıltı Veren Ruj 112 Pastel Exaltation"),
                         ("dahil", True))                                    # ruj, balm değil

    def test_sema_431261e_notlari(self):
        # Sema'nın #129 incelemesi: tireden sonrasını yalnız "lip balm" görmez, diğer hariçler görür
        self.assertEqual(self.e("Parfüm", "X Kadın EDP 100 ml - Tester")[0], "haric")
        self.assertEqual(self.e("Parfüm", "X Parfüm 50 ml - Deodorant Sprey")[0], "haric")
        self.assertEqual(self.e("Güneş Kremi", "X SPF50 Güneş Kremi - Güneş Sonrası Losyon")[0], "haric")
        # Önünde ayraç ya da miktar yoksa yalnız "hediye" kelimesi atılır, ad silinmez
        self.assertEqual(self.e("Ruj", "Maybelline Mat Ruj Ayna Hediyeli"), ("dahil", True))
        self.assertEqual(self.e("Şampuan", "Elidor Şampuan Tarak Hediyeli"), ("dahil", True))
        self.assertEqual(self.e("Parfüm", "Sevgiliye Hediye Kadın Parfüm 50 ml"), ("dahil", True))
        self.assertEqual(self.e("Parfüm", "Hediye Kutulu Kadın Parfüm 50 ml"), ("dahil", True))


class ElemeVeBirim(unittest.TestCase):
    def test_coklu_paket(self):
        e = lambda ad: ortak.eleme_gerekcesi("Şampuan", ad, 300, 269, "var")
        self.assertEqual(e("Elseve Şampuan 2x400 ml"), "çoklu paket")
        self.assertEqual(e("Pantene Şampuan 3'lü Set"), "çoklu paket")
        self.assertEqual(e("Loreal Revitalift Lazer X3 Krem 50 ml"), "")   # ürün adı, paket değil
        self.assertEqual(ortak.eleme_gerekcesi("Masa Lambası", "SAMBORD çalışma lambası, 46x13 cm",
                                               399, 399, "var"), "")          # ölçü, paket değil

    def test_fiyat_bandi_sinirlari_dahil(self):
        self.assertEqual(ortak.eleme_gerekcesi("Şampuan", "Şampuan", 80.70, 269, "var"), "")
        self.assertEqual(ortak.eleme_gerekcesi("Şampuan", "Şampuan", 80.69, 269, "var"), "fiyat bandı dışı")
        self.assertEqual(ortak.eleme_gerekcesi("Şampuan", "Şampuan", 300, 269, "yok"), "stok yok")

    def test_birim_uyumu(self):
        self.assertTrue(ortak.birim_uyumlu("1 adet; 300–600 ml", "Elseve Şampuan 400 ml"))
        self.assertFalse(ortak.birim_uyumlu("1 adet; 300–600 ml", "Şampuan 50 ml"))
        self.assertIsNone(ortak.birim_uyumlu("1 adet; 300–600 ml", "Şampuan"))
        self.assertTrue(ortak.birim_uyumlu("1 adet; 10.000–20.000 mAh", "Anker 10.000 mAh"))
        self.assertTrue(ortak.birim_uyumlu("1 adet", "Maybelline Ruj"))   # Sema'nın #124 notu


class Robots(unittest.TestCase):
    def test_en_uzun_kural_ve_joker(self):
        r = ortak.Robots("User-agent: *\nAllow: /\nDisallow: /*?sort=\nDisallow: /arama/\nCrawl-delay: 2\n")
        self.assertTrue(r.izin_var_mi("/sac-bakim/sampuanlar-c-50301?page=2"))
        self.assertFalse(r.izin_var_mi("/sac-bakim/sampuanlar-c-50301?sort=fiyat"))
        self.assertFalse(r.izin_var_mi("/arama/sampuan"))
        self.assertEqual(r.crawl_delay, 2.0)

    def test_crawl_delay_baska_bottan_alinmaz(self):
        # Bingbot'a yazılan 30 sn bize uygulanmaz; bizim grubumuzun 5 sn'si geçerli.
        r = ortak.Robots("User-agent: Bingbot\nCrawl-delay: 30\nDisallow: /x\n\n"
                         "User-agent: *\nCrawl-delay: 5\nDisallow: /arama/\n")
        self.assertEqual(r.crawl_delay, 5.0)
        self.assertFalse(r.izin_var_mi("/arama/ruj"))

    def test_crawl_delay_yalniz_baska_botta(self):
        # Bizim grupta süre yoksa crawl_delay boş kalır (3-5 sn rastgele bekleme kullanılır).
        r = ortak.Robots("User-agent: *\nDisallow: /arama/\n\nUser-agent: Yandex\nCrawl-delay: 20\n")
        self.assertIsNone(r.crawl_delay)

    def test_crawl_delay_kuralsiz_grup_ve_bozuk_deger(self):
        r = ortak.Robots("User-agent: *\nCrawl-delay: 4\n\nUser-agent: Bingbot\nCrawl-delay: 30\n")
        self.assertEqual(r.crawl_delay, 4.0)
        self.assertIsNone(ortak.Robots("User-agent: *\nCrawl-delay: yarim\n").crawl_delay)


class Isleme(unittest.TestCase):
    def isle(self, kartlar, urun="Şampuan", onceki=None):
        return calistir.isle(urun, "Şampuanlar", kartlar, TANIM, LISTE, {}, "Gratis", gratis, onceki)

    def test_tekrar_ve_stok(self):
        kartlar = [kart("Elseve Şampuan 400 ml", ["Elseve Şampuan 400 ml", "149,00 TL"], "/a-p-1"),
                   kart("Elseve Şampuan 400 ml", ["Elseve Şampuan 400 ml", "149,00 TL"], "/a-p-1"),
                   kart("Dove Şampuan 400 ml", ["Dove Şampuan 400 ml", "189,00 TL", "Gelince Haber Ver"],
                        "/b-p-2"),
                   kart("Kuru Şampuan 200 ml", ["Kuru Şampuan 200 ml", "99,00 TL"], "/c-p-3")]
        satirlar, rapor = self.isle(kartlar)
        self.assertEqual(rapor["tekrar"], 1)
        self.assertEqual(rapor["haric"], {"kuru şampuan": 1})
        self.assertEqual(len(satirlar), 2)
        self.assertEqual(satirlar[1]["elendi"], "stok yok")
        self.assertEqual(satirlar[0]["urun_url"], "https://www.gratis.com/a-p-1")
        self.assertEqual(satirlar[0]["eslesme_guveni"], "yuksek")

    def test_eslesme_normal_fiyatla_kampanya_fiyatiyla_degil(self):
        # 12 Aralık (Hilal; Ajan 2/3 #172 ile aynı kural): bant ve makul aralık rakibin normal
        # fiyatına bakar. Liste 269 TL → bant 80,70–807 TL, makul 110–670 TL.
        kartlar = [
            # normal 450 bantta; %60 kampanyayla 180 → eskiden de bantta, değişmez
            kart("Elseve Şampuan 400 ml", ["Elseve Şampuan 400 ml", "Kampanya Fiyatı", "180,00 TL", "450,00 TL"],
                 "/a-p-1"),
            # normal 150 bantta; kampanya 60 bant altında → eskiden "fiyat bandı dışı", artık elenmez
            kart("Dove Şampuan 400 ml", ["Dove Şampuan 400 ml", "Kampanya Fiyatı", "60,00 TL", "150,00 TL"],
                 "/b-p-2"),
            # normal 900 bant üstünde; kampanya 360 bantta → eskiden elenmezdi, artık elenir
            kart("Kerastase Şampuan 400 ml", ["Kerastase Şampuan 400 ml", "Kampanya Fiyatı", "360,00 TL",
                                              "900,00 TL"], "/c-p-3")]
        satirlar, rapor = self.isle(kartlar)
        s = {r["urun_url"].rsplit("/", 1)[1]: r for r in satirlar}
        self.assertEqual(s["a-p-1"]["elendi"], "")
        self.assertEqual(s["b-p-2"]["elendi"], "")
        self.assertEqual((s["b-p-2"]["indirimli_fiyat"], s["b-p-2"]["fiyat_turu"]), ("60.00", "kampanya"))
        self.assertEqual(s["b-p-2"]["eslesme_guveni"], "yuksek")     # makul aralık da normal fiyatla (150)
        self.assertEqual(s["c-p-3"]["elendi"], "fiyat bandı dışı")
        self.assertEqual(s["c-p-3"]["eslesme_guveni"], "dusuk")      # 900 makul aralığın dışında
        self.assertEqual(rapor["elendi"]["fiyat bandı dışı"], 1)

    def test_adi_okunamayan_kart_sayilir(self):
        # 2 Aralık: Gratis adı <h5>'ten <h3>'e taşıdı, kartlar iz bırakmadan kayboluyordu
        kartlar = [kart("", ["Elseve Şampuan 400 ml", "149,00 TL"], "/a-p-1"),
                   kart("Dove Şampuan 400 ml", ["Dove Şampuan 400 ml", "189,00 TL"], None)]
        satirlar, rapor = self.isle(kartlar)
        self.assertEqual((len(satirlar), rapor["ad_ya_da_adres_yok"]), (0, 2))

    def test_kart_js_basligi_etiket_duzeyine_bakmaz(self):
        self.assertIn("h1, h2, h3, h4, h5, h6", gratis.KART_JS)

    def test_fiyat_degisimi_onceki_taramayla(self):
        onceki = {("Şampuan", "Gratis"): {"medyan": "266", "n": "1"}}   # aynı büyüklükte örneklem
        k = lambda f: [kart("Elseve Şampuan 400 ml", ["Elseve Şampuan 400 ml", f], "/a-p-1")]
        self.assertIn("aynı düzeyde", self.isle(k("269,00 TL"), onceki=onceki)[1]["fiyat_degisimi"]["neden"])
        self.assertIn("düştü", self.isle(k("199,00 TL"), onceki=onceki)[1]["fiyat_degisimi"]["neden"])
        self.assertIn("yükseldi", self.isle(k("349,00 TL"), onceki=onceki)[1]["fiyat_degisimi"]["neden"])
        self.assertIn("karşılaştırılamadı", self.isle(k("269,00 TL"), onceki={})[1]["fiyat_degisimi"]["neden"])
        # Örneklem çok farklıysa (önceki 1, bugün 5 ürün) hüküm verilmez
        onceki_buyuk = onceki
        cok = [kart(f"Şampuan {i} 400 ml", [f"Şampuan {i} 400 ml", "199,00 TL"], f"/a-p-{i}") for i in range(5)]
        neden = self.isle(cok, onceki=onceki_buyuk)[1]["fiyat_degisimi"]["neden"]
        self.assertIn("örneklem farklı (önceki 1, bugün 5 ürün)", neden)
        self.assertNotIn("düştü", neden)


class Teslim(unittest.TestCase):
    def satir(self, urun, url, saat_once=1):
        zaman = (datetime.now(ortak.TR) - timedelta(hours=saat_once)).replace(microsecond=0)
        return {"bizim_urun": urun, "urun_url": url, "arac": "playwright", "cekilme_zamani": zaman.isoformat()}

    def test_cift_sayim_kurali(self):
        # Karar 9: aynı adres farklı ürünümüzde olabilir (çok işlevli), aynı ürünümüzde olamaz
        referans = datetime.now(ortak.TR)
        cok_islevli = [self.satir("Nemlendirici", "https://www.gratis.com/x-p-1"),
                       self.satir("Güneş Kremi", "https://www.gratis.com/x-p-1")]
        self.assertEqual(teslim.ajan1_kontrolleri(cok_islevli, referans)[0], [])
        tekrar = cok_islevli + [self.satir("Nemlendirici", "https://www.gratis.com/x-p-1")]
        self.assertTrue(any(s.startswith("tekrar:") for s in teslim.ajan1_kontrolleri(tekrar, referans)[0]))

    def test_tazelik_kapisi(self):
        referans = datetime.now(ortak.TR)
        satirlar = [self.satir("Ruj", "https://www.gratis.com/r-p-1", saat_once=25),
                    self.satir("Şampuan", "https://www.gratis.com/s-p-1", saat_once=2)]
        sorunlar, _ = teslim.ajan1_kontrolleri(satirlar, referans)
        self.assertTrue(any("24 saatten eski" in s for s in sorunlar))
        self.assertEqual(teslim.bayat_urunler(satirlar, referans), ["Ruj"])   # yalnız Ruj yeniden toplanır

    def test_gercek_arac(self):
        s = self.satir("Ruj", "https://www.gratis.com/r-p-1")
        s["arac"] = "sentetik-fixture"
        self.assertTrue(any(".arac" in x for x in teslim.ajan1_kontrolleri([s], datetime.now(ortak.TR))[0]))


class SemaninNotlari(unittest.TestCase):
    """Sema'nın #126 incelemesi: boş tablo, eksik ürün, robots.txt durum kodu."""

    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp())
        self.eski = (teslim.CIKTI, teslim.RAPORLAR)
        teslim.CIKTI, teslim.RAPORLAR = self.tmp / "ajan1-cikti.csv", self.tmp / "runs"

    def tearDown(self):
        teslim.CIKTI, teslim.RAPORLAR = self.eski

    def test_bos_tablo_cokmez_duser(self):
        ortak.tablo_yaz([], teslim.CIKTI)
        self.assertEqual(teslim.main(["--yeniden-toplama-yok"]), 1)

    def test_eksik_urun_duser_ve_gerekcesi_yazilir(self):
        import json
        teslim.RAPORLAR.mkdir()
        (teslim.RAPORLAR / "r.json").write_text(json.dumps(
            {"basarisiz": [{"urun": "Ruj", "gerekce": "site bırakıldı"}]}), encoding="utf-8")
        satirlar = [{"bizim_urun": u, "urun_url": f"https://x/{u}", "arac": "playwright",
                     "cekilme_zamani": datetime.now(ortak.TR).replace(microsecond=0).isoformat()}
                    for u in sorted(teslim.beklenen_urunler() - {"Ruj"})]
        sorunlar, _ = teslim.ajan1_kontrolleri(satirlar, datetime.now(ortak.TR))
        self.assertEqual(sorunlar, [])
        self.assertEqual(teslim.eksik_urunler(satirlar), ["Ruj"])
        self.assertEqual(teslim.basarisiz_gerekceleri(teslim.son_rapor()), {"Ruj": "site bırakıldı"})

    def test_robots_hata_sayfasi_serbest_okunmaz(self):
        import types
        class Yanit:
            def __init__(self, durum, metin=""):
                self.status, self._m = durum, metin
            def text(self):
                return self._m
        class Baglam:
            def __init__(self, durum):
                self.request = types.SimpleNamespace(get=lambda u: Yanit(durum, "<html>Forbidden</html>"))
            def new_page(self):
                return None
        class Tarayici:
            def __init__(self, durum): self.d = durum
            def new_context(self, **k): return Baglam(self.d)
            def close(self): pass
        acilan = []
        eski_oku, eski_cikti, eski_rapor = gratis.kategori_oku, calistir.CIKTI, calistir.RAPOR_KLASORU
        gratis.kategori_oku = lambda *a: acilan.append(a[1]) or ("x", [])
        calistir.CIKTI, calistir.RAPOR_KLASORU = self.tmp / "c.csv", self.tmp / "r"
        pw = types.ModuleType("playwright.sync_api")
        for durum, beklenen_acilan in ((403, 0), (503, 0)):
            pw.sync_playwright = lambda d=durum: types.SimpleNamespace(
                __enter__=None) and _Ctx(Tarayici(d))
            sys.modules["playwright.sync_api"] = pw
            acilan.clear()
            cikis = calistir.main(["--urun", "Ruj"])
            self.assertEqual(cikis, 2)
            self.assertEqual(len(acilan), beklenen_acilan)   # hiçbir sayfa açılmadı
        gratis.kategori_oku, calistir.CIKTI, calistir.RAPOR_KLASORU = eski_oku, eski_cikti, eski_rapor
        sys.modules.pop("playwright.sync_api", None)


class _Ctx:
    def __init__(self, tarayici):
        self.t = tarayici
    def __enter__(self):
        return __import__("types").SimpleNamespace(chromium=__import__("types").SimpleNamespace(
            launch=lambda **k: self.t))
    def __exit__(self, *a):
        return False



class RedDongusu(unittest.TestCase):
    """#142: Ajan 2 / Ajan 3 red zarfına göre yeniden toplama ve red yanıt raporu."""

    def setUp(self):
        import json, tempfile
        from src.ajan1 import red
        self.red = red
        self.gecici = Path(tempfile.mkdtemp())
        self.satirlar = [
            {"bizim_urun": "Şampuan", "urun_url": "https://www.gratis.com/a-p-1", "liste_fiyati": "239.00",
             "cekilme_zamani": "2026-12-02T19:02:29+03:00"},
            {"bizim_urun": "Ruj", "urun_url": "https://www.gratis.com/b-p-2", "liste_fiyati": "399.00",
             "cekilme_zamani": "2026-12-02T19:02:29+03:00"},
            {"bizim_urun": "Parfüm", "urun_url": "https://www.gratis.com/c-p-3", "liste_fiyati": "899.00",
             "cekilme_zamani": "2026-12-02T19:02:29+03:00"},
        ]
        self.bilinen = {"Şampuan", "Ruj", "Parfüm", "Nemlendirici", "Güneş Kremi", "Masa Lambası"}
        self.json = json

    def zarf(self, alanlar, ad="tur-1-red-ajan3-to-ajan1.json", **ek):
        yol = self.gecici / ad
        yol.write_text(self.json.dumps({"durum": "red", "hedef_ajan": "ajan1", "gerekce": "test",
                                        "sorunlu_alanlar": alanlar, **ek}), encoding="utf-8")
        return yol

    def test_ajan1e_gitmeyen_ya_da_bos_zarf_reddedilir(self):
        yol = self.gecici / "z.json"
        yol.write_text(self.json.dumps({"durum": "red", "hedef_ajan": "ajan2", "gerekce": "x",
                                        "sorunlu_alanlar": ["a"]}), encoding="utf-8")
        with self.assertRaises(self.red.GecersizZarf):
            self.red.zarf_oku(yol)
        with self.assertRaises(self.red.GecersizZarf):
            self.red.zarf_oku(self.zarf([]))

    def test_plan_satirlari_urune_baglar(self):
        z = self.red.zarf_oku(self.zarf(["satir[2].cekilme_zamani", "satir[4].liste_fiyati",
                                         "urunler[0].kaynaklar", "satir[9].liste_fiyati"]))
        plan = self.red.plan_cikar(z, self.satirlar, self.bilinen)
        self.assertEqual((plan["tam"], plan["urunler"]), (False, {"Şampuan", "Parfüm"}))
        self.assertEqual([a["karar"] for a in plan["alanlar"]],
                         ["yeniden_toplama", "yeniden_toplama", "ajan1_disi", "ele_alinamadi"])

    def test_dosya_sorunu_tam_toplama_ister(self):
        plan = self.red.plan_cikar(self.red.zarf_oku(self.zarf(["ajan1_csv.md5"])), self.satirlar, self.bilinen)
        self.assertTrue(plan["tam"])

    def test_yanit_degismeyen_fiyati_kaynak_ajana_iletir(self):
        # Ajan 3: "sayfa 249 TL, tabloda 239 TL"; yeniden toplamada fiyat yine 239 TL çıkarsa
        # sorun Ajan 1 verisinde değil, canlı kontrol kaydındadır.
        yol = self.zarf(["satir[2].liste_fiyati", "satir[3].cekilme_zamani"])
        z = self.red.zarf_oku(yol)
        plan = self.red.plan_cikar(z, self.satirlar, self.bilinen)
        yeni = [dict(self.satirlar[0], cekilme_zamani="2026-12-05T19:10:00+03:00"),
                dict(self.satirlar[1], cekilme_zamani="2026-12-05T19:10:00+03:00")]
        toplama = {"kategori": {"Gratis/Şampuan": {"site_kategorisi": "Şampuanlar"},
                                "Gratis/Ruj": {"site_kategorisi": "Ruj"}}, "basarisiz": []}
        y = self.red.yanit_raporu(z, yol, plan, yeni, toplama)
        self.assertEqual([a["sonuc"] for a in y["alanlar"]], ["degismedi", "duzeltildi"])
        self.assertEqual((y["kaynak_ajan"], y["iletilmesi_onerilen"]), ("ajan3", ["ajan3"]))

    def test_yanit_degisen_fiyat_ve_kaybolan_urun(self):
        yol = self.zarf(["satir[2].liste_fiyati", "satir[4].urun_url"], ad="tur-1-red-ajan2-to-ajan1.json")
        z = self.red.zarf_oku(yol)
        plan = self.red.plan_cikar(z, self.satirlar, self.bilinen)
        yeni = [dict(self.satirlar[0], liste_fiyati="249.00")]   # Parfüm sayfadan kalktı
        toplama = {"kategori": {"Gratis/Şampuan": {"site_kategorisi": "x"},
                                "Gratis/Parfüm": {"site_kategorisi": "y"}}, "basarisiz": []}
        y = self.red.yanit_raporu(z, yol, plan, yeni, toplama)
        self.assertEqual([a["sonuc"] for a in y["alanlar"]], ["duzeltildi", "satir_cikti"])
        self.assertEqual(y["iletilmesi_onerilen"], [])

    def test_toplanamayan_urun_ve_cikis_kodu(self):
        yol = self.zarf(["satir[3].cekilme_zamani"])
        z = self.red.zarf_oku(yol)
        plan = self.red.plan_cikar(z, self.satirlar, self.bilinen)
        y = self.red.yanit_raporu(z, yol, plan, [], {"kategori": {}, "basarisiz": [{"urun": "Ruj"}]})
        self.assertEqual(y["alanlar"][0]["sonuc"], "toplanamadi")
        eski = calistir.RAPOR_KLASORU
        calistir.RAPOR_KLASORU = self.gecici
        try:
            self.assertEqual(calistir._red_yanit_yaz(y, "2026-12-05T19:10:00+03:00"), 2)
            y["ozet"] = {"duzeltildi": 1}
            self.assertEqual(calistir._red_yanit_yaz(y, "2026-12-05T19:11:00+03:00"), 0)
        finally:
            calistir.RAPOR_KLASORU = eski
        self.assertTrue((self.gecici / "2026-12-05T19-10-00+03-00-red-yanit.json").exists())

    def test_ajan1in_duzeltemeyecegi_zarf_toplama_yapmaz(self):
        # Yalnız Ajan 2 çıktısına ait alanlar: toplama yok, yanıt "iletilmeli" der, çıkış 2.
        yol = self.zarf(["urunler[0].kaynaklar"], ad="tur-1-red-ajan3-to-ajan1.json")
        eski = calistir.RAPOR_KLASORU
        calistir.RAPOR_KLASORU = self.gecici
        try:
            self.assertEqual(calistir.main(["--red", str(yol)]), 2)
        finally:
            calistir.RAPOR_KLASORU = eski
        yanit = self.json.loads(next(self.gecici.glob("*-red-yanit.json")).read_text(encoding="utf-8"))
        self.assertEqual(yanit["iletilmesi_onerilen"], ["ajan3"])


def _sahte_tarayici(robots_durumu):
    """Ağa çıkmadan calistir.main'i koşturmak için: robots.txt isteği verilen durumla döner,
    böylece hiçbir sayfa açılmaz ve her ürün 'başarısız' yazılır."""
    import types
    yanit = types.SimpleNamespace(status=robots_durumu, text=lambda: "")
    baglam = types.SimpleNamespace(request=types.SimpleNamespace(get=lambda u: yanit), new_page=lambda: None)
    tarayici = types.SimpleNamespace(new_context=lambda **k: baglam, close=lambda: None)
    pw = types.ModuleType("playwright.sync_api")
    pw.sync_playwright = lambda: _Ctx(tarayici)
    return pw


class AlininIncelemesi(unittest.TestCase):
    """Ali'nin #150 incelemesindeki 3 bulgu ve 2 not; bozuk satır için C kuralı."""

    def setUp(self):
        import json, tempfile
        from src.ajan1 import red
        self.red, self.json = red, json
        self.tmp = Path(tempfile.mkdtemp())
        self.bilinen = {"Şampuan", "Ruj", "Parfüm", "Nemlendirici", "Güneş Kremi", "Masa Lambası"}
        self.tanim = {"Şampuan": {"dahil": ["şampuan"], "haric": ["kuru şampuan"]},
                      "Ruj": {"dahil": ["ruj", "lipstick"], "haric": ["lip balm"]},
                      "Masa Lambası": {"dahil": ["masa lambası"], "haric": []}}
        self.siteler = {"gratis.com": {"Şampuan", "Ruj", "Parfüm", "Nemlendirici", "Güneş Kremi"},
                        "ikea.com.tr": {"Masa Lambası"}}
        s = lambda u, url, f: {k: "" for k in ortak.SUTUNLAR} | {"bizim_urun": u, "urun_url": url, "liste_fiyati": f}
        self.satirlar = [
            s("Şampuan", "https://www.gratis.com/kadin-unisex-sampuan/hask-keratin-sampuan-355-ml-p-10019034", "269.00"),
            s("Ruj", "https://www.gratis.com/makyaj/x-likit-ruj-p-20000001", "390.00"),
        ]

    def zarf(self, alanlar):
        yol = self.tmp / "tur-1-red-ajan2-to-ajan1.json"
        yol.write_text(self.json.dumps({"durum": "red", "hedef_ajan": "ajan1", "gerekce": "test",
                                        "sorunlu_alanlar": alanlar}), encoding="utf-8")
        return self.red.zarf_oku(yol), yol

    def bozuk(self, url_degeri, fazla=("TL",)):
        # Ürün adındaki tırnaksız virgül sütunları bir sağa kaydırmış satır (csv.DictReader biçimi)
        satir = {k: "" for k in ortak.SUTUNLAR}
        satir.update(bizim_urun="Maybelline", kategori="Superstay", rakip_urun_adi="Ruj", rakip_site="x",
                     urun_url="Gratis", bulma_yolu=url_degeri)
        satir[None] = list(fazla)
        return satir

    def plan(self, satirlar, alanlar):
        z, _ = self.zarf(alanlar)
        return self.red.plan_cikar(z, satirlar, self.bilinen, self.tanim, self.siteler)

    # 1. bulgu
    def test_son_rapor_red_yanitini_almaz(self):
        eski = teslim.RAPORLAR
        teslim.RAPORLAR = self.tmp
        try:
            (self.tmp / "2026-12-06T10-00-00+03-00.json").write_text("{}", encoding="utf-8")
            (self.tmp / "2026-12-06T10-00-00+03-00-red-yanit.json").write_text("{}", encoding="utf-8")
            self.assertEqual(teslim.son_rapor().name, "2026-12-06T10-00-00+03-00.json")
        finally:
            teslim.RAPORLAR = eski

    # 2. bulgu + C kuralı
    def test_ciplak_satir_urun_numarasindan_bulunur(self):
        satirlar = self.satirlar + [self.bozuk("https://www.gratis.com/baska-slug-p-10019034?x=1")]
        p = self.plan(satirlar, ["satir[4]"])
        self.assertEqual((p["tam"], p["urunler"]), (False, {"Şampuan"}))
        self.assertIn("ürün numarası", p["alanlar"][0]["neden"])

    def test_ciplak_satir_tek_urunlu_siteden_bulunur(self):
        p = self.plan(self.satirlar + [self.bozuk("https://www.ikea.com.tr/urun/fado-abajur-80096372")], ["satir[4]"])
        self.assertEqual(p["urunler"], {"Masa Lambası"})

    def test_ciplak_satir_adresteki_addan_bulunur(self):
        p = self.plan(self.satirlar + [self.bozuk("https://www.gratis.com/makyaj/loreal-mat-ruj-p-30000003")],
                      ["satir[4]"])
        self.assertEqual((p["tam"], p["urunler"]), (False, {"Ruj"}))
        self.assertIn("ürün adı", p["alanlar"][0]["neden"])

    def test_ciplak_satir_adres_yoksa_hepsi_toplanir_fiyat_yalniz_ipucu(self):
        satir = self.bozuk("adres yok", fazla=("399.00",))
        p = self.plan(self.satirlar + [satir], ["satir[4]"])
        self.assertTrue(p["tam"])
        self.assertEqual(p["alanlar"][0]["karar"], "tam_toplama")
        self.assertEqual(p["alanlar"][0]["fiyat_ipucu"]["araligina_dusen_urunler"], [])  # 399 hiçbir aralıkta değil

    def test_bozuk_satir_yanitta_duzeltildi_ya_da_satir_cikti(self):
        satirlar = self.satirlar + [self.bozuk("https://www.gratis.com/a-p-10019034")]
        z, yol = self.zarf(["satir[4]"])
        p = self.red.plan_cikar(z, satirlar, self.bilinen, self.tanim, self.siteler)
        toplama = {"kategori": {"Gratis/Şampuan": {"site_kategorisi": "Şampuanlar"}}, "basarisiz": []}
        yeni = [dict(self.satirlar[0], urun_url="https://www.gratis.com/a-p-10019034")]
        self.assertEqual(self.red.yanit_raporu(z, yol, p, yeni, toplama)["alanlar"][0]["sonuc"], "duzeltildi")
        self.assertEqual(self.red.yanit_raporu(z, yol, p, [], toplama)["alanlar"][0]["sonuc"], "satir_cikti")

    def test_kismi_toplamada_bozuk_satir_korunmaz(self):
        okunan = self.satirlar + [self.bozuk("x")]
        eski, bozuk = calistir.korunan_satirlar(okunan, {"Ruj"})
        self.assertEqual(([r["bizim_urun"] for r in eski], bozuk), (["Şampuan"], [4]))

    # 3. bulgu
    def test_ham_fiyat_metni_virgullu_okunur(self):
        self.assertEqual(self.red._sayi("239,00 TL"), self.red._sayi("239.00"))
        self.assertEqual(self.red._sayi("₺1.299,90"), self.red._sayi("1299.90"))
        self.assertEqual(self.red._sayi("5.999₺"), self.red._sayi("5999.00"))
        self.assertIsNone(self.red._sayi(""))

    def test_ham_fiyat_metni_ayniysa_degismedi(self):
        satirlar = [dict(self.satirlar[0], ham_fiyat_metni="269,00 TL")]
        z, yol = self.zarf(["satir[2].ham_fiyat_metni"])
        p = self.red.plan_cikar(z, satirlar, self.bilinen)
        yeni = [dict(satirlar[0], ham_fiyat_metni="269,00 TL")]
        y = self.red.yanit_raporu(z, yol, p, yeni, {"kategori": {"Gratis/Şampuan": {"site_kategorisi": "x"}},
                                                     "basarisiz": []})
        self.assertEqual(y["alanlar"][0]["sonuc"], "degismedi")

    # notlar: repo dışı rapor yolu, tam toplamada --urun kısıtının kalkması
    def test_repo_disi_rapor_yolu_cokmez(self):
        eski = calistir.RAPOR_KLASORU
        calistir.RAPOR_KLASORU = self.tmp
        try:
            rapor = self.tmp / "toplama.json"
            rapor.write_text("{}", encoding="utf-8")
            y = {"ozet": {"duzeltildi": 1}, "sorunlu_alan_sayisi": 1, "iletilmesi_onerilen": []}
            self.assertEqual(calistir._red_yanit_yaz(y, "2026-12-06T10:00:00+03:00", rapor), 0)
            self.assertEqual(y["toplama_raporu"], str(rapor))
        finally:
            calistir.RAPOR_KLASORU = eski

    def test_tam_toplamada_urun_kisiti_kalkar(self):
        _, yol = self.zarf(["ajan1_csv.md5"])
        eski = calistir.CIKTI, calistir.RAPOR_KLASORU
        calistir.CIKTI, calistir.RAPOR_KLASORU = self.tmp / "c.csv", self.tmp / "r"
        sys.modules["playwright.sync_api"] = _sahte_tarayici(403)
        try:
            self.assertEqual(calistir.main(["--urun", "Ruj", "--red", str(yol)]), 2)
        finally:
            calistir.CIKTI, calistir.RAPOR_KLASORU = eski
            sys.modules.pop("playwright.sync_api", None)
        rapor = next(r for r in (self.tmp / "r").glob("*.json") if not r.name.endswith("-red-yanit.json"))
        veri = self.json.loads(rapor.read_text(encoding="utf-8"))
        self.assertNotIn("kismi_toplama", veri)
        # Tam toplamada Ajan 1'in bütün ürünleri denenir (D&R eklenince kitaplar da, 26 Aralık).
        self.assertEqual({b["urun"] for b in veri["basarisiz"]},
                         {u for m in calistir.SITELER for u in m.KATEGORILER})



class Guvenilirlik(unittest.TestCase):
    """6 Aralık: güvenli tablo yazma, önceki teslimle karşılaştırma, hata nedeni."""

    def setUp(self):
        import json, tempfile
        self.json = json
        self.tmp = Path(tempfile.mkdtemp())

    def satir(self, urun="Ruj", url="https://www.gratis.com/a-p-1", liste="390.00", tur="liste", ad="X Ruj"):
        return {k: "" for k in ortak.SUTUNLAR} | {"bizim_urun": urun, "urun_url": url, "liste_fiyati": liste,
                                                  "fiyat_turu": tur, "rakip_urun_adi": ad}

    # Güvenli yazma
    def test_tablo_yazilir_ve_kontrolden_gecer(self):
        yol = self.tmp / "t.csv"
        ortak.tablo_yaz([self.satir(ad='Ad, virgüllü "tırnaklı"\nsatır')], yol)
        self.assertIsNone(ortak.tablo_kontrol(yol, 1))
        self.assertFalse((self.tmp / "t.csv.yaziliyor").exists())

    def test_kontrolden_gecmeyen_tablo_eskisinin_yerine_konmaz(self):
        yol = self.tmp / "t.csv"
        ortak.tablo_yaz([self.satir()], yol)
        eski = yol.read_bytes()
        gercek = ortak.tablo_kontrol
        ortak.tablo_kontrol = lambda y, n=None: "satir[2] 20 sütun (beklenen 19)"
        try:
            with self.assertRaises(ortak.TabloBozuk):
                ortak.tablo_yaz([self.satir(), self.satir(url="b")], yol)
        finally:
            ortak.tablo_kontrol = gercek
        self.assertEqual(yol.read_bytes(), eski)
        self.assertFalse((self.tmp / "t.csv.yaziliyor").exists())

    def test_tablo_kontrol_kayan_satiri_bulur(self):
        yol = self.tmp / "t.csv"
        yol.write_text(",".join(ortak.SUTUNLAR) + "\n" + ",".join(["a"] * 19) + "\n" + ",".join(["a"] * 20) + "\n",
                       encoding="utf-8")
        self.assertEqual(ortak.tablo_kontrol(yol), "satir[3] 20 sütun (beklenen 19)")

    # Önceki teslimle karşılaştırma
    def test_taban_son_gecen_teslimdir(self):
        (self.tmp / "2026-12-01T10-00-00+03-00.json").write_text(self.json.dumps(
            {"teslim": {"sonuc": "gecti", "urun_basina": {"Ruj": 90}}}), encoding="utf-8")
        (self.tmp / "2026-12-02T10-00-00+03-00.json").write_text(self.json.dumps(
            {"teslim": {"sonuc": "dustu", "urun_basina": {"Ruj": 20}}}), encoding="utf-8")
        (self.tmp / "2026-12-03T10-00-00+03-00-red-yanit.json").write_text("{}", encoding="utf-8")
        self.assertEqual(calistir.kiyas_tabani(self.tmp), ({"Ruj": 90}, "2026-12-01T10-00-00+03-00.json"))

    def test_yariya_dusen_urun_supheli(self):
        yeni = [self.satir(url=f"u{i}") for i in range(30)] + [self.satir("Parfüm", url=f"p{i}") for i in range(4)]
        dusus, _ = calistir.onceki_ile_karsilastir({"Ruj", "Parfüm"}, yeni, {"Ruj": 90, "Parfüm": 6}, [])
        self.assertTrue(dusus["Ruj"]["supheli"])
        self.assertFalse(dusus["Parfüm"]["supheli"])   # 6 satırlık üründe 2 ürünün çıkması şüphe değil

    def test_etiketsiz_fiyat_sicramasi_yalniz_not(self):
        onceki = [self.satir(liste="390.00"), self.satir(url="k", liste="390.00")]
        yeni = [self.satir(liste="39.00"), self.satir(url="k", liste="39.00", tur="kampanya")]
        _, sicrama = calistir.onceki_ile_karsilastir({"Ruj"}, yeni, {}, onceki)
        self.assertEqual([s["url"] for s in sicrama], ["https://www.gratis.com/a-p-1"])  # kampanyalı olan değil

    def _taban(self, sayilar):
        (self.tmp / "2026-12-02T10-00-00+03-00.json").write_text(self.json.dumps(
            {"teslim": {"sonuc": "gecti", "urun_basina": sayilar}}), encoding="utf-8")

    def test_supheli_dusus_teslimi_dusurur_kabul_edilirse_gecer(self):
        self._taban({"Ruj": 90, "Şampuan": 75})
        satirlar = [self.satir(url=f"u{i}") for i in range(30)] + [self.satir("Şampuan", url=f"s{i}") for i in range(74)]
        eski = teslim.RAPORLAR
        teslim.RAPORLAR = self.tmp
        try:
            self.assertEqual(len(teslim.supheli_dususler(satirlar)), 1)
            self.assertIn("--dusus-kabul", teslim.supheli_dususler(satirlar)[0])
            self.assertEqual(teslim.supheli_dususler(satirlar, ["Ruj"]), [])
            self.assertEqual(teslim.supheli_urunler(satirlar), ["Ruj"])
        finally:
            teslim.RAPORLAR = eski

    def test_basarisiz_yeniden_toplamada_dusus_aklanmaz(self):
        # Ali (#154, P0): şüpheli ürün yeniden toplanırken site hata verirse son rapordaki
        # karşılaştırma boş kalır; teslim yine de tabloya bakıp düşüşü görmeli.
        self._taban({"Ruj": 86})
        (self.tmp / "2026-12-06T10-00-00+03-00.json").write_text(self.json.dumps(
            {"onceki_karsilastirma": {"taban": "x", "urunler": {}},
             "basarisiz": [{"urun": "Ruj", "gerekce": "site bırakıldı (ikinci 429: x)"}]}), encoding="utf-8")
        eski = teslim.RAPORLAR
        teslim.RAPORLAR = self.tmp
        try:
            satirlar = [self.satir(url=f"u{i}") for i in range(30)]
            self.assertEqual(teslim.supheli_urunler(satirlar), ["Ruj"])
            # Hilal: iki hata birlikte — düşüş ve yeniden toplamanın neden başarısız olduğu
            gerekce = teslim.basarisiz_gerekceleri(teslim.son_rapor())
            mesaj = teslim.supheli_dususler(satirlar, (), gerekce)[0]
            self.assertIn("86 → 30", mesaj)
            self.assertIn("Yeniden toplama da başarısız: site bırakıldı (ikinci 429", mesaj)
            self.assertNotIn("sayfa yapısını", mesaj)
        finally:
            teslim.RAPORLAR = eski

    def test_bozuk_tarih_cokertmez(self):
        ref = datetime(2026, 12, 6, 12, 0, tzinfo=ortak.TR)
        satirlar = [self.satir() | {"cekilme_zamani": "dün akşam", "arac": "playwright"},
                    self.satir("Parfüm") | {"cekilme_zamani": "2026-12-06T10:00:00", "arac": "playwright"}]
        self.assertEqual(teslim.bayat_urunler(satirlar, ref), ["Parfüm", "Ruj"])
        sorunlar, _ = teslim.ajan1_kontrolleri(satirlar, ref)
        self.assertEqual(sum("okunamadı" in x for x in sorunlar), 2)

    def test_excelde_acik_tablo_yerine_konmaz(self):
        yol = self.tmp / "t.csv"
        ortak.tablo_yaz([self.satir()], yol)
        eski, gercek = yol.read_bytes(), ortak.os.replace
        def kilitli(a, b):
            raise PermissionError("kilitli")
        ortak.os.replace = kilitli
        try:
            with self.assertRaises(ortak.TabloBozuk) as h:
                ortak.tablo_yaz([self.satir(), self.satir(url="b")], yol)
        finally:
            ortak.os.replace = gercek
        self.assertEqual((h.exception.neden, yol.read_bytes()), ("dosya_acik", eski))
        self.assertFalse((self.tmp / "t.csv.yaziliyor").exists())

    # Hata nedeni
    def neden(self, gerekce, *iz):
        return ortak.hata_nedeni(gerekce, list(iz))["neden"]

    def test_hata_nedenleri(self):
        self.assertEqual(self.neden("robots.txt okunamadı (403); site açılmadı"), "erisim_engeli")
        self.assertEqual(self.neden("robots.txt okunamadı (bağlantı hatası: net::ERR_NAME_NOT_RESOLVED); site açılmadı"),
                         "baglanti")
        self.assertEqual(self.neden("site bırakıldı (ikinci 429: https://x)"), "hiz_siniri")
        self.assertEqual(self.neden("site bırakıldı (ikinci zaman aşımı: https://x)",
                                    {"zaman_asimi": ["Timeout 45000ms exceeded."]}), "zaman_asimi")
        self.assertEqual(self.neden("site bırakıldı (ikinci zaman aşımı: https://x)",
                                    {"zaman_asimi": ["net::ERR_INTERNET_DISCONNECTED at https://x"]}), "baglanti")
        self.assertEqual(self.neden("sayfa açılmadı (HTTP 503)", {"durum": 503}), "site_hatasi")
        self.assertEqual(self.neden("sayfa açılmadı (HTTP 404)", {"durum": 404}), "adres_degisti")
        self.assertEqual(self.neden("robots.txt yasaklıyor, açılmadı"), "robots_yasagi")
        self.assertEqual(self.neden("beklenmeyen hata: KeyError 'ad'"), "kod_hatasi")

    def test_atlatilmis_zaman_asimi_gercek_hatayi_ortmez(self):
        # Ali (#154, P1): ilk denemedeki zaman aşımı atlatıldı, sonra sayfa 404 döndü
        iz = {"zaman_asimi": ["Timeout 45000ms exceeded."], "durum": 404}
        self.assertEqual(self.neden("sayfa açılmadı (HTTP 404)", iz), "adres_degisti")
        iz = {"zaman_asimi": ["net::ERR_CONNECTION_RESET"], "durum": 200,
              "sayfa_teshisi": {"urun_baglantisi": 24, "bot_isareti": False, "sonuc_yok_yazisi": False}}
        self.assertEqual(self.neden("ürün kartı bulunamadı (yeniden yüklemede de)", iz), "tasarim_degisti")

    def test_denenmeyen_urun_birakilma_nedenini_alir(self):
        rapor = {"kategori": {}, "basarisiz": [
            {"site": "Gratis", "urun": "Ruj", "gerekce": "site bırakıldı (ikinci 429: x)"},
            {"site": "Gratis", "urun": "Parfüm", "gerekce": "denenmedi: site bırakıldı (ikinci 429: x)"}]}
        calistir.nedenleri_yaz(rapor)
        self.assertEqual([b["neden"] for b in rapor["basarisiz"]], ["hiz_siniri", "hiz_siniri"])

    def test_sayfa_icerigine_gore_neden(self):
        kart_yok = "ürün kartı bulunamadı (yeniden yüklemede de)"
        teshis = lambda **k: {"durum": 200, "sayfa_teshisi": {"urun_baglantisi": 0, "bot_isareti": False,
                                                               "sonuc_yok_yazisi": False} | k}
        self.assertEqual(self.neden(kart_yok, teshis(bot_isareti=True)), "bot_dogrulamasi")
        # Sayfada ürün varken (ör. bülten formundaki captcha) doğrulama sayılmaz: tasarım değişmiş
        self.assertEqual(self.neden(kart_yok, teshis(bot_isareti=True, urun_baglantisi=24)), "tasarim_degisti")
        self.assertEqual(self.neden(kart_yok, teshis(sonuc_yok_yazisi=True)), "sonuc_yok")
        self.assertEqual(self.neden(kart_yok, teshis()), "belirlenemedi")

    def test_sayfa_teshisi_metni_rapora_yazmaz(self):
        import types
        sayfa = types.SimpleNamespace(evaluate=lambda js: {"baslik": "Just a moment...", "metin": "Checking your browser",
                                                           "iframe": "", "urun_baglantisi": 0})
        t = ortak.sayfa_teshisi(sayfa)
        self.assertEqual((t["bot_isareti"], "metin" in t), (True, False))

    def test_basarisiz_kategoriye_neden_ve_oneri_yazilir(self):
        eski = calistir.CIKTI, calistir.RAPOR_KLASORU
        calistir.CIKTI, calistir.RAPOR_KLASORU = self.tmp / "c.csv", self.tmp / "r"
        sys.modules["playwright.sync_api"] = _sahte_tarayici(403)
        try:
            self.assertEqual(calistir.main(["--urun", "Ruj"]), 2)
        finally:
            calistir.CIKTI, calistir.RAPOR_KLASORU = eski
            sys.modules.pop("playwright.sync_api", None)
        rapor = next((self.tmp / "r").glob("*.json"))
        b = self.json.loads(rapor.read_text(encoding="utf-8"))["basarisiz"][0]
        self.assertEqual(b["neden"], "erisim_engeli")
        self.assertIn("Öneri:", teslim.basarisiz_gerekceleri(rapor)["Ruj"])

    def test_red_yanitinda_toplanamama_nedeni(self):
        from src.ajan1 import red
        yol = self.tmp / "tur-1-red-ajan2-to-ajan1.json"
        yol.write_text(self.json.dumps({"durum": "red", "hedef_ajan": "ajan1", "gerekce": "x",
                                        "sorunlu_alanlar": ["satir[2].cekilme_zamani"]}), encoding="utf-8")
        z = red.zarf_oku(yol)
        plan = red.plan_cikar(z, [self.satir()], {"Ruj"})
        b = {"urun": "Ruj", **ortak.hata_nedeni("site bırakıldı (ikinci 429: x)")}
        y = red.yanit_raporu(z, yol, plan, [], {"kategori": {}, "basarisiz": [b]})
        self.assertEqual(y["alanlar"][0]["sonuc"], "toplanamadi")
        self.assertIn("429", y["alanlar"][0]["neden"])
        self.assertIn("bekleyip", y["alanlar"][0]["oneri"])


class TonEsitleyici(unittest.TestCase):
    """Ton eşitleyici kremler (7 Aralık): Tuana'nın 29 Kasım etiketleriyle birebir."""
    @classmethod
    def setUpClass(cls):
        cls.T = ortak.eslesme_tanimlari()
        cls.S = ortak.bas_isim_sozlugu(cls.T, "Kozmetik")

    def e(self, ad, kategori="Güneş Ürünleri"):
        return ortak.eslestir(ad, self.T["Güneş Kremi"], kategori, self.S, (), "Güneş Kremi")

    def test_etiketli_set(self):
        import csv
        yol = KOK / "data" / "ajan1-eslesme-etiket-29kasim.csv"
        with open(yol, encoding="utf-8") as f:
            satirlar = [s for s in csv.DictReader(f) if s["bizim_urun"] == "Güneş Kremi"
                        and ortak.TON_ESITLEYICI.search(ortak._kucuk(s["rakip_urun_adi"]))]
        self.assertEqual(len(satirlar), 21)  # 18 Doğru, 3 Yanlış
        for s in satirlar:
            elendi = self.e(s["rakip_urun_adi"]) == ("haric", "ton eşitleyici krem")
            self.assertEqual(elendi, s["etiket"] == "Yanlış", s["rakip_urun_adi"])

    def test_gunes_ifadesi_varsa_kalir(self):
        self.assertNotEqual(self.e("Innisfree Tone Up 50+SPF Güneş Kremi Pembe 50 ml")[0], "haric")
        self.assertNotEqual(self.e("Dermokil Işıltılı Ton Eşitleyici 50+SPF Sun Stick Krem 20 gr")[0], "haric")
        self.assertNotEqual(self.e("Cream Co. Everyday Color Corrector SPF50 Ton Eşitleyici Renkli "
                                   "Güneş Koruyucu 40 ml")[0], "haric")

    def test_gunes_ifadesi_yoksa_elenir(self):
        self.assertEqual(self.e("Bionnex Pigmentia Yüz ve Boyun Bölgesi İçin Cilt Tonu Eşitleyici Krem 30+SPF 30 ml"),
                         ("haric", "ton eşitleyici krem"))
        self.assertEqual(self.e("MIA KLINIKA TONE-UP 50 SPF+ CICA KREM 30 ML"), ("haric", "ton eşitleyici krem"))

    def test_yalniz_gunes_kremi(self):
        ad = "Maruderm Cica Cilt Tonu Eşitleyici 15SPF Krem 30 ml"
        self.assertNotEqual(ortak.eslestir(ad, self.T["Nemlendirici"], None, self.S, (), "Nemlendirici"),
                            ("haric", "ton eşitleyici krem"))


class Bauhaus(unittest.TestCase):
    """Bauhaus ikinci kaynak (7 Aralık): robots, sayfa adresi, fiyat ve stok."""
    ROBOTS = ("User-agent: *\nDisallow: /admin/\nDisallow: /urun\nDisallow: /me/\nDisallow: /sepet\n"
              "Disallow: /search?q\nDisallow: /searchprime?q\nDisallow: /*?sort=\nDisallow: /*&sort=\n")

    def test_robots(self):
        r = ortak.Robots(self.ROBOTS)
        taban = bauhaus.KATEGORILER["Masa Lambası"][1][len(bauhaus.ALAN):]
        self.assertTrue(r.izin_var_mi(taban))
        self.assertTrue(r.izin_var_mi(bauhaus.sayfa_adresi(taban, 5)))
        self.assertTrue(r.izin_var_mi("/nisaluce-banker-masa-lambasi-61605147"))       # ürün adresi
        self.assertFalse(r.izin_var_mi("/service/list/category?id=175&pg=2&sort=0&filter=1"))  # kaydırma servisi

    def test_sayfa_adresi(self):
        self.assertEqual(bauhaus.sayfa_adresi("https://x/k", 1), "https://x/k")
        self.assertEqual(bauhaus.sayfa_adresi("https://x/k", 5), "https://x/k?sayfa=5")

    def test_indirimli_fiyat(self):
        f = bauhaus.kart_fiyatlari(["Nisaluce Banker Masa Lambası", "(1)", "5.700,00 TL %47", "2.990,00 TL",
                                    "Ücretsiz Kargo"], "Nisaluce Banker Masa Lambası", ["5.700,00 TL"])
        self.assertEqual((f["liste"], f["indirimli"], f["ham"]), (5700.0, 2990.0, "2.990,00 TL"))
        self.assertTrue(f["ustu_cizili_dogrulandi"])

    def test_tek_fiyat(self):
        f = bauhaus.kart_fiyatlari(["Led Dokunmatik Masa Lambası", "399,00 TL", "Sadece Mağazada"], "x")
        self.assertEqual((f["liste"], f["indirimli"], f["ham"]), (399.0, None, "399,00 TL"))
        self.assertIsNone(bauhaus.kart_fiyatlari(["Ad", "Ücretsiz Kargo"], "Ad"))

    def test_beni_bilgilendir_stok_yok(self):
        T = ortak.eslesme_tanimlari()
        kart = {"ad": "Eglo Basic Masa Lambası Siyah", "markalar": ["Eglo"], "url": "/eglo-basic-masa-lambasi-siyah-61143841",
                "satirlar": ["Eglo Basic Masa Lambası Siyah", "1.989,00 TL", "Beni Bilgilendir"], "rozet": [],
                "ustu_cizili": [], "bulma_yolu": "https://www.bauhaus.com.tr/k s.1", "cekilme_zamani": ortak.simdi()}
        satirlar, _ = calistir.isle("Masa Lambası", "Masa Lambası", [kart], T, ortak.web_liste_fiyatlari(), {},
                                    "Bauhaus", bauhaus, None, ortak.bas_isim_sozlugu(T, "Ev & Yaşam"))
        self.assertEqual(satirlar[0]["stok_durumu"], "yok")
        self.assertEqual(satirlar[0]["rakip_site"], "Bauhaus")
        self.assertEqual(satirlar[0]["urun_url"], "https://www.bauhaus.com.tr/eglo-basic-masa-lambasi-siyah-61143841")

    def test_sitelerde(self):
        self.assertIn(bauhaus, calistir.SITELER)

    def test_basarisiz_sitenin_eski_satirlari_kalir(self):
        # 7 Aralık: IKEA listesi gelmedi, Bauhaus toplandı; eski IKEA satırları silinmemeli.
        s = lambda site, url: {"bizim_urun": "Masa Lambası", "rakip_site": site, "urun_url": url}
        okunan = [s("IKEA", "https://www.ikea.com.tr/urun/a"), s("Bauhaus", "https://www.bauhaus.com.tr/eski-1")]
        eski, _ = calistir.korunan_satirlar(okunan, {("Masa Lambası", "Bauhaus")})
        self.assertEqual([r["rakip_site"] for r in eski], ["IKEA"])
        eski, _ = calistir.korunan_satirlar(okunan, {"Masa Lambası"})   # ürün adı: bütün siteleri
        self.assertEqual(eski, [])

    def test_eksik_kaynak(self):
        s = lambda urun, site: {"bizim_urun": urun, "rakip_site": site}
        satirlar = [s("Masa Lambası", "Bauhaus")] + [s(u, "Gratis") for u in gratis.KATEGORILER]
        self.assertEqual(teslim.eksik_kaynaklar(satirlar), [("Masa Lambası", "IKEA")])
        self.assertEqual(teslim.eksik_kaynaklar(satirlar + [s("Masa Lambası", "IKEA")]), [])
        self.assertEqual(teslim.eksik_kaynaklar([s(u, "Gratis") for u in gratis.KATEGORILER]), [])  # eksik ürün ayrı


if __name__ == "__main__":
    unittest.main()
