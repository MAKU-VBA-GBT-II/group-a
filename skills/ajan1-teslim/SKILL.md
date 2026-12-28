---
name: ajan1-teslim
description: Ajan 1'in (toplama) son aşaması. 19 sütunlu rakip fiyat tablosunu ortak sözleşmeye göre kontrol eder, tazelik kapısından geçirir, dosyaya yazar ve Ajan 2 ile Ajan 3'e devreder. İşleme bittikten sonra kullan.
---

# ajan1-teslim: Kontrol, tazelik kapısı ve devir (Ajan 1)

**Sahibi:** Hilal Elçin Şahin · **Issue:** #114 · **Önceki:** `ajan1-isleme` · **Alıcılar:** Ajan 2 (Tuğba, #115), Ajan 3 (Sema, #116)

## Kısaca

- **Aynı kapı:** Tabloyu Ajan 2'nin kendi `alma()` fonksiyonundan geçirir, Ajan 3'ün ek kuralını da kontrol eder. Kurallar kopyalanmadığı için kapılar ayrışmaz.
- **Tazelik:** 24 saati geçen ürün bir kez yeniden toplanır; yine olmazsa dosya gönderilmez.
- **Eksik ve düşüş:** Her ürünün ve her sitenin satırı var mı, ürün başına satır sayısı yarıdan fazla düştü mü bakar.
- **Kayıt:** Tabloyu güvenli yazar; MD5'i ve Ajan 2/3'ün 72 saatinin dolacağı zamanı rapora yazar; özeti fiyat hafızasına ekler.
- **Red gelirse:** Yalnız sorunlu ürünleri yeniden toplar ve her alan için sonucu yazar (düzeltildi, değişmedi, toplanamadı…).
- **Çıktısı:** `data/ajan1-cikti.csv` ve `runs/ajan1/` raporu Ajan 2'ye ve Ajan 3'e gider.

## 1. Ajan 2 ve Ajan 3'ün kapılarıyla aynı kontroller
Ajan 2'nin `ajan2-alma` ve Ajan 3'ün `ajan3-alma` skill'lerinde dosyayı reddettiren her kural, göndermeden önce burada da kontrol edilir (sözleşme: `docs/mesaj-bicimi.md`, `docs/ajan1-cikti-semasi.md`):
1. Dosyada en az bir satır var; 19 sütun, şemadaki sırayla; zorunlu alanlar dolu.
2. Her sütunda yalnızca izinli değerler var (`eslesme_yontemi = benzer`, `eslesme_guveni`, `fiyat_turu`, `kdv_dahil`, `para_birimi = TRY`, `stok_durumu`, `rakip_site`).
3. `bizim_urun` ve `kategori` web fiyatlı ürün listesinde birebir aynı çift olarak var.
4. Fiyatlar sonlu, pozitif, nokta ondalıklı ve tam iki haneli (`1299.90`); `indirimli_fiyat` doluysa liste fiyatından küçük ve `fiyat_turu` ≠ `liste`.
5. `ham_fiyat_metni`'nden okunan sayı karşılaştırma fiyatıyla aynı.
6. `urun_url` https, arama sayfası değil ve `rakip_site`'nin kendi alan adında (Gratis → gratis.com, IKEA → ikea.com.tr).
7. `bulma_yolu` biçimi: `<https adresi> s.<sayfa no>`.
8. `elendi` yalnızca izinli gerekçelerden.
9. `cekilme_zamani` `+03:00` saat dilimiyle yazılmış ve gelecek tarihli değil.
10. `arac` gerçek aracı gösteriyor (`playwright`); `sentetik-fixture` yalnız test verisinde kullanılır.

11. Ajan 1'in topladığı her ürünün tabloda en az bir satırı var. Hiç satırı olmayan ürün (toplanamadı ya da bütün kartları elendi/kararsız kaldı) bir kez yeniden toplanır; yine yoksa dosya gönderilmez, eksik ürün gerekçesiyle ekrana ve rapora yazılır. Boş tablo da düşer. Birden çok siteden toplanan üründe (Masa Lambası: IKEA + Bauhaus) her sitenin en az bir satırı olmalı; bir site hiç görünmüyorsa aynı kuralla `eksik kaynak` olarak düşer *(7 Aralık)*.

12. **Önceki teslimle karşılaştırma:** Toplanan her ürünün satır sayısı, teslimden geçmiş en son toplamanınkiyle karşılaştırılır. Yarıdan fazla düşmüşse (ve önceki sayı en az 10 ise) ürün şüphelidir: bir kez yeniden toplanır, yine düşükse teslim düşer. Düşüş gerçekse (site o kategoride gerçekten daha az ürün satıyorsa) kullanıcı onaylar: `python -m src.ajan1.teslim --dusus-kabul "Ruj"`. Taban son *yazılan* değil son *geçen* tablodur; yarım kalan bir toplama sonraki toplamanın tabanı olamaz. Teslim bu karşılaştırmayı toplama raporundan değil **tablonun kendisinden** yapar: şüpheli ürünün yeniden toplanması site hatasıyla biterse ürün o raporda hiç yer almaz, ama tablodaki düşük satır sayısı yine görülür (Ali, #154). İki hata birlikte tutulur: yeniden toplama da başarısız olduysa nedeni (ör. 403) düşüş mesajına eklenir ve teslim raporunda `yeniden_toplama.basarisiz` olarak saklanır. Böylece kullanıcı "sayfa yapısı değişti" sanıp kodu düzeltmeye girişmez; sitenin o an engellediğini görüp bekler (Hilal). *(2 Aralık'ta Gratis'in sayfa yapısı değişince kartlar toplama anında fark edilmeden kaybolmuştu.)*

Bir kontrol düşerse dosya gönderilmez; hangi satırın, hangi kontrolden düştüğü rapora yazılır.

Kod olarak (`src/ajan1/teslim.py`): Ajan 1 göndermeden önce kendi dosyasını Ajan 2'nin `src/ajan2_analiz.py` içindeki `alma()` fonksiyonundan doğrudan geçirir; kurallar kopyalanmadığı için iki kapı hiçbir zaman ayrışmaz. Ajan 3'ün Ajan 2'de olmayan kuralı (gerçek veride CSV repo içinde olmalı) ayrıca kontrol edilir.

## 2. Tazelik kapısı
- Her satırın `cekilme_zamani` değerine bakılır.
- **24 saati geçen satır varsa teslim durur** (ilk karar 48 saatti; 28 Kasım'da 24 saate indirildi, bkz. karar kaydı). Yalnızca o ürünler `ajan1-alma` ile yeniden toplanır (`python -m src.ajan1.calistir --urun <ürün>`); tablodaki diğer ürünlerin satırları olduğu gibi kalır. `teslim.py` bunu kendisi yapar ve kontrolleri tekrarlar.
- Yeniden toplama **bir kez** denenir. Yine başarısız olursa dosya gönderilmez ve kullanıcıya bildirilir. Toplanamayan ürünün eski satırları silinmez; sessizce veri kaybolmaz, bayatlığı raporda görünür. Bu kural site bazındadır: ürünün bir sitesi toplanıp diğeri başarısız olursa başarısız sitenin eski satırları kalır *(7 Aralık: IKEA listesi gelmeyince 94 IKEA satırı silinip yerine 94 Bauhaus satırı geçmişti; sayı tuttuğu için düşüş kontrolü görmemişti)*. *(Neden bir kez: site kapalıyken ya da sayfa değişmişken kapı sürekli yeniden toplamayı tetikler; kod sonsuz döngüye girer ve siteye durmadan istek atar.)*
- Ajan 2 ve Ajan 3 de 72 saat kontrolü yapar (Ajan 3 kendi denetim anına göre). Aradaki 48 saat, Ajan 2 ve Ajan 3'ün birlikte kullandığı işleme payıdır.

## 3. Çıktılar
| Dosya | İçerik |
|---|---|
| `data/ajan1-cikti.csv` (öneri: Claude · onay: Hilal) | 19 sütunlu rakip fiyat tablosu |
| `data/ajan1-fiyat-gecmisi.csv` (12 Aralık, Hilal) | Fiyat hafızası: teslimden geçen her tablonun ürün × site özeti (aşağıda §6) |
| `runs/ajan1/<zaman>.json` | Çalışma raporu: açılan sayfalar, okunan ürün sayıları, robots.txt kontrolü, başarısız kategoriler, fiyat değişimi ve kampanya notları, tazelik kapısı sonucu |

Her fiyatın kaynağı `urun_url`, üretim zamanı `cekilme_zamani` alanında taşınır (sözleşme gereği).

**Tablo güvenli yazılır** (`ortak.tablo_yaz`): önce yanındaki `ajan1-cikti.csv.yaziliyor` dosyasına yazılır, yeniden okunup kontrol edilir (başlık 19 sütunlu sözleşme, her satır 19 sütun, satır sayısı yazılanla aynı), sonra tek adımda eskisinin yerine konur. Yazma yarıda kalırsa, kontrol düşerse ya da tablo başka bir programda (ör. Excel) açık olduğu için yerine konamazsa eski tablo olduğu gibi kalır; çalışma raporuna "tablo yazılamadı" ve nedeni yazılır, çıkış kodu 1 olur. Teslim, yeniden toplama 1 koduyla biterse bunu sorun olarak yazar. Çekilme zamanı okunamayan satır kodu çökertmez: teslim "düştü" yazar ve ürünü yeniden toplar. Böylece Ajan 2'ye yarım ya da sütunları kaymış satır gitmez.

**CSV repoya commit edilir ve sonra sessizce değiştirilmez.** Ajan 3, dosyanın repo içindeki yolunu ve ham baytlarının küçük harfli MD5'ini ister; dosyaya dokunulursa MD5 değişir ve denetim reddedilir. Her düzeltme yeni bir commit olur, yeni MD5 hesaplanır ve devir yeniden yapılır.

Çekirdek, komutları ve açılan adresleri (gizli bilgileri maskeleyerek) kendi oturum kaydına yazar (#118). Ajan 1'in çalışma raporu bunu kategori başına okunan ürün sayısı, robots.txt sonucu, başarısız kategoriler, fiyat nedenleri ve tazelik kapısı sonucuyla tamamlar.

## 4. Devir
- Tablo ve çalışma raporu **hem Ajan 2'ye hem Ajan 3'e** gider. Ajan 3, fiyatları sayfadan yeniden doğrularken raporu okuyarak kampanyanın bitmesinden kaynaklanan farkı hata sanmaz.
- #115 ve #116'ya yorum yazılır: dosya yolları, dosyanın MD5'i, commit, çekilme zamanı ve 72 saatlik sürenin ne zaman dolacağı (Ajan 2 ve Ajan 3 için).
- Ajan 2'den **ya da Ajan 3'ten** red zarfı gelirse, zarftaki satır listesine göre yalnızca o ürünler yeniden toplanır (aşağıda §5).

## 5. Red zarfı gelince (#142)
Çekirdek, `hedef_ajan: "ajan1"` red zarfını `runs/<oturum>/tur-<n>-red-<kaynak>-to-ajan1.json` olarak arşivleyip Ajan 1'i çağırır (`docs/cagri-sozlesmesi.md` §3). Ajan 1 şunu çalıştırır:

```
python -m src.ajan1.calistir --red runs/<oturum>/tur-<n>-red-<kaynak>-to-ajan1.json
python -m src.ajan1.teslim
```

1. **Plan:** Zarftaki her `sorunlu_alanlar` öğesi tabloya bağlanır. `satir[N].<alan>` → CSV'nin N. satırındaki ürün (başlık 1. satır) yeniden toplanır. Dosyanın tamamını ilgilendiren alanlar (`girdi`, `ajan1_csv.md5`, `ajan1_csv.yol`) tam toplama ister. Ajan 1 tablosuna ait olmayan alanlar (ör. `urunler[0].kaynaklar`) Ajan 1'in düzeltemeyeceği sorunlardır; onlar için toplama yapılmaz.
   - **Bozuk satır (yalnız `satir[N]`, alan adı yok):** Ajan 2 sütun sayısı tutmayan satırı böyle gönderir. Sütunlar kaymış olabileceği için `bizim_urun` sütununa güvenilmez. Satırın ürünü sırayla şuradan bulunur: (1) satırdaki ürün adresinin numarası (Gratis `-p-10019034`, IKEA `-80499199`) tablonun sağlam satırlarında aranır; (2) adres yalnız tek ürünümüzü taradığımız bir sitedeyse o ürün (IKEA → Masa Lambası); (3) adresteki ürün adı eşleşme tanımlarının dahil/hariç ifadeleriyle karşılaştırılır. Hiçbiri sonuç vermezse ya da satırda adres yoksa her şey yeniden toplanır. Satırdaki fiyatın hangi ürünlerimizin fiyat aralığına düştüğü yalnız ipucu olarak plana yazılır (`fiyat_ipucu`); karar fiyattan verilmez, çünkü aralıklar örtüşür ve bozuk satırda fiyat da kaymış olabilir.
   - Kısmi toplamada bozuk satır tabloda tutulmaz; atılan satır numaraları toplama raporuna `atilan_bozuk_satirlar` olarak yazılır.
2. **Yeniden toplama:** Yalnız plandaki ürünler toplanır; diğer ürünlerin satırları olduğu gibi kalır (`--urun` ile aynı yol). Plan tam toplama isterse `--urun` kısıtı da kalkar, her şey toplanır.
3. **Red yanıt raporu:** `runs/ajan1/<zaman>-red-yanit.json`. Her sorunlu alan için sonuç yazılır:
   - `duzeltildi`: alan yeniden toplamada değişti (ör. yeni çekilme zamanı, sayfanın yeni fiyatı).
   - `degismedi`: yeniden toplanan fiyat tablodakiyle aynı (`239.00`, `239,00 TL` ve `₺239,00` aynı sayı olarak okunur). Sorun Ajan 1 verisinde görünmüyor; karşılaştırılan kayıt (ör. Ajan 3'ün canlı kontrolü) yenilenmeli. Zarfı üreten ajan `iletilmesi_onerilen` listesine yazılır.
   - `satir_cikti`: ürün sayfada artık yok ya da elendi; satır tablodan çıktı.
   - `toplanamadi`: site açılmadı ya da kategori okunamadı; ayrıntı toplama raporunda.
   - `iletilmeli` / `ele_alinamadi`: alan Ajan 1'e ait değil ya da tabloda öyle bir satır yok.
4. **Teslim:** `teslim` en son *toplama* raporuna yazar; `-red-yanit.json` dosyaları atlanır.
5. **Çıkış kodu:** Her alan `duzeltildi` ise `0`; başka bir sonuç varsa `2` (kısmi). Ajan 1 başka ajana doğrudan mesaj göndermez: yanıtı dosyaya yazar, Çekirdek taşır. Böylece sorun Ajan 1'de değilse zincir aynı redle boşuna dönmez.

## 6. Fiyat hafızası (12 Aralık)
Tablo her toplamada yeniden yazıldığı için geçmiş kayboluyordu. Teslimden geçen her tablonun ürün × site özeti `data/ajan1-fiyat-gecmisi.csv`'ye eklenir (`src/ajan1/gecmis.py`; aynı tablo, MD5'i aynıysa ikinci kez eklenmez):

| Alan | Anlamı |
|---|---|
| `tarih` | Tablonun en eski çekilme zamanı |
| `satir` | Özete giren satır: çoklu paket ve stokta olmayan hariç; bant **rakibin normal fiyatına** uygulanır |
| `normal_medyan` | Normal (liste) fiyatların medyanı |
| `kampanyali_satir`, `kampanyali_pay` | Kampanyadaki/indirimdeki satır sayısı ve payı |
| `ort_indirim_orani`, `kampanyali_medyan` | Kampanyalı satırların ortalama indirim oranı ve kampanya fiyatlarının kendi medyanı |
| `okunmayan_kampanya_etiketi` | Aynı tabloyu teslim eden raporda tanınmayan fiyat etiketi sayısı (o anda okunamayan bir kampanya vardı) |
| `tablo_md5`, `kaynak` | Hangi tablodan geldiği: `teslim` ya da `git:<commit>` |

```
python -m src.ajan1.gecmis --git     # git geçmişindeki eski tabloları geriye dönük ekler (gerçek toplamalar)
python -m src.ajan1.gecmis --ozet    # ürün × site geçmişini yazdırır
python -m src.ajan1.gecmis --ozet --reel   # normal medyanları enflasyonla düzeltilmiş de yazdırır
```

**Enflasyon düzeltmesi (`src/enflasyon.py`):** Farklı aylardaki fiyat düzeylerini kıyaslarken eski fiyat, TÜİK TÜFE aylık değişimleriyle (`data/tufe-aylik.csv`, Ocak 2024'ten beri, kaynak sütununda) son açıklanan ayın TL'sine çevrilir: `python -m src.enflasyon 2262.35 2026-03-09`. İndirim oranları kıyaslanırken gerekmez. Yeni ay her ayın 3'ünde açıklanır; dosyaya bir satır eklenir. Henüz Ajan 2'nin analizine bağlı değil (Tuana'ya önerildi).

Geçmişe yazılamazsa teslim düşmez, yalnız uyarı verilir: devir Ajan 2 ve Ajan 3'ün işidir, hafıza ek bilgidir.

## Karar kaydı (28 Kasım 2026)

- **Tazelik kapısı (Hilal):** Bayat veri yalnızca uyarıyla geçiştirilmez. Veriyle hiçbir işlem yapılmadan önce akış durur ve veri güncellenmeden devam edilmez (PR #117 incelemesi).
- **Ajan 3'e ham tablo (Hilal):** Denetçi yalnızca Ajan 2'nin özetine değil, Ajan 1'in ham verisine de bakabilmeli (PR #117 incelemesi).
- **Ajan 2 ve 3'ün kapılarıyla eşleşme (Hilal):** Ajan 2'nin ya da Ajan 3'ün reddedeceği bir sorun Ajan 1'de yakalanmazsa zincir başa döner; bu yüzden teslim kontrolleri, Tuğba'nın ve (isteğim üzerine) Sema'nın skill'leri incelenerek onların alma kontrolleriyle birebir eşlendi. TL dışı satırın bütün dosyayı reddettirmesi, iş büyüdüğünde Ajan 2 ile yeniden konuşulacak.
- **Tazelik eşiği 24 saat (Hilal):** Tuğba ve Sema'ya kalan 24 saatin yeterli olup olmadığını sorguladım ve her ajana ayrı 24 saat (24-24-24) verilmesini önerdim. 48 saatlik eşikte ikisi toplam 24 saati paylaşıyordu. İlk adım olarak kendi eşiğimiz 24 saate indirildi; böylece ikisine toplam 48 saat kalıyor ve başka kimsenin kodu değişmiyor. Tam kademeli düzen (Ajan 2 için 48, Ajan 3 için 72 saat), denemelerde ihtiyaç doğarsa gruba önerilecek.
- **Değişmez veri (Hilal):** Commit edilen gerçek veri sessizce değiştirilmemeli; Ajan 3'ün MD5 kontrolüne katıldım.
- **Eksik ürün (Hilal, #126 incelemesi):** Sema, bir ürün hiç toplanamadığında teslimin yine "geçti" dediğini buldu. Eksik ürünün yalnız uyarı olarak görünmesi yerine teslimin düşmesini seçtim; eksik ürün bir kez yeniden toplanır, yine gelmezse dosya gönderilmez.
- **Skill ile kod uyumu (Hilal, 28 Kasım akşamı):** Skill'de yazan "bir kez yeniden toplama" kodda yoktu. Skill işleyişi tanımladığı için kod skill'e uyduruldu: `teslim.py` bayat ürünleri bir kez yeniden toplar.
- *Claude'un katkısı:* Dur noktasının veri Ajan 1'den çıkmadan önce kurulmasını önerdi. Kapının kilitlenmesini önlemek için yeniden toplamanın bir kez denenmesini ekledi. Kuralların Ajan 2'nin kontrol fonksiyonuyla ortak tutulmasını; Ajan 3'ün de 72 saat kontrolü yaptığı için devirde iki ajanın süresinin yazılmasını; raporun ve dosya MD5'inin Ajan 3'e de iletilmesini önerdi. Kademeli düzenle sadece kendi eşiğimizi düşürmek arasındaki farkı çıkardı. Yeniden toplamanın yalnız bayat ürünlerde yapılmasını ve toplanamayan ürünün eski satırlarının silinmemesini önerdi. Sema'nın 28 Kasım değişikliklerinden CSV'nin repoda bulunması ve MD5 şartını, Ali'nin Çekirdeğinin artık adresleri kaydettiğini fark edip notu güncelledi.

## Karar kaydı (5 Aralık 2026, #142)
- **Red yanıtı (Hilal):** Ajan 1 red zarfına göre yalnız yeniden toplamakla kalmasın, hataları ilgili ajanlara rapor olarak da göndersin. Uygulamada Ajan 1 başka ajana doğrudan yazmaz: çağrı sözleşmesinde mesajları Çekirdek taşıdığı için yanıt `runs/ajan1/<zaman>-red-yanit.json` dosyasına yazılır ve sorun Ajan 1'de görünmüyorsa iletilmesi gereken ajan raporda belirtilir.
- *Claude'un katkısı:* Yeniden toplanan fiyat değişmediğinde sorunun karşılaştırılan kayıtta olduğunu ayırt etmeyi ve yanıtı Çekirdeğin taşıyacağı bir dosya olarak yazmayı önerdi.

## Karar kaydı (6 Aralık 2026, #150 incelemesi)
- **Bozuk satır (Hilal):** Bozuk satırın ürünü bulunamazsa yine de bir yol aranmalı: koca kataloğu yeniden taramak yerine, örneğin aynı fiyattaki ürünlerin kategorileri incelenebilir. Ürün, adresiyle bulunamazsa her şey yeniden toplanır (C seçeneği).
- *Claude'un katkısı:* Fiyat aralıklarının örtüştüğünü (Ruj medyanı 390, Şampuan 269 TL) ve bozuk satırda fiyatın da kaymış olabileceğini gösterdi; kararın önce adresteki ürün numarasından, sonra adresteki ürün adından verilmesini, fiyatın yalnız ipucu olarak yazılmasını önerdi.

## Karar kaydı (6 Aralık 2026, güvenilirlik)
- **Önce güvenilirlik (Hilal):** Sonraki adımlara geçmeden Ajan 1'i daha güvenilir hale getirmek istedim. Önce çıktımızın Ajan 2 ve Ajan 3'ün yeni skill'lerine uygunluğunu kontrol ettirdim (iki ajanın kodu gerçek tablomuzla çalıştırıldı; uyumsuzluk çıkmadı), sonra işleri önceliğe göre sıralattım ve hepsinin aynı gün yapılmasını istedim.
- **Fiyat sıçraması (Hilal):** Ayrı bir fiyat sıçraması uyarısına gerek olup olmadığını sorguladım: kampanya, indirim, zam ve Black Friday gibi bariz fiyat değişikliklerini Ajan 1 zaten `fiyat_turu` etiketiyle belirtiyor.
- *Claude'un katkısı:* Etiketin yakalayamadığı tek durumun yanlış fiyat öğesinin (taksit, birim fiyat) okunması olduğunu gösterdi; bu yüzden ayrı bir iş yerine önceki tabloyla karşılaştırmaya, iki taramada da etiketsiz olan fiyatlar için tek satırlık bir not olarak eklenmesini önerdi. Tablonun geçici dosyaya yazılıp kontrol edildikten sonra yerine konmasını ve karşılaştırma tabanının son geçen teslim olmasını önerdi.
- **İki hatanın birlikte tutulması (Hilal, #154 incelemesinden sonra):** Şüpheli düşüşten sonra yeniden toplama da site hatasıyla biterse yalnız son hataya bakılmamalı; ikisi de bellekte tutulmalı ki yarım okunmuş tablo onaylanmasın.
- *Claude'un katkısı:* Tablonun kendisi sayıldığı için ilk sorunun zaten unutulmadığını, ama ikinci hatanın nedeni yazılmazsa mesajın kullanıcıyı yanlış işe (kodu düzeltmeye) yönlendirdiğini gösterdi; iki nedenin tek mesajda ve teslim raporunda birlikte yazılmasını önerdi.

## Karar kaydı (12 Aralık 2026)

- **Karşılaştırma kuralı (Hilal):** İndirimler ömür boyu değil, kısa süreli ya da belli bir aralıkta yapılıyor. İndirim yapmış bir markayı kendi ana fiyatımızla karşılaştırırsam değişkenler farklı olduğu için doğru yorum elde edemem: elmayla armutu kıyaslayamam, armutla indirimli armutu ayrı ele almalıyım. Aynı ürün indirimli ve indirimsiz olarak iki türlü ele alınmalı; bizim fiyatımızla rakibinki kıyaslanacaksa ikisi de aynı kategoride (ikisi de indirimli ya da ikisi de indirimsiz) olmalı. Rakip uçuk bir indirim yaptıysa hemen indirime koşmamızın önüne geçilmeli.
- **Kampanya geçmişi ve enflasyon (Hilal):** Dün bizim indirimimizin son günüyse ve Gratis bugün indirim yaptıysa, indirimden yeni çıkmış ürünü tekrar indirime sokmak akıllıca değil; kendi politikalarımıza uygun kalmak için tarih bilgisine ihtiyacımız var. Uzun süredir indirim yapmadığımız bir ürünü Gratis'in bugün indirime soktuğu ürünle kıyaslamak için enflasyon bilgisi gerekir. İki yıl önce indirim yaptığımızda Gratis'le aynı oranda mı yapmışız, onu da görmek isterim. "Bu sorunu düşündük ve karşılığında bunu geliştirdik" diyebilmek istiyorum.
- *Claude'un katkısı:* Kuralı sisteme iki hat olarak çevirdi: normal fiyat hattı (bant ve medyan rakibin liste fiyatıyla) ve kampanya hattı (kampanya fiyatları kendi aralarında; bizim tarafta karşılığı sipariş verimizdeki `kampanya` ve `indirim_orani`). Tablo iki fiyatı zaten taşıdığı için Ajan 1'in yapacağının geçmişi biriktirmek olduğunu önerdi; geçmişi git'teki gerçek tablolardan geriye dönük doldurmayı ve aynı tabloyu teslim eden rapordaki okunmayan etiket sayısını eklemeyi önerdi. İndirim oranlarını kıyaslarken enflasyon gerekmediğini, fiyat düzeyini kıyaslarken gerektiğini belirtti.
- **Sonuç:** Fiyat hafızası Ajan 1'e eklendi (§6). İlk geriye dönük doldurmada Gratis'in "Kampanya Fiyatı" kutusunun 7 Aralık 20:41 ile 12 Aralık 18:57 arasında çıktığı görüldü (önceki raporlarda tanınmayan etiket yok). Aynı adresli Gratis ürünlerinin normal fiyatı 7 ve 12 Aralık arasında değişmedi; Şampuan medyanındaki artış ürün karışımının değişmesinden. Enflasyon düzeltmesi `src/enflasyon.py` olarak eklendi; zincirlenen aylık değişimler TÜİK'in açıkladığı birikimli oranları 0,1 puan içinde veriyor (testte). Ajan 2 ve Ajan 3'te karşılaştırmanın normal fiyata geçmesi ve enflasyon düzeltmesinin Ajan 2'ye bağlanması Tuana ve Sema'ya önerildi.
