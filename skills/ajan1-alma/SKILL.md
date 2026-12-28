---
name: ajan1-alma
description: Ajan 1'in (toplama) ilk aşaması. Rakip sitelerin kategori sayfalarını kurallara uyarak açar, sayfanın gerçekten yüklendiğini kontrol eder ve ham ürün kartlarını ajan1-isleme'ye verir. Rakip fiyatı toplanacağı zaman kullan.
---

# ajan1-alma: Rakip sayfalarını kurallara uyarak alma (Ajan 1)

**Sahibi:** Hilal Elçin Şahin · **Issue:** #114 · **Sonraki aşama:** `ajan1-isleme`

## Kısaca

- **Ne alır:** Gratis (5 kozmetik ürünü), IKEA ve Bauhaus (Masa Lambası), D&R (4 kitap ürünü) kategori sayfaları.
- **Nasıl:** Playwright ile açar. Arama sayfası açmaz; kategori başına en fazla 100 ürün okur (Ajan 2 bir ürüne `veri_topla` derse o ürün için 200).
- **Kurallara uyar:** Her sayfadan önce robots.txt'ye bakar. Bekleme sırası: Crawl-delay → 429'un istediği süre → 3–5 sn rastgele. İkinci 429'da ya da ikinci zaman aşımında siteyi bırakır.
- **Sayfa gerçekten geldi mi bakar:** Ürün yoksa boş tablo üretmez; nedenini ve öneriyi yazar. Bot doğrulamasını aşmaya çalışmaz.
- **Kişisel veri almaz:** Yorum, kullanıcı adı, satıcı profili yok.
- **Çıktısı:** Ham ürün kartları `ajan1-isleme`'ye gider; açılan her sayfanın izi `runs/ajan1/` raporuna yazılır.

## Kaynaklar (İnşa Haftası 1)

| Ürün | Site | Kategori sayfası | Tarayıcı |
|---|---|---|---|
| Masa Lambası | IKEA | Masa Lambaları | Gerekli: liste JavaScript ile 24'er yükleniyor (`?page=N`); sayfa adım adım kaydırılır, her yeni yüklemede bekleme kuralı uygulanır |
| Masa Lambası | Bauhaus (İnşa 2, ikinci kaynak) | Masa Lambası | Kaydırılmaz: kaydırınca devamı robots.txt'de yasak bir servis adresinden (`&sort=`) geliyor. `?sayfa=N` ilk N×24 ürünü sunucuda tek seferde çiziyor; tek istekle `?sayfa=5` (en fazla 100 ürün) açılır |
| Nemlendirici | Gratis | Yüz Nemlendirici Gece Kremleri | Gerekmez (ürünler ham HTML'de); sayfalar `?page=N` ile gezilir |
| Şampuan | Gratis | Şampuanlar | Gerekmez |
| Parfüm | Gratis | Parfüm | Gerekmez |
| Güneş Kremi | Gratis | Güneş Ürünleri | Gerekmez |
| Ruj | Gratis | Ruj | Gerekmez |
| Roman, Deneme, Şiir Kitabı, Çocuk Kitabı | D&R (26 Aralık) | Roman, Deneme Yazın, Şiir, Çocuk ve Gençlik | Gerekmez (kartlar ham HTML'de, sayfa başına 40); sayfalar `?Page=N` ile gezilir. `?SortOrder=` robots.txt'de yasak, kullanılmaz. Ders Kitabı alınmadı: D&R'ın "Ders ve Sınav Kitapları" kategorisi çoğunlukla soru bankası ve deneme |

Kod bütün siteleri aynı Playwright tarayıcısıyla açar (`arac = playwright`); "Gerekmez", ürünlerin JavaScript olmadan da sayfada olduğu anlamına gelir.

**Kurulum (bir kez):** Kök dizinde `python baslat.py --sadece-kur` (izole `.venv`, `requirements.txt` ve Playwright Chromium; İnşa 3). Çekirdek, ajanı çalıştırırken `.venv`'i `PATH`'in başına koyduğu için `python` her işletim sisteminde `.venv`'deki Python'dur. Çalıştırma: `python -m src.ajan1.calistir`.

Kaynak seçimi ve robots.txt / kullanım şartları kontrolü: `docs/oneri.md` §3. Diğer siteler sonraki haftalarda `ajan1-kaynak-ekleme` ile eklenir.

## Erişim kuralları

1. **Yalnızca kategori ve ürün sayfaları.** Arama sayfaları (`/search`, `/arama/`, `q=`, `query=`) robots.txt ile yasak; açılmaz.
2. **Bekleme, şu sırayla:**
   - robots.txt'de bizim gruba (`User-agent: *`) yazılmış `Crawl-delay` varsa ona uyulur; başka bir bota (ör. Bingbot) yazılan süre bize uygulanmaz (28 Kasım kontrolünde Gratis ve IKEA'da yok).
   - Site 429 (çok fazla istek) dönerse sitenin istediği kadar beklenir; ikinci 429'da o site bırakılır.
   - Sayfa hiç cevap vermezse (zaman aşımı, bağlantı hatası) site "yavaşla" diyor sayılır: **30 saniye** beklenip bir kez daha denenir; ikinci zaman aşımında o site bırakılır, sıradaki siteye geçilir. *(28 Kasım: Gratis Ruj sayfasında zaman aşımı alındı.)*
   - Sunucu hatası (5xx) bir kez daha denenir.
   - Site bir şey söylemiyorsa istekler arasında **3–5 saniye rastgele** beklenir.
3. **Sınır:** Kategori başına en fazla **100 ürün** (öneri: Claude · onay: Hilal). Sınıra ulaşılırsa durulur ve kayda yazılır.
   - **Derin toplama istisnası (26 Aralık):** Ajan 2'nin son çıktısında (`data/ajan2-cikti.json`, en fazla 7 günlük) ürünün eylemi `veri_topla` ise ve o site/ürün için son toplama 100 sınırına takıldıysa, bir sonraki toplamada **yalnız o site ve ürün için** sınır **200** olur. Kategorinin tamamı zaten okunuyorsa (IKEA ve Bauhaus'ta Masa Lambası) sınır değişmez. Bekleme ve robots.txt kuralları aynen geçerlidir; plan ve gerekçesi çalışma kaydına (`derin_toplama`) yazılır. Kapatmak için `--derin_yok`. Kod: `src/ajan1/derin.py`.
   - **Aynı koşuda derin toplama (27 Aralık):** Vitrin (ilk 100 ürün) sınıra takıldıysa ve bizim boyumuzda 10'dan az yüksek/orta güvenli rakip verdiyse, aynı kategori **aynı koşuda** 200'e kadar yeniden okunur. Koşu 300 saniyeyi geçmişse yapılmaz (Ajan 1'in süre sınırı 600 sn). Vitrinin dışından gelen satırlar değişim nedeni raporunda `vitrin_disi_n` ile ayrı gösterilir; böylece hangi kararın vitrinden, hangisinin derinden geldiği görülür. Kayıt: çalışma raporunda `derin_ayni_kosu`. Eşik: `src/ajan1/neden.py` `AZ_RAKIP`.
4. **Kişisel veri yok:** Yalnızca ürün adı, fiyat, miktar, stok ve sayfa adresi alınır. Yorum, kullanıcı adı ve satıcı profili alınmaz.
5. **robots.txt her çalıştırmada kontrol edilir.** Her sayfa açılmadan önce adresin sitenin robots.txt dosyasında hâlâ serbest olduğuna bakılır; yasaklanmışsa açılmaz ve kayda yazılır. robots.txt yalnız 200 (kurallar okunur) ya da 404 (dosya yok) dönerse geçerlidir; 403, 5xx ya da bağlantı hatasında kurallar bilinemediği için o site hiç açılmaz ve ürünleri başarısız olarak kayda yazılır. *(24 Kasım'daki elle kontrol o günün durumunu gösterir; siteler kurallarını değiştirebilir.)*

## Girdi kontrolü (sayfa gerçekten geldi mi?)

Bir kategori sayfası şu durumlarda **başarısız** sayılır ve o kategori boş tabloyla geçilmez:
- Sayfa açılmadı ya da hata döndü.
- Sayfada hiç ürün kartı bulunamadı (site tasarımı değişmiş olabilir). Gratis'te kartlar 15 saniyede gelmezse sayfa, bekleme kuralına uyularak bir kez yeniden yüklenir; yine gelmezse kategori başarısız sayılır (#142, sayfa gecikmesi).
- IKEA'da kaydırma bitti ama ürün sayısı ham HTML'deki 3–4 üründen fazla değil. Bu kontrol, Playwright'ın sayfayı gerçekten kaydırıp JavaScript ile yüklenen listeyi aldığını doğrular.

Başarısız kategori `runs/ajan1/` kaydına gerekçesiyle yazılır ve kullanıcıya bildirilir. **Sessizce boş veri üretilmez.** Çalışma yarıda kalsa da o ana kadar okunan kategoriler tabloya ve rapora yazılır; bir kategorinin hatası diğerlerinin verisini kaybettirmez.

## Hata nedeni (kullanıcıya "hata" deyip geçilmez)

Başarısız her kategoriye, çalışma raporunda ve ekranda **neden** ve **öneri** yazılır (`ortak.hata_nedeni`). Kategori sayfasında ürün okunamazsa sayfaya ayrıca bakılır (`sayfa_teshisi`): başlık, ürün bağlantısı sayısı ve doğrulama/"sonuç yok" yazısı var mı. Sayfanın metni rapora yazılmaz, yalnız bu işaretler yazılır.

| Neden | Nasıl anlaşılır | Öneri |
|---|---|---|
| `robots_yasagi` | robots.txt sayfayı yasaklıyor | İzinli bir kategori adresi seç |
| `bot_dogrulamasi` | Sayfada ürün yok, doğrulama işareti var ("robot değilim", "Just a moment", captcha) | Elle açıp bak; bekleyip tekrar dene, sık çalıştırma |
| `erisim_engeli` | HTTP 403 (sayfa ya da robots.txt) | Bekleyip tekrar dene; sürerse erişim kurallarına bak |
| `hiz_siniri` | İkinci 429 | Birkaç dakika bekle |
| `baglanti` | Adres çözülemedi, bağlantı koptu (`net::ERR_...`) | İnternet bağlantısını kontrol et |
| `zaman_asimi` | İkinci zaman aşımı (ilk denemede atlatılan zaman aşımı sonraki hatayı örtmez) | Biraz sonra tekrar dene |
| `site_hatasi` | HTTP 5xx | Biraz sonra tekrar dene |
| `adres_degisti` | HTTP 404 | Kategori adresini site parçasında güncelle |
| `sonuc_yok` | Site "sonuç bulunamadı" yazıyor | Kategori adresini kontrol et |
| `tasarim_degisti` | Sayfada ürün bağlantıları var ama kartlar okunamadı | Kart seçicisini güncelle (2 Aralık Gratis vakası) |
| `kod_hatasi` | Ajan 1 kodunda beklenmeyen hata | Hata metnine bak, kodu düzelt |
| `belirlenemedi` | Hiçbiri | Sayfayı elle aç, iz kaydına bak |

**Bot doğrulaması aşılmaz.** Ajan doğrulamayı çözmeye, gizlenmeye ya da tarayıcı kimliğini değiştirmeye çalışmaz; yalnız tespit edip bildirir. Sayfada ürün bağlantıları varken görülen captcha (ör. bülten formu) doğrulama sayılmaz.

Site bırakılınca denenmeyen ürünler, bırakılmaya yol açan ürünün nedenini alır.

Neden, red yanıt raporunda da `toplanamadi` sonucunun yanında yazılır; böylece Ajan 2 ve Ajan 3 sorunun sitede mi, Ajan 1'de mi olduğunu görür.

## İz

Açılan her sayfanın adresi, zamanı, robots.txt kontrolünün sonucu ve kaç ürün okunduğu `runs/ajan1/` altındaki çalışma kaydına yazılır.

## Karar kaydı (28 Kasım 2026)

- **Kaynak kapsamı (Hilal):** Yalnızca IKEA ile başlamak elendi. Masa Lambası satırlarının çoğu 3 kat kuralıyla elenecek; bu, Ajan 2 ve 3'ün elinde kanıt olarak çok az veri bırakır ve çıkarım yapmalarını zorlaştırır.
- **Gratis seçimi (Hilal):** Gratis fiyatları listemize yakın. İşleyişi önce bu "cevabı bilinen" veriyle görmek; hataları erken fark etmeyi, analiz kısmını revize etmeyi ve Playwright/Python tarafında gerekli güncellemeleri zor kaynaklardan önce yapmayı sağlar.
- **Bekleme süresi (Hilal):** Sürenin bizim değil sitenin belirlemesi gerektiğini sorguladım. Kural buna göre kuruldu: önce `Crawl-delay`, sonra 429, en son bizim varsayılanımız.
- **Rastgele aralık (Hilal):** Sabit 4 saniye yerine 3–5 saniye arası rastgele bekleme. Yavaş başlanır; istendiği gibi gitmezse daha da yavaşlanır.
- **Uyarlanabilir bekleme (Hilal, sonraki haftalar):** Bekleme süresinin sabit bir sayıya değil, sitenin ne kadar rahat çalıştığına göre ayarlanmasını önerdim. İlk başta bunu rastgele aralığın sağlayacağını düşünmüştüm; Claude rastgele beklemenin siteye uyum sağlamadığını düzeltti. Fikir böylece "uyarlanabilir bekleme" olarak netleşti: site rahatsa bekleme kısalır, yükleniyorsa uzar.
- **Kontrollerin zenginleştirilmesi (Hilal):** Skill'lerin tekdüze kaldığını fark edip zenginleştirilmesini istedim. Claude'un önerdiği beş kontrolden robots.txt'nin her çalıştırmada kontrolünü (bu skill), önceki taramayla karşılaştırmayı ve tekrar ayıklamayı (`ajan1-isleme`) bu hafta için seçtim.
- **Zaman aşımı da bir işarettir (Hilal):** Bekleme süresini sitenin belirlemesi gerektiği fikrinden yola çıkarak sayfanın hiç cevap vermemesinin de sitenin "yavaşla" demesi olduğunu söyledim; Claude ilk başta bunu gerekli görmemişti; 28 Kasım'daki Ruj zaman aşımında gerekli olduğu ortaya çıktı ve kural eklendi.
- *Claude'un katkısı:* Rastgele beklemenin hız kazandırmadığını, gerekçenin isteklerin düzenli görünmemesi olduğunu belirtti. Uyarlanabilir beklemede "düşük hacim" sözünü korumak için alt sınırın 3 saniyede sabit kalmasını önerdi. Sayfanın gerçekten yüklendiğini doğrulayan girdi kontrolünü ekledi.

## Karar kaydı (6 Aralık 2026)
- **Hata nedeni (Hilal):** Ajan bir bot doğrulamasından geçemez ve veri çekemezse bunun sebebini belirtmeli; karşılaşılan zorluklarda "hata" deyip geçmek yerine hatanın neyden kaynaklandığı kullanıcıya bildirilmeli. Böylece yalnız bot tespiti değil, her başarısızlık nedeniyle birlikte yazılıyor.
- *Claude'un katkısı:* Nedenleri sitenin açıkça söylediklerinden (doğrulama sayfası, 403, 429) ağ hatasına ve sayfa içeriğine doğru sıralı bir listeye çevirdi. Doğrulamanın aşılmayıp yalnız bildirilmesini, sayfa metninin rapora yazılmamasını ve ürün bağlantısı olan sayfadaki captcha işaretinin doğrulama sayılmamasını önerdi.

## Karar kaydı (26 Aralık 2026)
- **Derin toplama (Hilal):** Ajan 2 aynı boyda yeterli rakip bulamayınca (`veri_topla`) o ürünün bir sonraki toplamada daha derin taranmasını, sınırın yalnız o ürün için 200'e çıkmasını seçtim. Diğer ürünler 100'de kalır; siteye gereksiz yük binmez.
- **Paralel toplamayı bırakma (Hilal):** Ölçülen kazanç (en fazla 35 saniye; toplamanın 1 dk 43 sn'si Gratis'te ve Gratis'in içi kural gereği sıralı) eklenecek riske değmediği için paralel toplamayı yapmamaya karar verdim.
- *Claude'un katkısı:* Mevcut red işleyişinin zaten yalnız sorunlu ürünü yeniden topladığını, asıl boşluğun `veri_topla` ürünleri olduğunu buldu. Sınırın yalnız son toplamada 100'e takılan yerde yükselmesini önerdi, böylece kategorinin tamamı zaten okunan Masa Lambası'nda boşuna derin tarama yapılmaz. Ajan 2 çıktısı için 7 günlük tazelik penceresini önerdi.
- **D&R'ı ekleme (Hilal, 26 Aralık):** Kitap ürünlerinin rakip fiyatı yoktu; D&R için eşleşme kuralları 24 Kasım'dan beri hazırdı ve hoca 26 Kasım dersinde D&R'ı kaynak olarak onaylamıştı (#109, Sema'nın notu: düşük hacim, bekleme, yalnız ad ve fiyat). D&R'ın "Sepette" fiyatını şartsız olduğunu ben gizli pencerede doğrulayana kadar karşılaştırmaya almamaya karar verdim; o zamana kadar normal fiyat kullanılıyor, sepette fiyatı koşullu olarak rapora yazılıyor.
- *Claude'un katkısı:* robots.txt'yi ve kategori sayfalarını Hilal'in bilgisayarındaki tarayıcıyla inceledi; sayfalamanın `?Page=N` ile serbest, sıralama filtresinin yasak olduğunu buldu. "Ders ve Sınav Kitapları" kategorisinin ders kitabı değil çoğunlukla soru bankası olduğunu gösterip Ders Kitabı'nın dışarıda bırakılmasını önerdi. Kitap adı türünü söylemediği için baş isim kuralının kitaplarda uygulanmamasını, "Kitap Takım" ve "Seti" adlı ürünlerin çoklu paket sayılmasını önerdi.

## Karar kaydı (27 Aralık 2026)
- **Vitrin yetmezse derine bakma (Hilal):** Normalde vitrin okunur; vitrinde bizim boyumuzda kıyaslanacak yeterli ürün yoksa aynı koşuda daha derine bakılır. Müşteri de ilk sayfada aradığını bulamazsa aşağı kaydırır. Derinden okunan ürünler raporda ayrı belirtilir.
- *Claude'un katkısı:* #194'te Şampuan 300 ml'de 4 güvenilir rakip kaldığını, böyle bir örneklemde birkaç uç ürünün ortancayı tek başına belirleyebildiğini gösterdi. Mevcut derin toplamanın yalnız Ajan 2 `veri_topla` dediğinde ve bir sonraki koşuda devreye girdiğini, aynı koşuda tetiklenirse boş klasörde de çalışacağını önerdi. Süreyi ölçtü: dünkü koşu 600 saniyenin 251'ini kullandı, Gratis'te sayfa başına yaklaşık 5 saniye. 10 rakip eşiğinin ölçüme değil yargıya dayandığını not etti.
