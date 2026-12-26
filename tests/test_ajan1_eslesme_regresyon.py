"""Ajan 1 eşleştirme regresyon testi (Hilal, 26 Aralık).

Tuana'nın elle etiketlediği 407 satır (29 Kasım geliştirme seti 364 + 2 Aralık test seti 43)
bugünkü eşleştirme ve eleme kurallarından yeniden geçirilir. Her satırda kural kararı etiketle
aynı olmalıdır: "Doğru" satır kabul edilip medyana girmeli, "Yanlış" satır dışarıda kalmalı.

Bu test yeni veride doğruluk ölçmez; bir kural değişikliğinin daha önce doğru kurulmuş
eşleşmeleri bozup bozmadığını yakalar. Yeni etiketleme gerektirmez, saniyeler içinde çalışır.

Veri: data/ajan1-eslesme-regresyon.csv. Etiketler iki etiket dosyasından, ad, fiyat ve stok
etiketlenen anki data/ajan1-cikti.csv'den alındı (29 Kasım MD5 728c538d, commit 6a60e15;
2 Aralık MD5 396697c0, commit f964f7b). Site kategorisi bugünkü KATEGORILER tablosundan gelir;
kartın marka listesi kaydedilmediği için boş verilir (testlerdeki eski davranış).

Bu test kırmızıya dönerse: listelenen satırlara bakın. Değişiklik bilerek yapıldıysa
(ör. yeni bir eleme kuralı doğru bir satırı da eliyorsa) kararı ekip birlikte verir ve
docs/ajan1-eslesme-dogrulugu.md'ye yazılır; etiket dosyası değiştirilmez.
"""
import csv
import unittest

from src.ajan1 import bauhaus, gratis, ikea, ortak

VERI = ortak.KOK / "data" / "ajan1-eslesme-regresyon.csv"
ETIKET_DOSYALARI = {
    "gelistirme_29kasim": ortak.KOK / "data" / "ajan1-eslesme-etiket-29kasim.csv",
    "test_2aralik": ortak.KOK / "data" / "ajan1-eslesme-etiket-2aralik-test.csv",
}
SITE_MODULLERI = {"Gratis": gratis, "IKEA": ikea, "Bauhaus": bauhaus}


def oku(yol):
    with open(yol, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def kural_karari(satir, tanimlar, liste_fiyatlari, sozlukler):
    """Bugünkü kurallarla: (kabul mü, açıklama). Kabul = eşleşir ve medyana girer."""
    urun = satir["bizim_urun"]
    tanim = tanimlar[urun]
    site_kategorisi = SITE_MODULLERI[satir["rakip_site"]].KATEGORILER[urun][0]
    karar, ayrinti = ortak.eslestir(satir["rakip_urun_adi"], tanim, site_kategorisi,
                                    sozlukler[tanim["kategori"]], (), urun)
    if karar != "dahil":
        return False, f"{karar}: {ayrinti}"
    elendi = ortak.eleme_gerekcesi(urun, satir["rakip_urun_adi"], float(satir["liste_fiyati"]),
                                   liste_fiyatlari[urun][1], satir["stok_durumu"])
    return (not elendi), (f"elendi: {elendi}" if elendi else "kabul")


class EslesmeRegresyonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.satirlar = oku(VERI)
        cls.tanimlar = ortak.eslesme_tanimlari()
        cls.liste = ortak.web_liste_fiyatlari()
        kategoriler = {t["kategori"] for t in cls.tanimlar.values()}
        cls.sozlukler = {k: ortak.bas_isim_sozlugu(cls.tanimlar, k) for k in kategoriler}

    def test_veri_etiket_dosyalariyla_ayni(self):
        # Regresyon verisi etiket dosyalarından sapmamalı: aynı satır, aynı adres, aynı etiket.
        for set_adi, yol in ETIKET_DOSYALARI.items():
            beklenen = {e["no"]: (e["urun_url"], e["etiket"]) for e in oku(yol)}
            bulunan = {s["no"]: (s["urun_url"], s["etiket"]) for s in self.satirlar if s["set"] == set_adi}
            self.assertEqual(bulunan, beklenen, set_adi)

    def test_satir_sayilari(self):
        say = lambda set_adi, etiket=None: sum(1 for s in self.satirlar if s["set"] == set_adi
                                                and (etiket is None or s["etiket"] == etiket))
        self.assertEqual(say("gelistirme_29kasim"), 364)
        self.assertEqual(say("gelistirme_29kasim", "Yanlış"), 12)
        self.assertEqual(say("test_2aralik"), 43)

    def test_her_satirda_kural_etiketle_ayni(self):
        bozulan = []
        for s in self.satirlar:
            kabul, aciklama = kural_karari(s, self.tanimlar, self.liste, self.sozlukler)
            if kabul != (s["etiket"] == "Doğru"):
                bozulan.append(f"{s['set']} no {s['no']} ({s['bizim_urun']}, etiket {s['etiket']}, "
                               f"kural {aciklama}): {s['rakip_urun_adi']}")
        self.assertEqual(bozulan, [], "Kural kararı etiketle uyuşmayan satırlar:\n" + "\n".join(bozulan))

    def test_dogruluk_ozeti(self):
        # Sunumdaki sayıların bugün de geçerli olduğunu gösterir: geliştirme setinde 352 doğru
        # eşleşmenin hepsi kabul, 12 yanlışın hepsi dışarıda; test setinde 43/43.
        ozet = {}
        for s in self.satirlar:
            kabul, _ = kural_karari(s, self.tanimlar, self.liste, self.sozlukler)
            anahtar = (s["set"], s["etiket"], kabul)
            ozet[anahtar] = ozet.get(anahtar, 0) + 1
        self.assertEqual(ozet, {
            ("gelistirme_29kasim", "Doğru", True): 352,
            ("gelistirme_29kasim", "Yanlış", False): 12,
            ("test_2aralik", "Doğru", True): 43,
        })


if __name__ == "__main__":
    unittest.main()
