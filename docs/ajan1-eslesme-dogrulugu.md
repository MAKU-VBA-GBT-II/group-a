# Ajan 1 eşleştirme doğruluğu: 29 Kasım geliştirme seti ve 2 Aralık test seti

Ajan 1'in rakip ürünü bizim ürünümüzle doğru eşleştirip eşleştirmediğini ölçtüm. Fiyat karşılaştırması ancak eşleşme doğruysa anlamlıdır; Ajan 2'nin fiyat yorumu bu doğruluğa göre tartılacak (2. hafta).

Etiketler: `data/ajan1-eslesme-etiket-29kasim.csv`. Kaynak veri: `data/ajan1-cikti.csv` (29 Kasım, MD5 728c538d…).

## Yöntem

- **Kapsam:** 29 Kasım verisinin elenmemiş 364 satırının tamamı (tam sayım; örneklem hatası yok). Ruj 91, Güneş Kremi 84, Şampuan 76, Parfüm 62, Nemlendirici 31, Masa Lambası 20.
- **Etiketleyen:** Tuana (Ajan 2). Kendi verimi doğrulamamak için etiketlemeyi ben yapmadım. Etiketleme tablosunda ajanın güven derecesi gizliydi, satır sırası sabit bir tohumla (20261129) karıştırıldı.
- **Ön doldurma:** Etiketleri Claude, ürün adlarına göre ön doldurdu. Tuana ön etiketlerin **hiçbirini değiştirmedi**, 41 satırı ürün sayfasından doğruladı; kalan 323 satır (`dogrulama = ad`) Claude'un ad taramasına dayanıyor. Claude'un "Emin değilim" bıraktığı 3 ton eşitleyici kremi (`no` 158, 189, 358; CSV satırı 270, 235, 245) Tuana ürün sayfalarına bakarak "Yanlış" olarak belirledi.
- **Sayfadan doğrulanan satırlar (41):**
  - Ürün başına rastgele seçilen 30 satır (notsuz 317 satır arasından; Şampuan 6, Güneş Kremi 6, Ruj 6, Parfüm 5, Nemlendirici 4, Masa Lambası 3),
  - IKEA'daki 8 "abajur" satırı,
  - 3 ton eşitleyici krem.

  `dogrulama` sütunu her satırın nasıl doğrulandığını gösterir: `sayfa_rastgele`, `sayfa_ikea`, `sayfa_sinirda` ya da `ad`.
- **Ölçüt (sınırda kalan kremler için):** Ürün kendini güneş koruyucu olarak tanıtıyorsa Doğru, renkli/CC/ton eşitleyici krem olarak tanıtıyorsa Yanlış. `no` 158 (CSV satırı 270) sınırdadır.

## Sonuç

Doğruluk = Doğru / (Doğru + Yanlış). Köşeli parantez: %95 Wilson güven aralığı. Raporda `no`, etiket dosyasındaki sıra numarasıdır; tablolardaki satır numaraları `data/ajan1-cikti.csv` satırıdır.

| Ürün | Doğru / satır | Doğruluk |
|---|---|---|
| Ruj | 85 / 91 | %93,4 [86,4–96,9] |
| Güneş Kremi | 81 / 84 | %96,4 [90,0–98,8] |
| Şampuan | 76 / 76 | %100 [95,2–100] |
| Parfüm | 61 / 62 | %98,4 [91,4–99,7] |
| Nemlendirici | 29 / 31 | %93,5 [79,3–98,2] |
| Masa Lambası | 20 / 20 | %100 [83,9–100] |
| **Toplam** | **352 / 364** | **%96,7 [94,3–98,1]** |

**Bağımsız doğrulama:** Sayfadan kontrol edilen rastgele 30 satırın 30'unda da etiket doğru çıktı: %100 [88,6–100]. Bu, ön doldurmadan bağımsız tek ölçümdür; küçük olduğu için aralığı geniştir.

## Bu sonuç neden iyimser

1. Eşleştirme kuralları bu veriyle geliştirildi (overfitting).
2. Ön etiketler Claude tarafından, büyük olasılıkla bizim kurallarımıza yakın bir mantıkla dolduruldu ve hiçbiri değişmedi. Bu yüzden 364 satırın sonucu kısmen "kurala uyuyor mu" sorusunu ölçer. Sayfadan doğrulanan 41 satırın 30'u rastgele, 11'i seçilmiş (IKEA 8, sınırdaki 3 krem); rastgele ölçüm yalnız o 30 satırdır.

Asıl doğruluk 2 Aralık test setiyle ölçüldü (aşağıda).

## Yanlışlar (12)

| Neden | Satır (CSV) | Durum |
|---|---|---|
| Set / kit | 173 (Aryene parfüm + losyon), 291 (Beaulis mini ruj kiti) | #129 eliyor |
| Sıfatları bağlayan "ve" | 479 (She Vec), 483 (The Ceel), Nemlendirici'de | #129 düzeltiyor |
| Renkli dudak balmı | 308, 327, 332, 348, 351 (Golden Rose "Tinted Lip Balm Ruj") | #129: "lip balm" Ruj'un hariç listesine eklendi |
| Ton eşitleyici krem | 235, 245, 270, Güneş Kremi'nde | 7 Aralık: adında güneş ifadesi yoksa hariç (`ton eşitleyici krem`); 3'ü de elenir, bu setteki 18 Doğru ton eşitleyici kalır |

Bu 12 hatanın 9'unu #129 düzeltiyor, kalan 3'ünü 7 Aralık'taki ton eşitleyici kuralı. Kurallar bu sete bakılarak düzeltildiği için düzeltme sonrası oran (352/355) bir ölçüm sayılmaz; raporlanacak sayı yukarıdaki 352/364'tür.

Notlar: Golden Rose satırlarındaki ön doldurma notu, "lip balm"ın o tarihte hariç listesinde olduğunu yanlış belirtiyordu; not düzeltildi, etiket aynı. STORSEGEL (`no` 182, CSV satırı 423) satırındaki "bir kez bakılmalı" notu kapatıldı (Tuana, 30 Kasım: kesin, tam lamba).

## 2 Aralık test seti: asıl sonuç

Etiketler: `data/ajan1-eslesme-etiket-2aralik-test.csv`. Kaynak veri: `data/ajan1-cikti.csv` (2 Aralık, MD5 396697c0…, #136).

- **Seçim:** 2 Aralık verisinin elenmemiş 344 satırından, 29 Kasım geliştirme setinde hiç görülmemiş ürün aileleri: Gratis ürün numarası da, renk kodu ve ml'si atılmış adı da 29 Kasım'da yok. Bu tanıma uyan 43 satırın tamamı alındı (Şampuan 24, Parfüm 10, Ruj 4, Güneş Kremi 3, Nemlendirici 2). Sıra sabit tohumla (20261202) karıştırıldı.
- **Etiketleme:** Tuana **ön doldurma olmadan**, ajanın güven derecesini görmeden etiketledi.
- **Kural sürümü:** #129'daki eşleştirme kuralları. Test sonucuna bakılarak kural değiştirilmedi. 2 Aralık toplamasından önce yalnız Gratis'in ad okuması düzeltildi (#136: site adı `<h5>`'ten `<h3>`'e taşımıştı); bu bir eşleştirme kuralı değil, sayfa okuma düzeltmesidir.

| Ürün | Doğru / satır |
|---|---|
| Şampuan | 24 / 24 |
| Parfüm | 10 / 10 |
| Ruj | 4 / 4 |
| Güneş Kremi | 3 / 3 |
| Nemlendirici | 2 / 2 |
| **Toplam** | **43 / 43: %100 [%95 aralık 91,8–100]** |

**Sınırlar**
1. Set küçük: 43 satırda hata çıkmaması, gerçek doğruluğun %95 güvenle en az %91,8 olduğunu söyler; daha fazlasını değil. Ürün başına satır sayısı (Nemlendirici 2, Güneş Kremi 3) ürün bazında yorum için yetersiz.
2. Masa Lambası sette yok: IKEA'da 29 Kasım'dan beri yeni ürün yok.
3. Sette geliştirme setindeki zor örnekler (set/kit, dudak balmı, ton eşitleyici krem) yer almadı; bu yüzden geliştirme setinden yüksek çıkması beklenen bir durumdur.
4. Sınırda kalan ürünler Tuana'nın ölçütüyle Doğru sayıldı: "2'si 1 arada" şampuanlar (Clear Men 3in1 Şampuan & Duş Jeli, Elidor Şampuan ve Saç Bakım Kremi) Gratis'in şampuan kategorisinde satıldığı için şampuandır.

## Karar süreci

- Hilal: Fiyatlar karşılaştırılmadan önce eşleştirme doğruluğunun ölçülmesini istedim. Kendi verimi doğrulamamak için ("terzi kendi söküğünü dikemez") etiketlemeyi Tuana'ya bıraktım. Rastgele küçük bir örneklemin şans eseri lehimize çıkabileceğini belirttim. Overfitting riskini sordum, geliştirme setindekilerin test setinde kullanılmamasını istedim. Geliştirme setinde bulunan hatanın kurallar donmadan düzeltilmesine, ön doldurmanın raporda açıkça yazılmasına ve test setinin ön doldurma olmadan etiketlenmesine karar verdim.
- Tuana: Ön etiketlerin hiçbirini değiştirmedi, 41 satırı sayfadan doğruladı ve sınırdaki kremler için ölçütü belirledi: ürün kendini güneş koruyucu olarak tanıtıyorsa Doğru, renkli/CC/ton eşitleyici krem olarak tanıtıyorsa Yanlış.
- Claude: Tam sayımı, geliştirme/test ayrımını ve kuralların dondurulmasını önerdi. Ön doldurmanın etiketleri kurallarımıza yaklaştırmış olabileceğini fark etti; sayfadan doğrulanan rastgele 30 satırın ayrı raporlanmasını önerdi.
- Hilal (2 Aralık): Teslim kontrolü düşen ilk toplamayı göndermemeye, nedeni bulunup düzeltilene kadar beklemeye karar verdim.
- Tuana (2 Aralık): Test setini ön doldurma olmadan etiketledi; "2'si 1 arada" şampuanları Gratis'in şampuan kategorisinde satıldığı için Doğru saydı.
- Claude (2 Aralık): Test setini "görülmemiş ürün ailesi" tanımıyla seçti; Gratis ad okuma hatasını teşhis etti.

## Regresyon testi (26 Aralık)

Ölçümden sonra eşleştirme kuralları değişmeye devam etti (ör. normal fiyat kuralı, 12 Aralık). Yeni etiketleme yapmadan bu değişikliklerin eski doğru eşleşmeleri bozmadığını göstermek için iki setin 407 satırı `data/ajan1-eslesme-regresyon.csv` dosyasında toplandı. `tests/test_ajan1_eslesme_regresyon.py` bu satırları her test koşusunda bugünkü kurallardan geçirir ve her satırda kural kararının etiketle aynı olmasını ister.

- **26 Aralık sonucu:** geliştirme setinde 352 Doğru satırın hepsi kabul, 12 Yanlış satırın hepsi dışarıda; test setinde 43/43 kabul. Kural kararı 407 satırın hepsinde etiketle aynı.
- **Veri:** etiketler iki etiket dosyasından; ad, normal fiyat ve stok etiketlenen anki `data/ajan1-cikti.csv`'den (29 Kasım MD5 `728c538d`, commit `6a60e15`; 2 Aralık MD5 `396697c0`, commit `f964f7b`). Test ayrıca regresyon dosyasının etiket dosyalarıyla aynı kaldığını kontrol eder.
- **Ne ölçmez:** yeni veride doğruluğu ölçmez; o gün elenmiş satırlar sette olmadığı için yeni bir kuralın eskiden elenen ürünleri yanlışlıkla kabul etmesini de yakalamaz. Sunumda "kurallar değişti, eski doğru kararlar korunuyor" diye söylenir; "bugünkü doğruluk %100" diye söylenmez.
- **Kırmızıya dönerse:** test uyuşmayan satırları listeler. Değişiklik bilerek yapıldıysa karar ekiple verilir ve buraya yazılır; etiket dosyaları değiştirilmez. Deneme: Ruj'un hariç listesinden "lip balm" çıkarılınca test 5 Golden Rose satırını gösterip düştü.

Karar süreci (26 Aralık):
- Hilal: Kurallar değiştiği için doğruluğun yeniden ölçülmesi önerildiğinde, her değişiklikte arkadaşlarıma yeniden etiketleme yaptırmanın zaman açısından mümkün olmadığını söyledim; mevcut etiketlerle her koşuda çalışan ucuz yolu seçtim.
- Claude: Yeni etiketleme yerine mevcut 407 etiketin regresyon testine çevrilmesini önerdi; testin yeni veride doğruluk ölçmediğini ve sunumda buna göre konuşulması gerektiğini belirtti.

(Claude yardımıyla hazırlandı.)
