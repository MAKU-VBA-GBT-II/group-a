---
name: ajan1-isleme
description: Ajan 1'in (toplama) ikinci aşaması. ajan1-alma'nın getirdiği ham ürün kartlarından fiyatı okur, ürünleri bizim ürünlerle eşleştirir, eleme kurallarını uygular, tekrarları ayıklar ve fiyat değişiminin nedenini not eder. Sayfalar alındıktan sonra kullan.
---

# ajan1-isleme: Fiyat okuma, eşleştirme ve eleme (Ajan 1)

**Sahibi:** Hilal Elçin Şahin · **Issue:** #114 · **Önceki:** `ajan1-alma` · **Sonraki:** `ajan1-teslim`

## 1. Fiyat okuma
- Sayfada görünen fiyat metni olduğu gibi `ham_fiyat_metni`'ne yazılır (`₺1.299,90`).
- Türkçe biçim sayıya çevrilir: nokta binlik, virgül kuruş → `1299.90`.
- Sayfada iki fiyat varsa üstü çizili olan `liste_fiyati`, indirimli olan `indirimli_fiyat` olur.
- `fiyat_turu` sayfadaki etikete göre doldurulur: etiket yoksa `liste`, indirim etiketi varsa `indirimli`, kampanya etiketi varsa `kampanya`.
- **Karşılaştırma fiyatı:** Herkesin şartsız, peşin, tek ürün için ödediği ve sayfada görebildiğimiz en düşük fiyat. `ham_fiyat_metni` bu fiyatın sayfadaki metnidir.
  - Şartsız sepette indirim ("Sepette %20", başka koşul yok) kategori sayfasında görünüyorsa diğer indirimler gibi karşılaştırma fiyatı olur (`fiyat_turu = indirimli`).
  - Koşullu indirimler karşılaştırmaya girmez, yalnız rapora yazılır: üyelik/kart (ör. Gratis Card), kupon, banka kampanyası, alt sepet tutarı, çoklu alım ("2. ürün %50").
  - Taksit vade farkı ürünün değil ödeme şeklinin fiyatıdır; peşin fiyat kullanılır. Kargo ücreti ürün fiyatına katılmaz.

## 2. Eşleştirme (`docs/eslesme-tanimlari.md`)
- Ürün adında en az bir "dahil" ifadesi geçmeli, hiçbir "hariç" ifadesi geçmemeli (örnek: Şampuan'da "kuru şampuan", "köpek" hariç).
- **Nemlendirici (Gratis):** Ürün, adından çok Gratis'in "Yüz Nemlendirici Gece Kremleri" kategorisinde bulunmasına göre dahil sayılır; "hariç" listesi (göz kremi, göz çevresi, serum, maske) yine uygulanır. Kitaplardaki "D&R kategori" kuralıyla aynı mantık. Bu kural #122 ile `docs/eslesme-tanimlari.md`'ye girdi; adı yetmeyip yalnız kategoriyle gelen satır `orta` güven alır.
- **İfadeler nasıl aranır (karar 7):** Kelime başından aranır; önünde harf olamaz ("Pahalı" içindeki "halı" sayılmaz), rakam olabilir ("50SPF"). Türkçe ifadelerin her kelimesi Türkçe ad ve isim eklerini alabilir ("güneşten koruyucu" → "güneş koruyucu", "lambaları", ünsüz yumuşaması "stiği"); rastgele devam kabul edilmez. İngilizce ifadeler ek almaz ("car shampoo", "Care Shampoo"yu yakalamaz). Büyük "I" hem Türkçe ("ı") hem İngilizce ("i") okunur ("LIPSTICK").
- **Baş isim doğrulaması (karar 11):** Kelime listeleri ürünü bulur, baş isim doğrular. Ürün adından marka (Gratis'te kategori sayfasındaki filtre panelinin "MARKA" listesi, IKEA'da seri adı satırı) ve sayı + birimler atılır; tireden sonraki açıklama ("- Moisturizing Lip Balm") baş isim taşımaz. Kalan ad sondan başa okunur; bulunan ilk ürün adı baş isimdir. Genel isimler (krem, losyon, serum, sprey, jel, süt, stik) türünü önündeki tamlayandan alır ("Nemlendirici Gündüz Kremi" → nemlendirici, "Güneş Serumu" → güneş). Bağlaçla birleşen iki baş isim ("&", "ve", "2'si 1 arada") her biri ayrı okunur. Bağlaçtan sonraki parçada baş ismin önünde bir sıfat varsa bağlaç iki ürünü değil iki sıfatı bağlıyordur ve ad bölünmeden okunur: "Nemlendirici, Onarıcı ve Aydınlatıcı Güneş Kremi" bir güneş kremidir, Nemlendirici'de yer almaz. Bağlaçtan önceki parça bir ürün adıyla bitiyorsa bağlaç iki ürünü bağlar ve ad bölünür: "Şampuan ve Canlandırıcı Duş Jeli" hem şampuan hem duş jelidir. "-ıcı/-ici" ile biten ad (nemlendirici) sıfat da olabileceği için bu sayılmaz: "Nemlendirici ve Aydınlatıcı Güneş Kremi" bölünmez. Hariç listesi bağlaç kuralından önce gelir: "Şampuan & Saç Kremi 2'si 1 arada", "saç kremi" Şampuan'ın hariç listesinde olduğu için elenir. Baş isim başka bir ürünse satır eşleşmez, raporda `baş isim: <ad>` gerekçesiyle hariç sayılır ("Nemlendirici Şampuan" Nemlendirici için). Baş isim olabilecek adlar aynı kategorinin dahil ifadeleri, çok kelimeli hariç ifadeleri ("saç kremi") ve kodda listelenen başka ürünlerdir (pudra, duş jeli, fondöten...). Tek kelimelik hariç ifadeler ("saç", "dudak") nitelik olabileceği için baş isim sayılmaz. Baş isim bulunamazsa (yalnız genel isim) karar kelime listesine ve kategori kuralına kalır.
- **Çok işlevli ürünler (karar 8, 10, 11.7):** SPF ya da güneş koruması taşıyan cilt bakım ürünü (baş ismi nemlendirici ya da krem/losyon/serum) Güneş Kremi'nde `orta` güvenle yer alır; baş ismi nemlendiriciyse asıl kategorisi Nemlendirici'de de kural 4'e göre yer alır. Ürün hangi kategori sayfasında bulunduysa diğer kategorisinin satırı da yazılır. Aynı `urun_url` aynı ürünümüzde iki kez yazılmaz (karar 9); çok işlevli ürünler çalışma raporunda `cok_islevli` listesindedir.
- Miktar okunabiliyorsa `birim_miktar`'a yazılır (`400 ml`).
- `eslesme_guveni`: dahil ifadesi + miktar uyumlu + makul aralıkta → `yuksek`; biri eksik → `orta`; makul aralık dışı → `dusuk`.
  Çok işlevli ürünün ikinci kategorisindeki satırı, makul aralıktaysa `orta`dır.

## 3. Eleme (satır silinmez, `elendi` alanına gerekçe yazılır)
- Karşılaştırma fiyatı, **web fiyatlı listedeki** (`data/urun-listesi-web.csv`) liste fiyatımızın 0,3 katından az ya da 3 katından fazla → `fiyat bandı dışı`. Bu kural katıdır: bant dışı her satır mutlaka işaretlenir. *(Ajan 3, işaretlenmemiş bant dışı satırları da kendisi "elenen" sayıyor; işaretlenmezse Ajan 2 ile Ajan 3'ün sayıları tutmaz ve zincir geri döner.)*
- 2'li, 3'lü paketler → `çoklu paket` (Saklama Kabı Seti hariç). Paket ancak miktarla birlikte yazılmışsa sayılır ("3'lü", "3x", "2x400 ml", "400 ml x 2", "6 Adet" (2 ve üzeri; "1 Adet" tek üründür), "set", "kit", "paket"; "+" ile birleşen ve her biri kendi miktarını taşıyan iki ürün: "Parfüm 50 ml + Vücut Losyonu 100 ml"); "Lazer X3", "X5 Max" gibi ürün adları, "60x20 cm" gibi ölçüler ve miktarsız "+" ("Kepek + Saç Dökülmesine Karşı Şampuan") paket değildir. Hediye ürün ("Banyo Lifi Hediyeli", "+ 10 ml Hediye") karşılaştırmayı etkilemez: adın hediye kısmı eşleştirme ve paket kuralından önce atılır, ürün asıl ürünüyle okunur ve hediye yüzünden elenmez. İngilizce "Gift Set" hediye değil settir, paket kuralına kalır.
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

Bu notlar 19 sütunlu tabloya eklenmez; tablo ortak sözleşmeye (#117) bağlı. Notlar `runs/ajan1/` raporunda durur, Ajan 2 ve 3 oradan okur.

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
