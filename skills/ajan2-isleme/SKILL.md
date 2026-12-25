---
name: ajan2-isleme
description: Ajan 2'nin (analiz) ikinci aşaması. Kontrolden geçen rakip satırlarını web fiyatlı sentetik siparişlerle birleştirir; ürün başına rakip medyanı, fiyat farkı, satış adedi, ciro, ürünler arası Pearson ilişkisi ve kural tabanlı kampanya önerisi üretir. Rakip tablosu alındıktan sonra analiz için ya da liste fiyatı değiştiğinde kullan.
---

# ajan2-isleme: Rakip fiyatı × sipariş analizi (Ajan 2)

**Rol:** Ajan 2 (analiz) · **Sahibi:** Tuğba Tuana Kaygısız · **Issue:** #115 · **Önceki aşama:** `ajan2-alma` · **Sonraki:** `ajan2-teslim`

Uydurma sayı yazılmaz. Her sayı bir dosyadan ya da betik hesabından gelir ve `kaynaklar` alanında izlenir.

## Girdiler

| Girdi | Dosya |
|---|---|
| Kontrol edilmiş rakip satırları | `ajan2-alma` çıktısı |
| Eşleşme ve eleme kuralları | `docs/eslesme-tanimlari.md` |
| Web fiyatlı ürün listesi | `data/urun-listesi-web.csv` (`kategori,urun,liste_fiyati`, isteğe bağlı `birim_miktar`, #183) |
| Web fiyatlı sentetik siparişler | `data/siparisler-web.csv` (8.208 satır, MD5 `628b4351…`) |

## Hesaplar (`src/ajan2_analiz.py` → `isleme()`)

1. **Ürün kümesi:** Ajan 1 tablosunda geçen ürünler, tabloda ilk görüldükleri sırayla. Rakip satırı olmayan ürün çıktıya girmez.
2. **Eleme (satır silinmez).** Bir satır şu durumlarda medyana girmez:
   - Ajan 1'in `elendi` gerekçesi varsa.
   - **Saklama Kabı Seti istisnası:** Bu üründe `çoklu paket` gerekçesi yok sayılır, çünkü ürün zaten bir set (eşleşme kuralı 5). Tekli kap Ajan 1'de elenir.
   - **Aynı boy (#183):** Ürün listesinde ürünün `birim_miktar`ı yazıyorsa (ör. `300 ml`) yalnız aynı boydaki rakip satırları medyana girer. Farklı boy `farklı boy (500 ml, bizim boy 300 ml)`, boyu boş ya da okunamayan satır `boy bilinmiyor` gerekçesiyle elenir. `l`/`lt` ml'ye, `kg` gr'a çevrilir; ml ile gr hiçbir zaman eşit sayılmaz. Fiyat ml'ye bölünmez: büyük boyun ml fiyatı genelde daha ucuzdur. Boyu boş olan ürün (Ruj, Masa Lambası, Saklama Kabı Seti) eskisi gibi tüm rakiplerle karşılaştırılır. Boy seçimi Ajan 1'in (Hilal) işidir ve `docs/eslesme-tanimlari.md`'de yazar.
   - Rakibin normal fiyatı (`liste_fiyati`) liste fiyatımızın 0,3 katından düşük ya da 3 katından yüksekse: `fiyat bandı dışı`. Ajan 1 işaretlemediyse Ajan 2 yakalar. **Karşılaştırma fiyatı 12 Aralık kararıyla (#169) her zaman `liste_fiyati`dır:** bizim yalnız normal fiyatımız var; rakibin geçici indirimi (ör. Gratis'in sitenin tamamındaki %60 "Kampanya Fiyatı") karşılaştırmaya alınmaz, ayrı not olarak raporlanır (adım 3a). Ajan 1 ve Ajan 3 aynı kuralı uygular.
   - `stok_durumu = yok` ise `stok yok`. `bilinmiyor` medyana girer.
   - `kdv_dahil = hayir` ise `KDV temeli karşılaştırılamaz`. Kaynaklı KDV oranı olmadan dönüşüm yapılmaz.
   - Medyandan çıkan her satır `elenen_rakip_sayisi`'na sayılır ve kaynak kaydının `secim` alanında gerekçesiyle görünür. Ajan 1'in işaretlemediği KDV satırlarının hangi sayaca yazılacağı PR #117'de soruldu; cevap farklı gelirse yalnız `SAYILMAYAN_SAYAC` sabiti değişir.
   - Makul aralık (0,4x–2,5x; Kitap 0,5x–2x) ve `eslesme_guveni` Ajan 1'in işaretidir. Ajan 2 değiştirmez; `dusuk` güvenli satırlar da medyana girer.
3. **Rakip medyanı:** Medyana giren satırların `liste_fiyati` değerlerinin medyanı. Çift sayıda gözlemde ortadaki ikisinin ortalaması alınır, gözlem yoksa `null`.
3a. **Kampanya notu (`kampanya_notu`):** Medyana giren satırlardan `indirimli_fiyat` dolu olanlar ayrı hat olarak özetlenir: `indirimli_rakip_sayisi`, `indirimli_pay_yuzde` (medyana girenlere oranı), `ortalama_indirim_yuzde` (liste fiyatına göre, satır başına ortalama), `indirimli_medyan_fiyati`. İndirimli satır yoksa sayı 0, diğerleri `null` (pay, medyana giren satır varsa 0). Bu sayılar öneriyi değiştirmez; gerekçenin sonuna not olarak eklenir. İndirimli satırın kaynak kaydı `kampanya_notu.*` alanlarını da kapsar. Oranlar aynı günün fiyatlarından hesaplandığı için enflasyon düzeltmesi gerekmez.
4. **Fiyat farkı:** `100 × (bizim − medyan) / medyan`. Pozitif değer bizim fiyatın yüksek olduğunu gösterir. Medyan yoksa `null`.
5. **Satış:** Sipariş dönemindeki `Teslim Edildi` satırlarının `adet` ve `toplam_tutar` toplamı; iade ve iptal hariç. Dönem verilmezse verinin ilk ve son günü kullanılır. `--baslangic` ve `--bitis` birlikte verilir ve başlangıç bitişten sonra olamaz; aksi hâlde betik hata verir.
6. **İlişki:** Fiyat farkı tanımlı ürünler üzerinden fark–adet ve fark–ciro Pearson katsayıları. İkiden az ürün ya da sıfır varyans varsa `null`. Ara hesap yuvarlanmaz. JSON'da para, medyan ve yüzde iki, korelasyon altı ondalığa yuvarlanır (eşit yarıda çifte).
7. **Öneri (kural tabanlı):**
   - Medyan yok → `veri_topla`.
   - **Veri yetersiz (#183):** Boyu yazan üründe aynı boyda `ASGARI_AYNI_BOY_RAKIP` (3, `--asgari_rakip`) kadar geçerli rakip yoksa → `veri_topla`, gerekçe "Veri yetersiz: 300 ml boyunda 2 geçerli rakip var, en az 3 gerekir". Neden 3: bir ya da iki rakipte "medyan" tek bir sitenin fiyatı ya da iki fiyatın ortalamasıdır; üç rakipte ortadaki değer iki yandan sınırlanır. Ajan 3'ün canlı kontrolündeki `CANLI_ASGARI` da 3'tür. Boyu yazan üründe gerekçe "300 ml boyunda 14 rakiple karşılaştırıldı (59 farklı ya da bilinmeyen boy elendi)" ile başlar.
   - **Maliyet (#184):** Ajan 2 kâr hesaplamaz ve maliyet uydurmaz. `--maliyet` (kullanıcının yüklediği `urun,birim_maliyet_tl,kaynak,uretim_zamani` CSV'si) verilmezse fiyat önerisi olan her gerekçenin sonuna "Maliyet girilmedi: kârlılık denetlenmez…" yazılır, `kar_durumu = maliyet_eksik`. Verilirse ve ürünün geçerli maliyeti varsa "Maliyet girildi: önerilen fiyatın kârlılığını Ajan 3 denetler…" yazılır, `kar_durumu = denetim_bekliyor`. Ajan 3'e aynı dosya verilmelidir; Ajan 2 tutarı okumaz.
   - **Masa Lambası** → her durumda `veri_topla`. Gerekçeye karar 5 sınırlaması yazılır: liste fiyatı 399 TL, 1.197 TL üst bant, yanlı örneklem.
   - Üç yönlü karar (#185): fark %10'dan büyük → `kampanya_test_et` (düşür); −%10'dan küçük → `fiyati_artir` (artır); arada, tam ±%10 dâhil → `fiyati_koru`. Gerekçe farkı ve kaç rakibe bakıldığını yazar. Eşikler Ajan 2'nin kararıdır (`KAMPANYA_ESIGI`, `ARTIRMA_ESIGI`); değişirse bu skill ve testler birlikte güncellenir. Masa Lambası (sınırlı ürün) yine `veri_topla`.
   - Maliyet verisi olmadığından `kar_durumu = maliyet_eksik`. Kâr iddiası ya da otomatik onay verilmez; kâr kararı Ajan 3'ündür.
8. **Önerilen fiyat (Ajan 3'ün kâr denetimi için, #120 kararı, 28 Kasım):**
   - `fiyati_koru` → web liste fiyatı (kaynak: `data/urun-listesi-web.csv`).
   - `fiyati_artir` → rakip medyanı, iki ondalık; fark −%10'dan küçük olduğu için her zaman liste fiyatının üstündedir ve medyanı geçmez. Kaynak `…; rakip_medyan_fiyati; fiyati_artir`.
   - `kampanya_test_et` → rakip medyanı, iki ondalık (kaynak: Ajan 2 JSON'undaki `rakip_medyan_fiyati`). Fark %10'dan büyük olduğu için bu fiyat her zaman liste fiyatının altındadır. Ajan 3 reddinden sonra bu fiyat ara fiyatla değişebilir (kaynak `…; ara_fiyat; reddedilen=…`, bkz. `ajan2-teslim`).
   - `veri_topla` → fiyat yazılmaz; Ajan 3 bu ürüne onay vermez.
   - İndirim yüzdesi uydurulmaz: önerilen fiyat, kaynağı izlenen bir sayıdır. Maliyetin altında kalıyorsa Ajan 3 gerekçeli red (`ajan2`) döner.

## Sipariş verisi ve liste fiyatı değişikliği

- Web fiyatlı veri şu komutla üretilir. MD5'i `docs/veri-sozlugu.md` ile karşılaştırılır:
  `python src/simulasyon.py --urun_listesi data/urun-listesi-web.csv --cikti data/siparisler-web.csv`
  Varsayılan dosya `data/siparisler-g2.csv` (MD5 `1b7f765e…`) değiştirilmez.
- Bir ürünün liste fiyatı değişirse dört şey birlikte güncellenir: `data/urun-listesi-web.csv`, `docs/eslesme-tanimlari.md`'deki TL bantları, `data/siparisler-web.csv` ve MD5. Ajan 3 (Sema) testleri yeniden koşar ve `tests/test-log.md`'ye yazar. Masa Lambası'nın 399 TL'si karar 5 gereği bu teslimde değişmez.

## Bilinen sınırlamalar

- Sipariş verisi simülasyondur. Pearson ilişkisi simülasyon kurgusundan gelir; nedensellik ya da gerçek satış etkisi çıkarılmaz.
- Spor Ayakkabı ve Kahve Makinesi eski liste fiyatında (`docs/eslesme-tanimlari.md`).
- Eşleşme yalnız `benzer`. `birebir` eşleşme ve kozmetikte ml başı fiyat sonraki haftalara kaldı.

## Ne zaman üretmez

- Alma reddettiyse analiz yapılmaz.
- İstenen sayı bir dosyada ya da betik hesabında yoksa tahmin edilmez.
- Elenmiş satırları silme isteği reddedilir; satırlar işaretli kalır.

## Nasıl çalıştırılır

Ajana: "ajan2-isleme skill'ini kullanarak alınan rakip tablosunu siparişlerle birleştir ve öneri üret."
Elle: `python src/ajan2_analiz.py --girdi data/<ajan1-tablosu>.csv`

## Üretim kaydı

27 Kasım 2026: Eski `ajan2-analiz` skill'inin 2.–5. adımlarından, #115 için Claude (Claude Code) ile yazıldı; Tuğba Tuana Kaygısız'ın incelemesine sunuldu.
28 Kasım 2026: 8. madde (önerilen fiyat) #120'deki karardan sonra Claude (Claude Code) ile eklendi. Kampanya fiyatının rakip medyanı olması Tuğba Tuana Kaygısız'ın kararıdır.
