# Ajan 2: 25 ürünün "benzer" eşleşme tanımları

Durum: Tuğba Tuana Kaygısız (Ajan 2) onayladı, 24 Kasım 2026. Hilal Elçin Şahin (Ajan 1) kontrol edecek. İlgili Issue: #96 (Ajan 1 çıktı şeması).

Kaynak: `src/simulasyon.py` içindeki `KATEGORI_URUN` (25 ürün, liste fiyatları TL).

## Ortak kurallar

1. **Eşleşme türü:** Sadece "benzer". Rakip ürün adında en az bir "dahil" ifadesi geçmeli, hiçbir "hariç" ifadesi geçmemeli (büyük/küçük harf ve Türkçe karakter duyarsız).
2. **Otomatik eleme (anlaşma):** Fiyat < 0,3x veya > 3x liste fiyatı → `elendi`, gerekçe "fiyat bandı dışı". Satır silinmez.
3. **Makul aralık:** Varsayılan 0,4x–2,5x liste fiyatı; Kitap kategorisinde 0,5x–2x (kitap fiyatları daha dar dağılıyor). Otomatik bandın içinde kalıp makul aralığın dışına düşen satırlar elenmez, `eslesme_guveni = dusuk` işaretlenir.
4. **Güven (`eslesme_guveni`):** Yalnızca üç değer alır: `yuksek` / `orta` / `dusuk`. Dahil ifadesi + birim/miktar uyumlu + makul aralıkta → `yuksek`; biri eksik → `orta`; makul aralık dışı → `dusuk`.
5. **Çoklu paket (2'li, 3'lü, set):** Şimdilik elenir, gerekçe "çoklu paket". (Saklama Kabı Seti hariç; o zaten set.)
6. **İkinci el / yenilenmiş / teşhir:** Hep elenir, gerekçe "ikinci el".
7. **Fiyat:** Karşılaştırmada (bant, medyan, fark) rakibin liste (normal) fiyatı kullanılır; geçici indirim karşılaştırmaya girmez, Ajan 2 çıktısında `kampanya_notu` olarak ayrıca raporlanır (12 Aralık kararı, #169). TL dışı para birimi elenir.

## Tablo

TL sütunları web fiyat taramasına göre güncellenen liste fiyatlarından (`data/urun-listesi-web.csv`) hesaplandı; kaynak Hilal'in taraması (`data/web-fiyat-taramasi.csv`, 24.11.2026, PR #103). 22 üründe taramadaki `onerilen_liste_tl` kullanıldı. Üç üründe eski liste fiyatı korundu:

- **Spor Ayakkabı (1899):** Web karşılığı zayıf (ilk sayfada spor ayakkabı yok).
- **Masa Lambası (399):** 24 Kasım taramasında yalnızca Koçtaş "Çocuk Masa Lambası" bulunmuştu (n 37, medyan 936 TL). 25 Kasım'da IKEA "Masa Lambaları" kategorisinden yeniden tarandı: **52 ürün, medyan 1.699 TL** (p25 1.199, p75 2.461; liste fiyatının 4,3 katı; PR #107, `docs/fiyat-taramasi.md`). Liste fiyatı bu teslimde bilerek 399 TL'de bırakıldı; böylece `data/urun-listesi-web.csv`, TL bantları, `data/siparisler-web.csv` ve MD5 değişmedi (karar 5).
- **Kahve Makinesi (2999):** Tarama espresso ağırlıklı (medyan 14.999). Bu fiyat liste olsaydı otomatik bant 4.500 TL altını eleyecek, "dahil" listesindeki filtre kahve makinelerinin hepsi (taramada okunan tek örnek 1.299 TL) elenecekti.

Uyarı ile kullanılanlar:

- **Bluetooth Hoparlör (7499):** Medyanı parti hoparlörleri yükseltiyor (p25 2.799). Küçük taşınabilir hoparlörler makul aralığın altında kalıp `dusuk` güven alabilir.
- **Saklama Kabı Seti (639):** Taramada tekli kaplar da var; bizim kuralımızda tekli kap elenir. Medyan setlerin gerçek fiyatından düşük olabilir.

Varsayılan simülasyon (`data/siparisler-g2.csv`, betikteki 25 ürün) değişmedi; web fiyatlı veri `--urun_listesi data/urun-listesi-web.csv` ile üretilir.

| # | Kategori | Ürün | Liste (TL) | Dahil anahtar kelimeler | Hariç anahtar kelimeler | Beklenen birim/miktar | Makul aralık (TL) | Oto. eleme sınırı (TL) |
|---|---|---|---|---|---|---|---|---|
| 1 | Elektronik | Kablosuz Kulaklık | 2999 | kablosuz kulaklık, bluetooth kulaklık, tws kulaklık | kablolu, kılıf, kulaklık ucu, şarj kutusu, stand, adaptör | 1 adet (çift) | 1200–7500 | <899,70 / >8997 |
| 2 | Elektronik | Bluetooth Hoparlör | 7499 | bluetooth hoparlör, taşınabilir hoparlör, kablosuz hoparlör | soundbar, ev sinema, kablolu, kılıf, askı | 1 adet | 3000–18750 | <2249,70 / >22497 |
| 3 | Elektronik | Powerbank | 2999 | powerbank, taşınabilir şarj cihazı | güç istasyonu, kablo, adaptör, kılıf | 1 adet; 10.000–20.000 mAh | 1200–7500 | <899,70 / >8997 |
| 4 | Elektronik | Akıllı Saat | 14999 | akıllı saat, smartwatch | akıllı bileklik, kordon, kayış, ekran koruyucu, şarj kablosu, çocuk | 1 adet | 6000–37500 | <4499,70 / >44997 |
| 5 | Elektronik | Klavye | 1169 | klavye, mekanik klavye, oyuncu klavyesi, kablosuz klavye | elektronik klavye (müzik aleti), piyano, keycap, tuş seti, kılıf, bilek desteği, klavye mouse seti | 1 adet | 470–2920 | <350,70 / >3507 |
| 6 | Giyim | Tişört | 1099 | tişört, t-shirt, tshirt | uzun kollu, polo, çocuk, bebek, 2'li, 3'lü | 1 adet | 440–2750 | <329,70 / >3297 |
| 7 | Giyim | Kot Pantolon | 1599 | kot pantolon, jean, denim pantolon | kot ceket, kot şort, etek, çocuk | 1 adet | 640–4000 | <479,70 / >4797 |
| 8 | Giyim | Sweatshirt | 1199 | sweatshirt, kapüşonlu sweatshirt, hoodie | eşofman takımı, eşofman altı, çocuk | 1 adet | 480–3000 | <359,70 / >3597 |
| 9 | Giyim | Spor Ayakkabı | 1899 | spor ayakkabı, sneaker, koşu ayakkabısı | terlik, krampon, bağcık, ayakkabı boyası, temizleyici, çocuk | 1 çift | 760–4750 | <569,70 / >5697 |
| 10 | Giyim | Mont | 3499 | mont, şişme mont, parka | yelek, yağmurluk, çocuk | 1 adet | 1400–8750 | <1049,70 / >10497 |
| 11 | Ev & Yaşam | Kahve Makinesi | 2999 | kahve makinesi, filtre kahve makinesi, türk kahvesi makinesi, espresso makinesi | kahve çekirdeği, kapsül, filtre kağıdı, kireç çözücü, kahve değirmeni, yedek parça | 1 adet | 1200–7500 | <899,70 / >8997 |
| 12 | Ev & Yaşam | Battaniye | 999 | battaniye, polar battaniye, welsoft battaniye | elektrikli battaniye, bebek, kılıf | 1 adet; tek veya çift kişilik | 400–2500 | <299,70 / >2997 |
| 13 | Ev & Yaşam | Masa Lambası | 399 | masa lambası, çalışma lambası, led masa lambası, abajur | ampul, lambader, avize, abajur başlığı, abajur iskeleti, abajur şapkası | 1 adet | 160–1000 | <119,70 / >1197 |
| 14 | Ev & Yaşam | Saklama Kabı Seti | 639 | saklama kabı seti, erzak saklama seti, vakumlu saklama kabı seti | tekli, beslenme çantası, yedek kapak | 1 set; 3–12 parça (parça sayısı kaydedilir) | 260–1600 | <191,70 / >1917 |
| 15 | Ev & Yaşam | Halı | 2239 | halı, salon halısı | paspas, kapı önü, banyo, yolluk, halı yıkama | 1 adet; yaklaşık 160x230 cm (120x180 – 200x290 kabul) | 900–5600 | <671,70 / >6717 |
| 16 | Kozmetik | Nemlendirici | 559 | Gratis kategori: Yüz Nemlendirici Gece Kremleri; nemlendirici, moisturizer, moisturiser, moisturizing cream, night cream | hava nemlendirici, ortam nemlendirici, saç, dudak, göz kremi, göz çevresi, serum, maske, el kremi, el ve vücut, vücut, humidifier, hair, lip balm, eye cream, eye contour, mask, hand cream, hand moisturizing, body lotion, body cream, body moisturizing | 1 adet; 30–100 ml | 220–1400 | <167,70 / >1677 |
| 17 | Kozmetik | Şampuan | 269 | şampuan, shampoo | kuru şampuan, köpek, kedi, evcil, halı, oto, saç kremi, dry shampoo, dog shampoo, cat shampoo, pet shampoo, carpet, car shampoo, conditioner, profesyonel, professionals, professionnel | 1 adet; 300–600 ml | 110–670 | <80,70 / >807 |
| 18 | Kozmetik | Parfüm | 1199 | parfüm, edp, edt, eau de parfum, eau de toilette, perfume, parfum | deodorant, vücut spreyi, body mist, oda parfümü, araç kokusu, tester, body spray, room spray, car perfume | 1 adet; 50–100 ml | 480–3000 | <359,70 / >3597 |
| 19 | Kozmetik | Güneş Kremi | 619 | güneş, uv koruma, sunscreen, sunblock, sun cream, sun stick, sun spray, sun lotion, sun protection | bronzlaştırıcı, güneş sonrası, after sun, güneş gözlüğü, self tan, tanning, bronzer, sunglasses, ruj, lipstick, dudak, lip balm, fondöten, foundation, bb krem, cc krem | 1 adet; 40–100 ml | 250–1550 | <185,70 / >1857 |
| 20 | Kozmetik | Ruj | 379 | ruj, mat ruj, likit ruj, lipstick, liquid lipstick, matte lipstick | dudak kalemi, dudak balmı, lip balm, dudak parlatıcısı, ruj seti, lip liner, lip gloss, lipstick set | 1 adet | 150–950 | <113,70 / >1137 |
| 21 | Kitap | Roman | 299 | D&R kategori: Roman | e-kitap, sesli kitap, set, kutulu, ikinci el | 1 kitap | 150–600 | <89,70 / >897 |
| 22 | Kitap | Deneme | 249 | D&R kategori: Deneme Yazın | deneme sınavı, soru bankası, tyt, ayt, lgs, kpss, set | 1 kitap | 120–500 | <74,70 / >747 |
| 23 | Kitap | Ders Kitabı | 449 | D&R kategori: Ders ve Sınav Kitapları; konu anlatımlı, ders kitabı, yardımcı ders kitabı | deneme sınavı, soru bankası, e-kitap, set | 1 kitap | 220–900 | <134,70 / >1347 |
| 24 | Kitap | Çocuk Kitabı | 179 | D&R kategori: Çocuk ve Gençlik; masal, hikaye kitabı | boyama, çıkartma, set, kutulu, oyuncak | 1 kitap | 90–360 | <53,70 / >537 |
| 25 | Kitap | Şiir Kitabı | 189 | D&R kategori: Şiir | set, kutulu, ikinci el | 1 kitap | 90–380 | <56,70 / >567 |

## Dikkat edilecek tuzaklar

- **Klavye:** "klavye" müzik aletini (elektronik klavye/org) de yakalar; hariç listesinde.
- **Nemlendirici:** "hava/ortam nemlendirici" cihazları 559 TL'lik yüz kremiyle karışır; hariç listesinde.
- **Nemlendirici (28 Kasım, Hilal önerisi #115):** Gratis'in "Yüz Nemlendirici Gece Kremleri" kategorisindeki gece kremlerinin çoğunun adında "nemlendirici" geçmez; ad kuralıyla eşleşmeden düşmesinler diye Kitap'taki "D&R kategori" kuralı gibi kategori kuralı eklendi. Eşleşme işleve göre yapılır: gece kremi de bir yüz nemlendiricisidir. Göz kremi, göz çevresi ürünleri, serum ve maske hariç.
- **Deneme:** "deneme" kelimesi sınav deneme kitaplarını yakalar; bu yüzden Kitap kategorisi + sınav kelimeleri hariç.
- **Ders Kitabı:** MEB ders kitapları satışta değil; piyasada karşılığı "konu anlatımlı / yardımcı ders kitabı". Eşleşme zayıf kalabilir, güven en fazla `orta` önerilir.
- **Kahve Makinesi, Parfüm, Akıllı Saat:** Fiyat yelpazesi çok geniş (markaya göre); üst segment ürünler otomatik bantta bile elenebilir, bu beklenen bir durum.
- **Kaynaklar:** Elektronik MediaMarkt, Giyim Koton, Kozmetik Gratis, Ev & Yaşam Koçtaş, IKEA (yalnız Masa Lambası; tarayıcı gerektiren kaynak) ve Bauhaus (yalnız Masa Lambası, ikinci kaynak; 7 Aralık, #142), Kitap D&R (Kitapyurdu robots.txt erişimi reddettiği için elendi). Tanımlar ürün adına dayanır, kaynaktan bağımsız uygulanır.

## Kararlar (24 Kasım 2026)

1. Makul aralık varsayılanı 0,4x–2,5x (Kitap: 0,5x–2x). Otomatik bant 0,3x–3x aynen kalır.
2. Çoklu paketler (2'li, 3'lü, set) şimdilik elenir; adet başı fiyata bölme yapılmaz.
3. Liste fiyatları web medyanlarına göre güncellendi (`data/urun-listesi-web.csv`); TL bantları bu fiyatlardan yeniden hesaplandı (Hilal'in #100 incelemesi, 1. madde; PR #102).
4. Kozmetikte ml başı fiyat karşılaştırması sonraki haftaya bırakıldı.

## Kararlar (25 Kasım 2026)

5. **Masa Lambası liste fiyatı 399 TL'de kalır (bilinen sınırlama).** IKEA taramasında medyan 1.699 TL olsa da liste fiyatı bu teslimde güncellenmedi. Sonuç: otomatik bant (kural 2) 1.197 TL'nin üstünü eler; IKEA'da p25 bile 1.199 TL olduğu için IKEA satırlarının **yaklaşık dörtte üçü** "fiyat bandı dışı" gerekçesiyle `elendi` olur. Satırlar silinmez, yalnız işaretlenir. Masa Lambası'nın rakip karşılaştırması bu yüzden az sayıda ucuz ürüne dayanır; analizde bu ürünün sonucu ihtiyatla yorumlanır. Liste fiyatını güncelleme kararı sonraki teslime bırakıldı.

## Kararlar (28 Kasım 2026, toplu karar: Hilal önerisi #115, Tuğba'nın #123 incelemesiyle)

Ajan 1'in Gratis'teki ilk gerçek çalışmasında (428 ürün, 330 satır) çıkan kararsız ürünlerden yola çıkıldı. Kurallar ürün ürün değil toplu olarak güncellendi.

6. **Türkçe ve İngilizce adlar.** Rakip siteler ürünleri sık sık İngilizce adla satıyor (Gratis'te 21 ruj "Lipstick" adıyla kararsız kaldı). Kozmetik ürünlerinin dahil listelerine İngilizce karşılıklar eklendi. İngiliz yazımı da eklendi (moisturizer / moisturiser). Aynı karşılıklar **hariç** listelerine de eklendi (ör. kuru şampuan → dry shampoo); yoksa İngilizce adlı hariç ürünler kapıdan geri girer. Bir istisna: Ruj'un hariç listesine "lip balm" eklenmedi. "Tinted Lip Balm Ruj" ve "Lipstick Balm" gibi ürünler hem renk veren hem nemlendiren çok işlevli ürünlerdir ve adlarında kendilerine açıkça ruj diyorlar; müşteri onları ruj yerine alabildiği için Ruj'da kalırlar (karar 8). Türkçe adla satılan saf balmları "dudak balmı" ifadesi yakalamaya devam eder. Diğer kategorilere, kaynakları eklenirken aynı şekilde İngilizce karşılık eklenir.
7. **Ekli hâller ve sayıyla yazılan nitelikler.** İfadeler kelime başından aranır. Türkçe ifadelerin ek almış hâlleri de sayılır ("şampuanı"; çok kelimeli Türkçe ifadelerde her kelime için: "güneşten koruyucu" → "güneş koruyucu"). İngilizce ifadeler yazıldığı gibi aranır, kelimelerine ek kabul edilmez; yoksa "car shampoo" ifadesi "car" + "e" ile "Care Shampoo"yu da yakalar (Sema'nın #123 incelemesi). Büyük-küçük harf farkı hem Türkçe hem İngilizce kurala göre yok sayılır: "LIPSTICK" gibi büyük harfli İngilizce adlar da eşleşir. Önünde harf olan eşleşme sayılmaz ("Pahalı" içindeki "halı"); önünde rakam olan sayılır ("50SPF" içindeki "spf"), çünkü satın almada belirleyici nitelikler ürün adına sayı + birim olarak yazılır. Yanında birim olmayan sayı (renk kodu "536" gibi) nitelik sayılmaz.
8. **Çok işlevli ürünler iki kategoride.** Birden fazla işlevi olan bir ürün tek kategoriye zorlanmaz; zorlanırsa bir özelliği yok sayılmış olur. Ürün asıl işlevinin kategorisinde kural 4'e göre, ikinci kategoride `eslesme_guveni = orta` ile yer alır. Ör. "Nemlendirici Gündüz Kremi 30SPF" asıl olarak bir nemlendiricidir; SPF ona güneşten koruma işlevi kazandırır, bu yüzden Güneş Kremi'nde de `orta` güvenle yer alır (karar 10). Ajan 1 bu ürünleri çalışma raporunda "çok işlevli" diye ayrıca listeler.
9. **Çift sayımın önlenmesi.** Çok işlevli ürün iki satırda olsa da iki kez sayılmaz. Yeni sütun eklenmez; `urun_url` ürünün kimliğidir ve kural CSV'nin kendisinden kontrol edilir:
   - Aynı `urun_url` **farklı** `bizim_urun` değerleriyle geçebilir (çok işlevli ürün).
   - Aynı `urun_url` **aynı** `bizim_urun` ile birden fazla satırda geçerse hatadır.
   - **Ajan 1:** Teslimde satır sayısı ile tekil ürün sayısını ayrı ayrı verir ve yukarıdaki kuralı teslimden önce kontrol eder (`src/ajan1/teslim.py`). Çok işlevli ürünlerin listesi insanlar için çalışma raporunda da yer alır.
   - **Ajan 2:** Kategori içi hesaplarda ürün zaten bir kez sayılır. Kategoriler arası bir hesap (site geneli sayı, ortalama) eklenirse `urun_url` tekil alınır.
   - **Ajan 3:** Aynı kuralı CSV'den kontrol eder; Ajan 1'in raporunu okuması gerekmez.
   - Ajan 1 çalışma raporunun yolu ve MD5'inin sözleşmeye (`docs/mesaj-bicimi.md`) eklenip Ajan 3'ün koduna da açılması 2. haftaya bırakıldı.
10. **Ana ürün ve destekleyici nitelik.** Ajan her ürün için hangi kelimenin ürünün kendisini (ana ürün), hangisinin ürünün bir niteliğini anlattığını bilmelidir. Dahil listeleri yalnızca ana ürün adlarını içerir. Nitelik tek başına ürünü belirlemez:
   - **Güneş Kremi'nde SPF:** Adında güneş kremi olduğu yazan üründe SPF bu tanımı doğrular. Adında güneş kremi geçmeyen bir **cilt bakım** ürünü (nemlendirici, gündüz kremi, losyon) SPF içeriyorsa güneşten koruma işlevi kazanmış çok işlevli üründür; Güneş Kremi'nde `orta` güvenle yer alır (karar 8). SPF'li **makyaj ve dudak** ürünleri (ruj, fondöten, BB/CC krem) güneş kremi yerine alınmadığı için Güneş Kremi'nin hariç listesindedir.
   - Güneş Kremi'nin ana ürün adı "güneş" kelimesinin kendisidir; ürünün biçimi (krem, süt, sprey, losyon, jel, stik, serum) ana kelimeye eklenen bir nitelik olduğu için tek tek sayılmaz. Gerçek veride biçimleri tek tek yazınca "Güneş Sütü", "Güneş Jeli" ve "Güneş Stiği" kaçıyordu. Güneş sonrası ürünler ve güneş gözlüğü hariç listesindedir. İngilizcede "sun" tek başına yazılmaz ("Sunsilk" gibi marka adlarını yakalar); "sun cream", "sun stick" gibi biçimleriyle yazılır.
   - "UV koruma" güneşten koruma demek olduğu için ana ürün adları arasındadır.
   - Nemlendirici'nin ana ürün adı da "nemlendirici" kelimesinin kendisidir; "krem", "gündüz kremi", "yüz kremi" biçim niteliğidir. Önceki "nemlendirici krem" ifadesi "Nemlendirici Gündüz Kremi" gibi adları kaçırıyordu (Sema'nın #123 incelemesi). El ve vücut kremleri yüz nemlendiricisinin yerine alınmadığı için hariç listesindedir; marka adlarını yakalamamak için "el" ve "body" tek başına değil, "el kremi", "body lotion" gibi yazılır.
   - Ana ürün adı, ürünün bütün söylenişlerini kapsar: Türkçe ve İngilizce adlarını (ruj / lipstick, karar 6) ve eş anlamlı ya da yöresel kullanımlarını (masa lambası / abajur; bango / mutfak tezgâhı gibi). Müşteri ürünü sitenin kullandığı adla aramayabilir; ajan ürünü hangi adla satılırsa satılsın tanımalıdır. Bu yüzden eş anlamlılar dahil listesine yazılır; sitenin kategori kuralı (Gratis'in gece kremleri gibi) yalnızca ürün adının gerçekten yetmediği yerde kullanılır, çünkü kategori her sitede farklıdır. "Abajur" lamba şapkası anlamına da geldiği için lambanın parçaları ("abajur başlığı", "abajur şapkası", "abajur iskeleti") hariç listesindedir.
   - Diğer ürünlerin nitelikleri (ör. Powerbank'te mAh, Kulaklık'ta kablosuz/kablolu) kaynakları eklenirken aynı şekilde ayrılır; ileride bu ayrım ayrı bir sözlük dosyasına taşınabilir.
11. **Ürün türünü baş isim belirler (Türkçe dil bilgisi; Hilal önerisi).** Ajan ana ürün ve nitelik kelimelerini ezberlemez; Türkçenin kurallarını kullanır. Türkçede sıfat ve tamlayan ismin önüne gelir, baş isim sondadır: "Nemlendirici Şampuan" bir şampuandır, "nemlendirici" onu niteleyen sıfattır. Aynı kelime bir üründe ana ad ("Nemlendirici Gece Kremi"), başka bir üründe sıfat ("Nemlendirici Şampuan") olabilir. Ajan ürün adını şu sırayla okur:
   1. **Marka atılır.** Marka listesi ajanın zaten açtığı kategori sayfasındaki filtre panelinden okunur (Gratis'te "MARKA" listesi); ezberlenmez, site yeni marka ekledikçe kendiliğinden güncellenir. IKEA'da seri adı (FADO, TERTIAL), Bauhaus'ta marka (Eglo, Nisaluce) kartta ayrı satırdadır. İngilizce marka adları İngilizce ürün adı sayılmaz: "Urban **Care**", "Arko **Sun** Care", "**Simple**", "Hada Labo Tokyo" gibi.
   2. **Sayı ve birimler atılır** (ml, gr, cm, SPF değeri, renk ve model kodu); bunlar niteliktir (karar 7).
   3. **Kalan ad sondan başa okunur;** bulunan ilk ürün adı baş isimdir, önündekiler sıfat ya da tamlayandır.
   4. **Genel isimler** (krem, losyon, serum, sprey, jel, süt, stik) türünü önündeki tamlayandan alır; zincirleme tamlamalar da böyle çözülür: "Nemlendirici Gündüz Kremi" → nemlendirici, "Güneş Yüz Kremi" ve "Güneş Serumu" → güneş kremi. Tamlayanı olmayan genel isim ("Gece Yüz Kremi") belirsizdir; orada kategori kuralı ya da kararsızlar listesi devreye girer.
   5. **Türkçe ekler tanınır:** iyelik ve tamlama ekleri (şampuan**ı**, pudra**sı**, krem**i**), ayrılma eki (güneş**ten**) ve ünsüz yumuşaması (stik → stiği).
   6. **Bağlaçla birleşen iki baş isim** ("Şampuan & Duş Jeli", "2'si 1 arada") ürünün çok işlevli olduğunu gösterir (karar 8).
   7. Kelime listeleri ürünü **bulur**, baş isim kuralı **doğrular:** dahil ifadesi geçen ama baş ismi başka bir ürün olan satır (ör. "Nemlendirici Şampuan" Nemlendirici için, "Güneş Pudrası" Güneş Kremi için) eşleşmez. İstisna: karar 8 ve 10'daki çok işlevli ürünler. Baş ismi bir cilt bakım ürünü olup SPF değeri ya da güneş koruması taşıyan ürün (ör. "Güneş Korumalı Nemlendirici Krem 30SPF", baş ismi nemlendirici) asıl kategorisinde kural 4'e göre, Güneş Kremi'nde ise ikinci kategori olarak `orta` güvenle yer alır. Hariç listeleri güvenlik ağı olarak kalır.
   - Site de aynı ayrımı yapıyor: Gratis'in şampuan filtrelerinde "Nemlendirici" bir **etki**, "200 ml / 400 ml" bir **hacim** seçeneğidir.
   - Deneme (28 Kasım verisi, marka listeleri Gratis filtre panelinden): Şampuan'da 78 satırın 76'sında, Güneş Kremi'nde 81 satırın 70'inde kural kelime listeleriyle aynı sonuca vardı. Ayrılan Güneş Kremi satırlarının hepsi SPF'li cilt bakım ürünleridir ve karar 10'a göre çok işlevlidir. Bu kural Ajan 1 koduna PR birleştikten sonra eklenecek; Sema'nın #123 notlarındaki "Güneş Pudrası" ve "Nemlendirici Şampuan / Duş Jeli / Mat Ruj / Fondöten" örnekleri kelime eklemeden bu kuralla çözülür.

## Kararlar (26 Aralık 2026, #183)

12. **Ürünlerimizin boyu: en çok rakibi olan boy.** Rakip ortancası yalnız aynı boydaki rakiplerden hesaplanıyor (Ajan 2, #183). Ürünlerimiz simülasyon olduğu için gerçek bir boyları yok; boyu **rakip verisinden biz seçtik.** Kural: her ürüne, boyun seçildiği taramada en çok rakibi olan boy verilir; boy sonra sabit kalır (aşağıda Güncelleme). Boy `data/urun-listesi-web.csv` içindeki `birim_miktar` sütununa, Ajan 1'in yazdığı biçimde (`300 ml`) yazılır.
   - **Gerekçe:** Ortanca en kalabalık grupta en güvenilir sonucu verir; karşılaştırma için en fazla veri bu boyda var. Tek kural bütün ürünlere aynı uygulanır, ürün ürün tercih yapılmaz.
   - **Sayım:** 17 Aralık taraması (`data/ajan1-cikti.csv`), yalnız elenmemiş satırlar:

     | Ürün | Seçilen boy | Rakip | Sonraki boylar |
     |---|---|---:|---|
     | Nemlendirici | 50 ml | 27 | 40 ml (1) |
     | Şampuan | 300 ml | 14 | 400 ml (10), 500 ml (9), 330 ml (8) |
     | Parfüm | 50 ml | 37 | 100 ml (16) |
     | Güneş Kremi | 50 ml | 54 | 40 ml (12), 20 gr (4) |

   - **Şampuan:** Boylar birbirine en yakın olan ürün bu; seçim kararı değiştirebiliyor (500 ml seçilseydi fiyatımız rakiplerden yüksek görünürdü). 300 ml hem en çok rakibi olan boy hem de liste fiyatımıza (269 TL) en uygun boy: 300 ml rakip ortancası 284 TL, 500 ml'ninki 219 TL.
   - **Boyu yazılmayan ürünler:** Ruj ve Masa Lambası'nda rakip verisinde boy yok (Ruj'un 80 satırında da boş); bunlar şimdiki gibi bütün rakiplerle karşılaştırılır. Diğer 19 ürünün (Kozmetik dışı, Masa Lambası hariç) bu taramada rakip verisi yok; boyları boş kalır.
   - **ml ile gr karışmaz:** Güneş Kremi 50 ml olduğu için 20 gr'lık stik ürünleri ortancaya girmez. Fiyat ml'ye bölünmez; büyük boyun ml fiyatı genelde daha ucuz olduğu için ml fiyatı yanıltır (karar 4'teki ml başı karşılaştırma bu kararla gereksiz hâle geldi).
   - **Güncelleme (27 Aralık'ta değişti):** Boy bir kez seçilir ve sabit kalır. Sonraki taramalarda en çok rakibi olan boy değişse de liste güncellenmez. Aynı boyda rakip sayısı Ajan 2'nin en az rakip sınırının (3) altına düşerse Ajan 2 `veri_topla` der, Ajan 1 o ürünü derin toplamayla (sınır 200) yeniden tarar. Ajan 3 aynı boy kuralıyla yeniden hesaplar (#183, Denetim).
     - Hilal: 27 Aralık taramasında Şampuan'da en çok rakibi olan boy 400 ml'ye geçti, 300 ml 4 rakibe düştü. 300 ml'de kalmayı seçti.
     - Claude: Düşüşün piyasadan değil 100 ürün sınırından geldiğini çalışma raporundan gösterdi: Gratis Şampuan'da 5 sayfada 100 karta ulaşılıp durulmuş, bunların 27'si kuru şampuan olarak elenmiş; hangi boyların ilk 100'e girdiği Gratis'in sıralamasına bağlı. Ürünün boyunun bu örneklemeye göre değişmemesini, fiyat hafızasında aynı ürünün aynı boyla izlenmesini ve sunumdan önce Ajan 2'nin kararının ve diğer ajanların testlerinin yerinden oynamamasını gerekçe olarak sundu.
     - Sonuç: Şampuan 300 ml'de kalır. 27 Aralık taramasında 300 ml'de 4 rakip var (ortanca 289 TL; 400 ml'de 15, 350 ml'de 13). Bu 4 satırın hiçbiri profesyonel seri değil. Nemlendirici, Parfüm ve Güneş Kremi'nde en çok rakibi olan boy değişmedi (50 ml).

## Kararlar (27 Aralık 2026, #194)

13. **Profesyonel (salon) şampuan serileri Şampuan'a eşleşmez.** Şampuan'ın hariç listesine "profesyonel", "professionals" ve "professionnel" eklendi.
   - **İlke:** Karar 10 ve 11'deki soru: müşteri bu ürünü bizim ürünümüzün yerine alır mı? Salon serisi, 269 TL'lik sıradan bir şampuanın yerine alınmaz; ayrı bir segmenttir.
   - **Nereden çıktı:** #194'teki canlı koşuda (27 Aralık) Şampuan 300 ml'de 8 rakip vardı; 4'ü 756 TL'lik Wella Professionals Invigo idi. Bu satırlar makul aralığın dışında olduğu için `dusuk` güven almış, ama otomatik bandın (807 TL) altında kaldığı için ortancaya girmişti. Ortanca 570 TL çıktı ve Ajan 2 fiyatı 269 TL'den 570 TL'ye çıkarmayı önerdi (+%112). Ajan 2 hocanın kuralını doğru uyguluyordu; yanlışlık verideydi (Tuana'nın #194 notu).
   - **Açık not:** Bu kural veri görüldükten sonra yazıldı. Sonuca göre seçilmiş bir kural olmasın diye, olaydan önce yapılmış bağımsız bir sette sınandı: Tuana'nın elle etiketlediği 407 satır (`tests/test_ajan1_eslesme_regresyon.py`). Bu sette doğru etiketli hiçbir satır elenmedi.
   - **Tekil "professional" bilerek eklenmedi.** İlk denemede eklendi ve etiketli sette "Bioblas Professional Siyah Sarımsak Şampuanı 1000 ml" satırını eledi; Tuana bu satırı doğru eşleşme diye etiketlemişti. Bioblas sıradan bir market markasıdır, "Professional" adında yalnız reklam olarak geçer. Bilinen sınırlama: adında tekil "Professional" geçen gerçek salon serileri (ör. Schwarzkopf Professional) bu kuralla yakalanmaz. Marka listesi tutmak karar 11'e aykırı olduğu için bu sınırlama kabul edildi.
   - **Sonuç:** 27 Aralık verisinde Şampuan 300 ml'de 4 rakip kalır (384, 299, 239, 239 TL), ortanca 269 TL. Bu, Ajan 2'nin en az 3 rakip sınırının hemen üstündedir; sonuç kırılgandır ve öyle raporlanır. Hocanın #183'te beklediği 284 TL'ye göre ayar yapılmadı; fark, Gratis'in ilk 100 ürününün değişmesinden gelir (17 Aralık'taki 76 şampuanın yalnız 9'u bu taramada var).
   - **Parfüm ve Güneş Kremi'ne kural eklenmedi.** İkisinde de ortanca yükseldi (Parfüm 799 → 1.099 TL, Güneş Kremi 640,5 → 769 TL), ama iki taramada da bulunan ürünlerin hiçbirinin fiyatı değişmedi; değişim ilk 100'e giren ve çıkan ürünlerden geliyor ve bu ürünler gerçek 50 ml parfüm ve güneş kremleri. Ortanca yüksek çıktı diye ürün elemek, veriyi istenen sonuca göre ayarlamak olurdu.
   - **Diğer ajanlar:** Ajan 2 ve Ajan 3'ün kodu ve mesaj biçimi değişmez. Kod bu tabloyu okuduğu için değişiklik `src/ajan1/ortak.py`'de yalnız İngilizce kelime listesine "professionals" ve "professionnel" eklenmesini gerektirdi (karar 7: İngilizce ifadeler ek almaz).

---

Üretim: Bu tablo Claude ile taslaklandı, Tuğba Tuana Kaygısız gözden geçirip onayladı. Prompt özeti: "src/simulasyon.py'deki 25 ürün için benzer eşleşme tanımı taslakla: dahil/hariç anahtar kelimeler, beklenen birim/miktar, liste fiyatına göre makul rakip fiyat aralığı." 25 Kasım güncellemesi (Masa Lambası notu, karar 5) Claude ile yazıldı, Tuğba Tuana Kaygısız onayladı. 28 Kasım güncellemesi (kararlar 6–11, Kozmetik satırlarındaki İngilizce karşılıklar ve Masa Lambası'na "abajur") Hilal Elçin Şahin'in #115'teki toplu önerisinden Claude ile yazıldı; Tuğba Tuana Kaygısız ve Sema Nur Doğan'ın incelemesine sunuldu. 26 Aralık güncellemesi (karar 12, ürün boyları) Hilal Elçin Şahin'in #183 kararıyla Claude ile yazıldı; Tuğba Tuana Kaygısız ve Sema Nur Doğan'ın incelemesine sunuldu. 27 Aralık güncellemesi (karar 13, Şampuan satırındaki profesyonel seri kelimeleri) Tuğba Tuana Kaygısız'ın #194 notu üzerine, Hilal Elçin Şahin'in kararıyla Claude ile yazıldı; Tuğba Tuana Kaygısız ve Sema Nur Doğan'ın incelemesine sunulacak.
