---
name: ajan1-isleme
description: Ajan 1'in (toplama) ikinci aşaması. ajan1-alma'nın getirdiği ham ürün kartlarından fiyatı okur, ürünleri bizim ürünlerle eşleştirir, eleme kurallarını uygular, tekrarları ayıklar ve fiyat değişiminin nedenini not eder. Sayfalar alındıktan sonra kullan.
---

# ajan1-isleme: Fiyat okuma, eşleştirme ve eleme (Ajan 1)

**Sahibi:** Hilal Elçin Şahin · **Issue:** #114 · **Önceki:** `ajan1-alma` · **Sonraki:** `ajan1-teslim`

## Kısaca

- **Fiyat:** Herkesin şartsız ödediği en düşük fiyat karşılaştırma fiyatıdır. Kart, kupon, çoklu alım gibi koşullu fiyatlar yalnız rapora yazılır.
- **Eşleştirme:** `docs/eslesme-tanimlari.md`'deki dahil/hariç ifadeleri ve baş isim doğrulaması. Kitaplarda D&R'ın kendi kategorisi esas alınır.
- **Eleme:** Satır silinmez, `elendi` alanına gerekçe yazılır: fiyat bandı dışı (rakibin normal fiyatı bizimkinin 0,3–3 katı dışında), çoklu paket, stok yok.
- **Tekrar:** Aynı adres bir kez yazılır; çok işlevli ürün (ör. SPF'li nemlendirici) iki kategoride de yer alır.
- **Rapor notları:** Kampanya bitişi, önceki taramaya göre fiyat değişiminin nedeni, şüpheli fiyat sıçraması.
- **Çıktısı:** 19 sütunlu tablo (ve sözleşme dışı ek bilgi dosyası) `ajan1-teslim`'e gider.

## 1. Fiyat okuma
- Sayfada görünen fiyat metni olduğu gibi `ham_fiyat_metni`'ne yazılır (`₺1.299,90`).
- Türkçe biçim sayıya çevrilir: nokta binlik, virgül kuruş → `1299.90`.
- Sayfada iki fiyat varsa üstü çizili olan `liste_fiyati`, indirimli olan `indirimli_fiyat` olur.
- `fiyat_turu` sayfadaki etikete göre doldurulur: etiket yoksa `liste`, indirim etiketi varsa `indirimli`, kampanya etiketi varsa `kampanya`.
- **Karşılaştırma fiyatı:** Herkesin şartsız, peşin, tek ürün için ödediği ve sayfada görebildiğimiz en düşük fiyat. `ham_fiyat_metni` bu fiyatın sayfadaki metnidir.
  - Şartsız sepette indirim ("Sepette %20", başka koşul yok) kategori sayfasında görünüyorsa diğer indirimler gibi karşılaştırma fiyatı olur (`fiyat_turu = indirimli`).
  - Gratis'in sarı **"Kampanya Fiyatı"** kutusu şartsız kampanyadır: kutudaki fiyat `indirimli_fiyat`'a yazılır (`fiyat_turu = kampanya`). Eşleşme ve bant normal fiyatla yapılır; kampanya Ajan 2'de ayrı hat olarak raporlanır (`kampanya_notu`). Kutuda kart, üyelik ya da kupon şartı yazıyorsa (ör. "Gold&Platinum Özel Fiyat") koşullu sayılır (12 Aralık karar kaydı).
  - Koşullu indirimler karşılaştırmaya girmez, yalnız rapora yazılır: üyelik/kart (ör. Gratis Card), kupon, banka kampanyası, alt sepet tutarı, çoklu alım ("2. ürün %50").
  - Taksit vade farkı ürünün değil ödeme şeklinin fiyatıdır; peşin fiyat kullanılır. Kargo ücreti ürün fiyatına katılmaz.

## 2. Eşleştirme (`docs/eslesme-tanimlari.md`)
- Ürün adında en az bir "dahil" ifadesi geçmeli, hiçbir "hariç" ifadesi geçmemeli (örnek: Şampuan'da "kuru şampuan", "köpek" hariç).
- **Nemlendirici (Gratis):** Ürün, adından çok Gratis'in "Yüz Nemlendirici Gece Kremleri" kategorisinde bulunmasına göre dahil sayılır; "hariç" listesi (göz kremi, göz çevresi, serum, maske) yine uygulanır. Kitaplardaki "D&R kategori" kuralıyla aynı mantık. Bu kural #122 ile `docs/eslesme-tanimlari.md`'ye girdi; adı yetmeyip yalnız kategoriyle gelen satır `orta` güven alır.
- **İfadeler nasıl aranır (karar 7):** Kelime başından aranır; önünde harf olamaz ("Pahalı" içindeki "halı" sayılmaz), rakam olabilir ("50SPF"). Türkçe ifadelerin her kelimesi Türkçe ad ve isim eklerini alabilir ("güneşten koruyucu" → "güneş koruyucu", "lambaları", ünsüz yumuşaması "stiği"); rastgele devam kabul edilmez. İngilizce ifadeler ek almaz ("car shampoo", "Care Shampoo"yu yakalamaz). Büyük "I" hem Türkçe ("ı") hem İngilizce ("i") okunur ("LIPSTICK").
- **Baş isim doğrulaması (karar 11):** Kelime listeleri ürünü bulur, baş isim doğrular. Ürün adından marka (Gratis'te kategori sayfasındaki filtre panelinin "MARKA" listesi, IKEA'da seri adı satırı) ve sayı + birimler atılır; tireden sonraki açıklama ("- Moisturizing Lip Balm") baş isim taşımaz. Kalan ad sondan başa okunur; bulunan ilk ürün adı baş isimdir. Genel isimler (krem, losyon, serum, sprey, jel, süt, stik) türünü önündeki tamlayandan alır ("Nemlendirici Gündüz Kremi" → nemlendirici, "Güneş Serumu" → güneş). Bağlaçla birleşen iki baş isim ("&", "ve", "2'si 1 arada") her biri ayrı okunur. Bağlaçtan sonraki parçada baş ismin önünde bir sıfat varsa bağlaç iki ürünü değil iki sıfatı bağlıyordur ve ad bölünmeden okunur: "Nemlendirici, Onarıcı ve Aydınlatıcı Güneş Kremi" bir güneş kremidir, Nemlendirici'de yer almaz. Bağlaçtan önceki parça bir ürün adıyla bitiyorsa bağlaç iki ürünü bağlar ve ad bölünür: "Şampuan ve Canlandırıcı Duş Jeli" hem şampuan hem duş jelidir. "-ıcı/-ici" ile biten ad (nemlendirici) sıfat da olabileceği için bu sayılmaz: "Nemlendirici ve Aydınlatıcı Güneş Kremi" bölünmez. Hariç listesi bağlaç kuralından önce gelir: "Şampuan & Saç Kremi 2'si 1 arada", "saç kremi" Şampuan'ın hariç listesinde olduğu için elenir. Baş isim başka bir ürünse satır eşleşmez, raporda `baş isim: <ad>` gerekçesiyle hariç sayılır ("Nemlendirici Şampuan" Nemlendirici için). Baş isim olabilecek adlar aynı kategorinin dahil ifadeleri, çok kelimeli hariç ifadeleri ("saç kremi") ve kodda listelenen başka ürünlerdir (pudra, duş jeli, fondöten...). Tek kelimelik hariç ifadeler ("saç", "dudak") nitelik olabileceği için baş isim sayılmaz. Baş isim bulunamazsa (yalnız genel isim) karar kelime listesine ve kategori kuralına kalır.
  - **Kitaplarda uygulanmaz (26 Aralık, D&R):** Kitap adı ürünün türünü söylemez ("Bir Masal" bir roman olabilir). Kitap ürünleri D&R'ın kendi kategori sayfasıyla bulunur (eşleşme tanımındaki "D&R kategori" kuralı); hariç ifadeler yine uygulanır.
- **Çok işlevli ürünler (karar 8, 10, 11.7):** SPF ya da güneş koruması taşıyan cilt bakım ürünü (baş ismi nemlendirici ya da krem/losyon/serum) Güneş Kremi'nde `orta` güvenle yer alır; baş ismi nemlendiriciyse asıl kategorisi Nemlendirici'de de kural 4'e göre yer alır. Ürün hangi kategori sayfasında bulunduysa diğer kategorisinin satırı da yazılır. Aynı `urun_url` aynı ürünümüzde iki kez yazılmaz (karar 9); çok işlevli ürünler çalışma raporunda `cok_islevli` listesindedir.
- **Ton eşitleyici krem (7 Aralık):** Güneş Kremi'nde adı "ton eşitleyici", "cilt tonu eşitleyici" ya da "tone up" diyen ürün, adında Güneş Kremi'nin bir dahil ifadesi (güneş, sun stick, sun cream, UV koruma …) yoksa ton eşitleyici kremdir ve hariç tutulur (`ton eşitleyici krem`). Bu, çok işlevli ürün kuralının (11.7) bir istisnasıdır: "Cilt Tonu Eşitleyici Krem 30+SPF" SPF taşısa da Güneş Kremi'ne girmez. Adında güneş ifadesi olan ürün ("Innisfree Tone Up Güneş Kremi", "Renkli Güneş Koruyucu") kalır.
- Miktar okunabiliyorsa `birim_miktar`'a yazılır (`400 ml`).
- `eslesme_guveni`: dahil ifadesi + miktar uyumlu + makul aralıkta → `yuksek`; biri eksik → `orta`; makul aralık dışı → `dusuk`. Makul aralığa rakibin **normal (liste) fiyatıyla** bakılır (13 Aralık).
  Çok işlevli ürünün ikinci kategorisindeki satırı, makul aralıktaysa `orta`dır.

## 3. Eleme (satır silinmez, `elendi` alanına gerekçe yazılır)
- Rakibin **normal (liste) fiyatı**, **web fiyatlı listedeki** (`data/urun-listesi-web.csv`) liste fiyatımızın 0,3 katından az ya da 3 katından fazla → `fiyat bandı dışı`. Kampanya ya da indirimli fiyat bantta kullanılmaz: geçici indirim ürünün türünü değiştirmez (13 Aralık; Ajan 2 ve Ajan 3 de aynı kuralla, #172). Bu kural katıdır: bant dışı her satır mutlaka işaretlenir. *(Ajan 3, işaretlenmemiş bant dışı satırları da kendisi "elenen" sayıyor; işaretlenmezse Ajan 2 ile Ajan 3'ün sayıları tutmaz ve zincir geri döner.)*
- 2'li, 3'lü paketler → `çoklu paket` (Saklama Kabı Seti hariç). Paket ancak miktarla birlikte yazılmışsa sayılır ("3'lü", "3x", "2x400 ml", "400 ml x 2", "6 Adet" (2 ve üzeri; "1 Adet" tek üründür), "set", "kit", "paket"; "+" ile birleşen ve her biri kendi miktarını taşıyan iki ürün: "Parfüm 50 ml + Vücut Losyonu 100 ml"); "Lazer X3", "X5 Max" gibi ürün adları, "60x20 cm" gibi ölçüler ve miktarsız "+" ("Kepek + Saç Dökülmesine Karşı Şampuan") paket değildir. Hediye ürün ("Banyo Lifi Hediyeli", "+ 10 ml Hediye") karşılaştırmayı etkilemez: adın hediye kısmı eşleştirme ve paket kuralından önce atılır, ürün asıl ürünüyle okunur ve hediye yüzünden elenmez. Hediyenin önünde ayraç ya da miktar yoksa sınırı bilinmediği için yalnız "hediye" kelimesi atılır ("Maybelline Mat Ruj Ayna Hediyeli", "Sevgiliye Hediye Kadın Parfüm"). İngilizce "Gift Set" hediye değil settir, paket kuralına kalır.
  - Kitapta "5 Kitap Takım", "Kitap Takımı" ve "Seti" birden çok kitaptır → `çoklu paket` (26 Aralık). "1.Kitap" serinin bir cildidir, tek kitaptır. "Seti" eki bütün ürünlerde set sayılır ("Ruj Seti").
- Stokta yok → `stok yok`.
- **Masa Lambası notu:** Liste fiyatımız 399 TL olduğu için IKEA satırlarının çoğu bant dışı kalacak (karar 5). Bu beklenen bir durum, hata değil.

## 4. Tekrar ayıklama
- Aynı `urun_url` birden fazla kez geldiyse tek satır kalır. *(Neden: "öne çıkanlar" ve liste alanında aynı ürün iki kez görünürse medyana iki kez girer.)*

## 5. Fiyat değişimi notu (çalışma raporuna)
Her ürün için rapora yazılır:
- Kaç satır kampanyalı/indirimli, kaç satır normal fiyatlı.
- Normal ve kampanyalı fiyatların **ayrı ayrı** medyanı.
- Değişimin nedeni, sayfadaki etikete ve önceki taramaya (`data/web-fiyat-taramasi.csv`) göre. Karşılaştırma ürün düzeyindedir: bugünkü satırların liste fiyatı medyanı, önceki taramada aynı ürün ve sitenin medyanıyla karşılaştırılır; %5'ten küçük fark "aynı" sayılır:
  - Kampanyalı/indirimli satır var, liste fiyatı aynı → "Kampanyalı fiyat (liste fiyatı medyanı X TL); normal fiyat değişmedi."
  - Liste fiyatı aynı, kampanya yok → "Liste fiyatı önceki taramayla aynı düzeyde."
  - Liste fiyatı düşmüş → "Liste fiyatı düştü (eski → yeni); kalıcı olabilir."
  - Liste fiyatı yükselmiş → "Liste fiyatı yükseldi (eski → yeni)."
  - Önceki taramada bu ürün ve site yoksa → "karşılaştırılamadı".
  - Önceki tarama kategori sayfasının ilk ürünleriyle yapıldığı için (`n` sütunu) örneklem bugünküyle birebir aynı değildir; rapora bu not ve önceki `n` de yazılır.
  - Ürün sayıları %25'ten fazla farklıysa kesin hüküm ("düştü, kalıcı olabilir") verilmez; not "örneklem farklı (önceki n, bugün n); fark fiyattan değil örneklemden olabilir" der. Fark %5'ten küçükse "aynı düzeyde; örneklem farklı" yazılır. *(28 Kasım: önceki Parfüm taraması 24 ürünle, bugünkü 99 ürünle yapıldı; Masa Lambası'nda önceki taramada abajurlar yoktu.)*
- **Kampanya tarihleri:** Kampanyanın başlangıç ve bitiş tarihi kategori sayfasında görünüyorsa rapora yazılır. Görünmüyorsa ürün sayfası ayrıca açılmaz (düşük hacim sözü); raporda "kampanyalı, bitiş tarihi bilinmiyor" yazar. Bitiş tarihi geçmiş bir kampanya fiyatı, satır taze olsa bile yeniden toplanmalıdır; bunu Ajan 2 ve Ajan 3 rapordan okuyarak bildirir.
- **Fiyat nedenleri:** Her ürün için karşılaştırmaya girmeyen fiyatlar ve nedeni yazılır: kart/üyelik, kupon, çoklu alım, koşullu sepette indirim, taksit, kargo eşiği. Sepette indirim kategori sayfasında görünmüyorsa "sepette indirim olup olmadığı bilinmiyor" yazılır.
- **Kategori ve ürün sayfası farkı:** Fiyat kategori sayfasından okunur. Ajan 3 onaydan önce ürün sayfasındaki fiyatı elle kontrol ettiği için raporda "fiyat kategori sayfasından okundu; ürün sayfasında sepette ya da kartla ek indirim görünebilir" notu bulunur.
- Medyan önceki taramadan **%50'den fazla** saparsa uyarı verilir (öneri: Claude · onay: Hilal). *(Bu kadar büyük bir fark genellikle fiyatın yanlış okunduğunu gösterir.)*
- **Aynı ürünün fiyatı (6 Aralık):** Aynı adres hem önceki tabloda hem bu toplamada etiketsiz (`fiyat_turu = liste`) ve liste fiyatı %50'den fazla değişmişse rapora `supheli_fiyat_degisimi` notu düşülür; satır elenmez. Kampanya ve indirim zaten etiketli olduğu için bu not yalnız yanlış fiyat öğesinin (taksit, birim fiyat) okunmasını yakalamaya yöneliktir.

Bu notlar 19 sütunlu tabloya eklenmez; tablo ortak sözleşmeye (#117) bağlı. Notlar `runs/ajan1/` raporunda durur, Ajan 2 ve 3 oradan okur.

## 6. Ek bilgi dosyası (sözleşme dışı, 26 Aralık)

Ana tablo 19 sütunda kalır; Ajan 2 fazladan sütunu kabul etmiyor. Paket, kampanya türü ve kargo bilgisi her satır için `data/ajan1-ek-bilgi.csv` dosyasına yazılır (`src/ajan1/ek_bilgi.py`). Anahtar `rakip_site` + `urun_url`; dosya ana tablodaki adreslerden fazlasını içermez, kısmi toplamada toplanmayan ürünlerin eski satırları kalır.

- `paket_turu` (`tek` / `coklu` / `set`), `paket_adedi`, `paket_birim_miktar`, `birim_basi_fiyat` (karşılaştırma fiyatı / adet).
- `kampanya_turu`: karşılaştırmaya giren fiyatın türü (`indirim`, `kampanya`) ve karşılaştırmaya girmeyen koşullu fiyatların türleri (`kart_uyelik`, `kupon`, `banka`, `coklu_alim`, `sepet_tutari`, `sepette_dogrulanmadi`, `diger_kosullu`); `kosullu_fiyat`: koşullu fiyatların en düşüğü.
- `kargo`: kartta "Kargo Bedava" yazıyorsa `ucretsiz`, yazmıyorsa boş (bilinmiyor). Kargo eşikleri kategori sayfasında yazmadığı için toplanmaz.
- `kaynak` = `urun_url`, `uretim_zamani` = `cekilme_zamani`.

Ajan 2 bu dosyayı henüz kullanmıyor; birim fiyat karşılaştırması istenirse dosya `rakip_site` + `urun_url` ile birleştirilir.

## 7. Değişim nedeni (27 Aralık, `src/ajan1/neden.py`)
Her koşu tabloyu yazmadan önce mevcut tabloyu `data/ajan1-cikti-onceki.csv` olarak saklar ve bu tabloyla ürün bazında karşılaştırır. Ortanca, Ajan 2'nin ortancaya aldığı satırlardan hesaplanır (aynı eleme işlevi: aynı boy, bant, stok, KDV). Her ürün için:
- **Ortak ürünler** (iki koşuda aynı `urun_url`): kaçının fiyatı değişti, ortak ortanca nasıl değişti. Elma elmayla: piyasa fiyatı gerçekten değişti mi?
- **Giren / çıkan ürünler** ve ortancaları: vitrin (ürün kümesi) değişimi. **Kuralla çıkan** ürünler (bugünkü eşleşme kurallarıyla elenen) ayrı sayılır.
- Tek cümlelik sonuç: değişim fiyattan mı, ürün kümesinden mi, eşleşme kuralı değişikliğinden mi?
- **Uyarılar** (karar vermez, işaretler): az rakip (aynı boyda 10'dan az yüksek/orta güvenli), vitrin değişti (önceki ürünlerin yarısından azı bugün de var), düşük güven etkisi (düşük güvenli satırlar çıkınca ortanca %5'ten fazla değişiyor).

Çıktı: çalışma raporunda `degisim_nedeni` ve `data/ajan1-degisim-nedeni.csv`. Rapor insanlar içindir; Ajan 2 ve Ajan 3'ün girdisi ve mesaj biçimi değişmez. Elle: `python -m src.ajan1.neden [ONCEKI_CSV] [SIMDI_CSV]`.

## Karar kaydı (28 Kasım 2026)

- **Fiyat değişiminin nedeni (Hilal):** 3 günlük bir indirim ya da zam medyanı bir anda kaydırırsa, değişimin sitenin yaptığı bir işlemden kaynaklandığı bildirilmeli; böylece fiyat karşılaştırması yanlış yorumlanmaz. Kampanya değilse, rakibin artık gerçekten daha düşük fiyattan sattığını da bilmeliyiz.
- **İndirim etiketi (Hilal):** Nedeni medyan karşılaştırmasıyla tahmin etmek yerine, her ürünün sayfasındaki indirim/kampanya etiketinden doğrudan okumak.
- **Nemlendirici eşleşmesi (Hilal):** Ürünü adına göre değil işlevine göre eşleştirmek; gece kremi de bir yüz nemlendiricisi. Gratis'in kategorisine güvenmek, çünkü müşteri rakip fiyatını o kategori üzerinden görüyor. Öneri Tuğba'ya #115'te sunuldu.
- **Kampanya bitişi (Hilal):** Veri Ajan 3'e ulaşana kadar kampanya bitebilir. Kampanya tarihleri belliyse Ajan 2 ve 3'e bildirilmeli; kampanyası bitmiş ürünün verisi, tazelik kontrolünü geçse bile yeniden toplanmalı.
- **Katı bant kuralı (Hilal):** Bant dışı satırlar kesinlikle işaretlenecek. Gratis fiyatlarımıza yakın olsa da uçuk fiyatları asıl diğer sitelerde göreceğiz; bunlar gözden kaçmamalı.
- **Karşılaştırma fiyatı ilkesi (Hilal):** Herkesin koşulsuz, şartsız alabileceği fiyat kullanılacak. Kart indirimi gibi her sitede olmayan uygulamalar ve taksit vade farkı gibi online alışverişte fiyat farkı yaratan sebepler tespit edilip Ajan 2 ve 3'e gönderilmeden önce nedenleriyle belirtilecek. Sepette indirim de bir indirimdir; müşteri için fark yaratmaz, diğer indirimlerle aynı yöntemle ele alınır.
- **Kontrollerin seçimi (Hilal):** Önceki taramayla karşılaştırma ve tekrar ayıklama, skill'leri zenginleştirme isteğim üzerine önerilen kontroller arasından seçildi.
- **Türkçe dil bilgisi ve çok işlevli ürünler (Hilal, #123):** Ajan ana ürün ve nitelikleri ezberlememeli, Türkçenin kurallarını kullanmalı: sıfat ve tamlayan ismin önüne gelir, zincirleme tamlamalar es geçilmez, marka adları ürün adından ayrı tutulur. Nemlendiriciye SPF ya da güneş koruyucu özelliği eklendiğinde ürün çok işlevlilik kazanır.
- **2'si 1 arada ürünler (Hilal, 28 Kasım):** "Şampuan & Saç Kremi 2'si 1 arada" gibi ürünler, saç kremi hariç listesinde olduğu için elenmeye devam eder.
- **Skill ile kod uyumu (Hilal, 28 Kasım akşamı):** Skill ajanın işleyişini tanımlar; kod skill'e göre şekillenir, tersi değil. Kuralları ve mantığı belli bir yapıya göre yazılan kod hem geliştirmeyi hızlandırır hem de sistemin sürdürülebilirliğini korur. Bu yüzden skill'de yazıp kodda olmayan önceki taramayla karşılaştırma koda eklendi.
- *Claude'un katkısı:* Kampanya süresi çoğu zaman sayfada yazmadığı için "geçici" yerine "kampanyalı" ifadesini önerdi. Notların 19 sütunlu tabloya değil çalışma raporuna yazılmasını önerdi (sözleşme #117). Nemlendirici kategorisindeki eşleşme riskini fark etti. Kampanya tarihlerinin çoğu zaman yalnız ürün sayfasında yazdığını, her ürün sayfasını açmanın düşük hacim sözüyle çeliştiğini belirtip tarihin yalnız kategori sayfasında görünüyorsa alınmasını önerdi. Bandın web fiyatlı listeye göre hesaplandığının yazılmasını ve Ajan 3'ün işaretlenmemiş bant dışı satırları saydığını fark etti. Koşullu sepette indirimlerin (alt sepet tutarı, çoklu alım) şartsız olanlardan ayrılmasını, sepette indirimin yalnız görünüyorsa kullanılmasını, vade farkının finansman maliyeti olduğu için katılmamasını ve Ajan 3'ün ürün sayfası kontrolü için kategori/ürün sayfası farkının rapora not edilmesini önerdi. Önceki tarama satır satır fiyat değil ürün başına özet (medyan, n) tuttuğu için karşılaştırmanın ürün düzeyinde, liste fiyatı medyanıyla ve %5 eşiğiyle yapılmasını önerdi; kampanya/indirim etiketi satır düzeyinde okunmaya devam ediyor. Son çalıştırmada notun Parfüm ve Masa Lambası'nda örneklem farkını fiyat değişimi gibi gösterdiğini fark edip %25 örneklem kuralını önerdi. Baş isim kuralını gerçek veride denerken üç düzeltme önerdi: Türkçe ekler yalnız bilinen eklerle sınırlandı ("ayt" kökü "Aydınlatıcı"yı yakalıyordu), tek kelimelik hariç ifadeler baş isim sayılmadı ("Yağlı Saç Derisi İçin" şampuanı eliyordu), tireden sonraki açıklama okunmadı ("Lipstick Balm - Moisturizing Lip Balm").

## Karar kaydı (29 Kasım 2026)

- **Sıfatları bağlayan "ve" (Hilal):** Sema'nın #126 onay notu üzerine karar verildi: "Nemlendirici, Onarıcı ve Aydınlatıcı … Güneş Kremi" gibi bir güneş kremi Nemlendirici'de yer almaz. Karar 11.7'deki istisna yalnız baş ismi cilt bakım ürünü olan SPF'li ürünler içindir; adında "nemlendirici" sıfatı geçen güneş kremleri ("Maruderm … Nemlendirici Yüz Güneş Kremi") zaten Nemlendirici'de değildi, bu ürünler de onlarla tutarlı kalır.
- *Claude'un katkısı:* Hatanın nedenini buldu: bağlaç iki ürünü değil iki sıfatı bağlıyordu, ad yanlış yerden bölünüyordu. Aynı hatanın "The Ceel … Nemlendirici Aydınlatıcı ve Leke Karşıtı … Güneş Kremi"yi de etkilediğini gerçek veride gösterdi. "2'si 1 arada"nın bu kurala girmemesini ("Orien Men 2'si 1 Arada … Şampuan & Duş Jeli" iki ürün kalır) ve set kuralının yalnız iki tarafında da miktar olan "+" için geçerli olmasını önerdi ("Kepek + Saç Dökülmesine Karşı Şampuan" eleme dışı).
- **Bağlaçtan önceki ürün adı, Adet ve hediye (Hilal, 30 Kasım, Sema'nın #129 notu):** "Şampuan ve Canlandırıcı Duş Jeli" Şampuan'dan eleniyor, "Şampuan & Duş Jeli" dahil kalıyordu; aynı tür ürün araya bir sıfat girdi diye farklı sonuç alıyordu. Kurallar donmadan düzeltilmesine karar verildi; karar kesinleşmeden önce bu adlı ürün görülmek istendi. Böyle bir adın iki ayrı ürünü tek ilanda birleştiren bir kampanya olabileceğinden şüphelenildi ve webde örnek arandı. Bu adla ürün çıkmadı; aramada "6 Adet" çoklu paketlerin elenmediği ve hediyeli ilanların hediye ürünün adıyla yanlış okunabildiği görüldü. Kararlar: 2 ve üzeri "Adet" çoklu pakettir. Hediye ürünün fiyatı bizi de müşteriyi de ilgilendirmez; ürünün yanında verilen hediye, ürünün kategorisini etkilememeli.
- *Claude'un katkısı:* Tutarsızlığı fark etti; bağlaçtan önceki parçanın ürün adıyla bitmesi ölçütünü ve "-ıcı/-ici" istisnasını önerdi. Hediyenin yalnız not olarak yazılmasının kodda kategoriyi değiştirmeye devam edeceğini gösterip kuralın koda da eklenmesini önerdi.
- **Lip balm ve eşleştirme doğruluğu (Hilal, 30 Kasım):** Tuana 29 Kasım verisinin elenmemiş 364 satırını etiketledi: 352 Doğru, 12 Yanlış. Yanlışların 4'ünü #129 zaten düzeltiyor; 5'i Golden Rose "Tinted Lip Balm Ruj". Kurallar donmadan "lip balm" Ruj'un hariç listesine eklendi (geliştirme seti bunun için var); "Balm in Lipstick" ruj kalır. "Lip balm" tireden sonraki açıklamaya bakmaz ("Lipstick Balm 09 - Moisturizing Lip Balm" ruj kalır); diğer hariç ifadeleri tireden sonrasına da bakar ("EDP 100 ml - Tester" elenir; Sema, #129). Ton eşitleyici kremler (3 satır) adından ayrılamadığı için 2. haftaya kaldı. *(7 Aralık'ta çözüldü, aşağıya bkz.)* Etiketler Claude ile ön doldurulduğu için bu setin sonucu iyimser sayılır; 2 Aralık test seti ön doldurma olmadan etiketlenir.
- *Claude'un katkısı:* Hariç listesinde "lip balm" olmadığını, ön doldurmanın etiketleri kurallarımıza yaklaştırmış olabileceğini fark etti; test setinin ön doldurmasız etiketlenmesini önerdi.

## Karar kaydı (7 Aralık 2026)

- **Ton eşitleyici kremler (Hilal):** 2. haftaya bıraktığımız işlerin zincir çalıştıktan sonra bu hafta yapılmasını istedim. TL/ml İnşa 3'e kaldı (Tuana, #143); ton eşitleyici kremler yalnız Ajan 1'in içinde kaldığı için bu hafta yapıldı. Üç seçenekten dar kuralı seçtim.
- *Claude'un katkısı:* Üç seçenek sundu: yalnız ton eşitleyiciler için dar kural, adında güneş geçmeyen her SPF'li kremi eleyen geniş kural (karar 10'daki SPF'li nemlendiricileri de eleyeceği için önermedi) ya da sınırlama olarak bırakmak. Tuana'nın 30 Kasım ölçütünü (kendini güneş koruyucu olarak tanıtan Doğru, ton eşitleyici krem olarak tanıtan Yanlış) addaki güneş ifadesine bağladı ve 29 Kasım etiketleriyle denedi: Güneş Kremi'ndeki 21 ton eşitleyiciden 3 Yanlış'ın üçü de elenir, 18 Doğru'nun hiçbiri elenmez. 7 Aralık verisinde 2 satır düşer (Mia Klinika, Bionnex).
- **Sonuç:** Ajan 2 ve Ajan 3'ün sözleşmesi değişmez; satır, lip balm gibi tabloya hiç girmez.

## Karar kaydı (12 Aralık 2026)

- **"Kampanya Fiyatı" kutusu (Hilal):** İnşa 3 temiz klasör provasında Ajan 3, Gratis'in yeni sarı "Kampanya Fiyatı" kutusundaki fiyatı (ana fiyatın %40'ı) şartsız sayıp Ajan 1'i reddetti; Ajan 1 bu tanımadığı etiketi kuralı gereği karşılaştırmaya almamış, `bilinmeyen_fiyat_etiketi` olarak rapora yazmıştı. Gizli pencerede ürün sayfasında şart görmedim; Gratis Kart'ı olmayan hesabımla sepete eklediğimde %60 indirim kartsız, kuponsuz uygulandı (Hada Labo Tokyo krem 750 → 300 TL). Bu indirim Gratis'e üye girişi yapan her müşteri için geçerli. Gratis Kart'a özel indirimlerde şart indirim kutusunun içinde yazar ve indirimden yararlanmak için önce Gratis Kart açılması gerektiği uyarısı gösterilir; burada ikisi de yok. Bu yüzden şartsız sayılır.
- *Claude'un katkısı:* Sepete eklemek için giriş istenmesinin Gratis'te her ürün için geçerli olduğunu, kampanyaya özel bir şart sayılamayacağını belirtti. Ajan 1'in kategori sayfasında da aynı yazıyı gördüğünü çalışma raporundan doğruladı (12 Aralık 18:57 çalışma raporunda 331 kayıt). Kuralı "sepette indirim" ile aynı sınıfa koydu; koşullu etiketlere önce bakıldığı için "Gratis Kart Kampanya Fiyatı" gibi şart yazan bir etiket yine koşullu kalır. Ana fiyatın üstü çizilmediği için `ustu_cizili_dogrulanamadi` uyarısının bu kartlarda çıkmamasını, `fiyat_turu`'nun `kampanya` olmasını önerdi.
- **Sonuç:** Kampanya Fiyatı karşılaştırma fiyatı olur, `fiyat_turu = kampanya`. Ajan 2 ve Ajan 3'ün sözleşmesi değişmez (`kampanya` zaten izinli değer); Ajan 3'ün canlı kontrolü artık tablodaki indirimli fiyatla karşılaştırır.

## Karar kaydı (13 Aralık 2026)

- **Bant ve makul aralık normal fiyatla (Hilal):** Ajan 2 ve Ajan 3 artık bant ve medyanı rakibin normal fiyatıyla hesaplıyor (#172). Ajan 1 de normal fiyatı alır; yoksa kampanya yüzünden işaretlediğimiz satırlar onların analizinden de düşer.
- *Claude'un katkısı:* Ajan 2 ve Ajan 3'ün Ajan 1'in `elendi` işaretine uyduğunu, bu yüzden Ajan 1'deki eski kuralın 12 Aralık tablosunda 83 satırı dışarıda bıraktığını gösterdi. Aynı gerekçe eşleşme güveninin makul aralığı için de geçerli olduğundan ikisini birlikte normal fiyata geçirdi.
- **Sonuç:** `eleme_gerekcesi` ve `guven` rakibin liste fiyatını alır. Repodaki 12 Aralık tablosu değiştirilmedi (demo planı bayat tabloyla başlıyor); bir sonraki canlı toplamada yeni kural uygulanır.

## Karar kaydı (26 Aralık 2026)
- **Ek bilgiyi ayrı dosyaya yazma (Hilal):** Paket adedi, kampanya türü ve kargo bilgisinin sözleşmeyi değiştirmeden ayrı bir dosyaya yazılmasını seçtim; ana tablo 19 sütunda kalıyor, Tuana'nın ve Sema'nın kodu değişmiyor. Ajan 2 isterse sonra bağlanır.
- **Ekran görüntüsünü bırakma (Hilal):** Her ürün için kanıt olarak ekran görüntüsü saklanamayacağını söyleyip bunu yalnız kategorisinden emin olunmayan ve çoklu sette karşılaştırması zor ürünlerle sınırlamayı önerdim. Sonra Ajan 3 fiyatı kaynağa dönüp canlı doğruluyorsa ekran görüntüsüne gerek olup olmadığını sordum; canlı kontrolün fiyatı doğruladığını, paket adedinin de bu dosyayla kodda çözüldüğünü görünce ekran görüntüsünü yapmamaya karar verdim.
- *Claude'un katkısı:* Ajan 2'nin başlığı tam 19 sütun istediğini, fazladan sütunun bütün tabloyu reddettireceğini buldu. Ek dosyanın ana tablodaki adreslerle sınırlı kalmasını ve her sayının kaynak ile üretim zamanını taşımasını önerdi.

## Karar kaydı (27 Aralık 2026, #194)
- **Değişimin nedenini raporlama (Hilal):** #194'te Şampuan, Parfüm ve Güneş Kremi'nin ortancası çok yükseldi. Karar artış ya da azalış çıktığında bunun nedenini (ör. yeni giren Kore güneş kremleri) raporlamak istedim: ortancada anlayamadığımız bir sıçrama görürsek nedenini bilip kendi fiyatımıza ona göre karar vermek bizi daha iyi bir konuma taşır.
- **Elma elmayla (Hilal):** Daha önce elmayı elmayla kıyaslamamız gerektiğini söylemiştim; ortancanın farklı ürünlerden oluşan örneklemleri kıyaslamayı sağladığının farkındayım, ama biz hangi ürünü sattığımızı (markamızı) bilmiyoruz. Bu yüzden karar vitrinin ortancasıyla verilir, açıklama iki koşuda da olan aynı ürünlerin karşılaştırmasıyla yapılır.
- **Vitrini okuma (Hilal):** Gratis yeni ürünleri tanıtmak için ilk sayfaya koyar, müşteri de seçimini genelde ilk sayfadan yapar; bu yüzden Gratis'in ve diğer sitelerin her türlü değişikliğine hazır olmamız gerekir. Geçen haftaki ürünleri her hafta bilerek aramak, kendimize iyimser bir test grubu seçmek olur; bunu yapmamaya karar verdim. Sıralama değişse aynı ürünlere ulaşmanın Çekirdeğin süre sınırını aşıp aşmayacağını da sordum.
- **Karşılaştırma tabanı (Hilal):** Her koşudan önce mevcut tablonun `data/ajan1-cikti-onceki.csv` olarak saklanmasını seçtim; boş klasörde `baslat.py` ile de çalışır.
- **Raporu ajanların okuması (Hilal):** Ajanların da okumasını istedim ve Tuana'ya Ajan 2'de değişiklik ricasında bulundum. Tuana, Ajan 2'nin hocanın #183 ve #185 kuralını birebir uyguladığını, yanlışlığın veride olduğunu yazdı; zam sınırı (%20) ve dar bant (0,4–2,5) seçeneklerini sundu. Diğer ajanlar sonradan değişse de sorun çıkmayacak şekilde ilerlemeye karar verdim: rapor şimdilik yalnız insanlar için; Ajan 2'nin okuması ve Tuana'nın iki seçeneği teslimden sonra grupça konuşulacak.
- **İyimserlik ve overfitting'e karşı (Hilal):** Wella'yı çıkarmak için bahane arıyormuş gibi görünmek, modelin iyimser davranmasını ve overfitting yapmasını istemedim. Bu yüzden karar 13 bir ilkeye dayandırıldı ve olaydan önce yapılmış 407 etiketli satırla sınandı; hocanın beklediği 284 TL'ye göre ayar yapılmadı; Parfüm ve Güneş Kremi'ne kural eklenmedi.
- **Düşük güven (Hilal):** Düşük güven olarak etiketlenmiş ürünlerin neden ortancaya eklendiğini sordum. Ajan 2'nin kodunda değiştirilmedi; yerine "düşük güven etkisi" uyarısı eklendi.
- **Bu bir çözüm mü (Hilal):** Karar 13'ün sorunun kökünü değil bu haftaki belirtisini çözdüğünü gördüm; kök (küçük ve oynak örneklem) için aynı koşuda derin toplamayı seçtim (`ajan1-alma`).
- **Sayfa düzeni kontrolü (Hilal, sonraki adım):** Geçen haftalarda Gratis başlıkları h1 yerine h5'ten çektiği için hata almıştık. Veri çekmeden önce sitenin tasarım ve düzen kodlarının bir önceki koşuyla aynı olup olmadığı kontrol edilmeli. Bu teslime yetişmedi.
- *Claude'un katkısı:* #194 tablosunu önceki tabloyla adres adres karşılaştırıp üç üründe de iki koşuda ortak hiçbir ürünün fiyatının değişmediğini, ortanca değişiminin tamamen vitrine giren ve çıkan ürünlerden geldiğini buldu (Şampuan'da 17 Aralık'taki 76 üründen yalnız 9'u). Güneş Kremi'ndeki artışın asıl kaynağının yeni Kore ürünleri değil vitrinden çıkan 14 ucuz ürün olduğunu gösterdi. Sayfa düzeni kontrolünün bu haftaki sorunu yakalamayacağını (düzen aynıydı, sıra değişmişti) ve içerik kontrolünün ayrı gerektiğini, bunun da "vitrin değişti" uyarısıyla karşılandığını önerdi. Ortancanın Ajan 2'nin kendi eleme işleviyle hesaplanmasını önerdi; düşük güven etkisi uyarısının Wella'yı kelime kuralı olmadan da yakalayacağını gösterdi. Tuana'nın dar bant hesabında ortancanın 299 değil 269 TL çıktığını not etti.
- **Sonuç:** `src/ajan1/neden.py`, `tests/test_ajan1_neden.py`; çalışma raporunda `degisim_nedeni` ve `derin_ayni_kosu`; `data/ajan1-degisim-nedeni.csv`. Ajan 2 ve Ajan 3 değişmedi.
