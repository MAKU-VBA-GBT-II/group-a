---
name: ajan1-kaynak-ekleme
description: Ajan 1'e yeni bir rakip site ekleme kılavuzu (köprü). Sonraki haftalarda Koçtaş, MediaMarkt, Koton ve D&R'ı aynı yolla eklemek için kullan.
---

# ajan1-kaynak-ekleme: Yeni site ekleme (Ajan 1)

**Sahibi:** Hilal Elçin Şahin · **Issue:** #114

## Kısaca

- **Ne için:** Ajan 1'e yeni rakip site eklerken izlenecek yol. Ortak iskelet değişmez, yalnız küçük bir site parçası eklenir.
- **Önce izin:** robots.txt ve kullanım şartları okunur. Otomatik erişimi yasaklayan ya da 403 veren site eklenmez, engel aşılmaz.
- **Önce sözleşme:** Site adı şemaya ve Ajan 2 ile Ajan 3'ün site listesine ekip onayıyla eklenir; eklenmezse tablonun tamamı reddedilir.
- **Sonra kod:** Kategori sayfası (arama değil) → tarayıcı testi → site parçası → eşleşme kontrolü → tek başına deneme → kayıt.
- **Bu yolla eklenenler:** Bauhaus (7 Aralık), D&R (26 Aralık).

Kod iki katmanlıdır: ortak iskelet (bekleme, fiyat okuma, eşleşme, tablo, tazelik kapısı) değişmez; her site için yalnızca küçük bir site parçası eklenir.

## Adımlar
1. **İzin kontrolü:** robots.txt ve kullanım şartları okunur; sonuç `docs/oneri.md` §3'e yazılır. Sayfa devamını kaydırınca yüklüyorsa çağrılan servis adresi de robots.txt'ye göre kontrol edilir *(7 Aralık: Bauhaus'ta bu adres `&sort=` kuralıyla yasak; kaydırma yerine `?sayfa=N` kullanıldı)*. Otomatik erişimi açıkça yasaklayan site eklenmez. Kategori sayfası otomatik erişime 403 gibi bir engel dönüyorsa engel aşılmaya çalışılmaz, başka bir site seçilir *(28 Kasım: Koçtaş Masa Lambası sayfası 403 verdi)*.
2. **Sözleşme ve diğer ajanlar:** Yeni site adı `rakip_site` sütununun izinli değerleri arasında olmalı (`docs/ajan1-cikti-semasi.md`); Ajan 2 (`src/ajan2_analiz.py`) ve Ajan 3 (`src/ajan3_denetim.py`) site adını alan adıyla eşleyen listeye (`SITE_ALAN_ADI`) sahiptir. Listede olmayan sitenin satırları bütün tabloyu reddettirir. Bu yüzden site eklenmeden önce sözleşme, iki ajanın listesi ve `docs/oneri.md` ekip onayıyla güncellenir. *(28 Kasım: Bauhaus bu nedenle 2. haftaya bırakıldı.)* *(7 Aralık: Tuana #163 ile Ajan 2 ve Ajan 3 listelerine ve şemaya ekledi, Sema ve Hilal onayladı.)*
3. **Kategori sayfası:** Ürünün sitedeki kategori sayfası bulunur (arama sayfası kullanılmaz).
4. **Tarayıcı testi:** Sayfa bir kez düz istekle, bir kez tarayıcıyla açılır; ürünler ham HTML'de yoksa site parçası tarayıcı modunda yazılır.
5. **Site parçası:** Ürün adı, liste fiyatı, indirimli fiyat, indirim etiketi ve ürün adresinin sayfada nerede durduğu tanımlanır. *(Kod yazılınca örnekle netleşecek.)*
6. **Eşleşme kontrolü:** Kategori adı eşleşme tanımlarıyla uyuşmuyorsa (Nemlendirici örneği) Ajan 2'ye öneri götürülür.
7. **Deneme:** Yeni site tek başına çalıştırılır; okunan ürün sayısı ve medyan önceki taramayla karşılaştırılır.
8. **Kayıt:** `AGENTS.md` ve `ajan1-alma`'daki kaynak tablosu güncellenir.

## Karar kaydı (28 Kasım 2026)

- **Köprü (Hilal):** Bütün siteleri bu haftaya sığdırmak yerine, adım adım ve sağlam gitmek için IKEA + Gratis ile başlayıp diğer sitelere kolayca bağlanacak bir köprü kurmak.
- *Claude'un katkısı:* Köprüyü "ortak iskelet + her site için küçük bir parça" yapısına çevirdi.
- **İkinci kaynak (Hilal, 28 Kasım):** Masa Lambası için tek kaynağın sonucu taraflı bırakacağını söyledim. İkinci site fiyatlara bakılmadan bir ölçütle seçildi (geniş kitleye satan, çok markalı yapı market). Bauhaus kodu hazırlandı, ama sözleşmedeki site listesi ve Ajan 2 / Ajan 3'ün alan adı listeleri değişmeden eklenemeyeceği için 2. haftaya bırakıldı; bulgusu kanıt olarak PR'a yazıldı.
- *Claude'un katkısı (28 Kasım):* Bauhaus kodunu sözleşmeyi kontrol etmeden yazdı; göndermeden önceki kontrolde engeli buldu ve commit'lemedi. Bu yüzden 2. adım (sözleşme ve diğer ajanlar) eklendi.

## Karar kaydı (7 Aralık 2026)

- **Bauhaus eklendi (Hilal):** Zincir çalıştıktan sonra 2. haftaya bıraktığımız ikinci kaynağın bu hafta eklenmesini istedim. Ekibe sordum; Tuana Ajan 2 / Ajan 3 listelerini ve şemayı #163 ile ekledi, alan adını ben doğruladım.
- *Claude'un katkısı:* robots.txt'yi, yasal uyarıyı ve sayfa yapısını inceledi. Kaydırınca çağrılan servis adresinin robots.txt'de yasak olduğunu (`/*&sort=`) ve `?sayfa=N` adresinin ilk N×24 ürünü sunucuda tek seferde çizdiğini buldu; kaydırma yerine tek istekle `?sayfa=5` açılmasını önerdi. Bauhaus'ta stokta olmayan üründe "Beni Bilgilendir" yazdığını (97 kartta 7) gördü; stok kuralına eklendi.
- **Gerçek sitede deneme (Hilal, Windows, 7 Aralık 21:35):** Bauhaus 97 kart, 94 satır okudu. Aynı denemede IKEA'nın listesi gelmedi (IKEA sitesinde o saatte bütün kategori listeleri boştu, sayfa "{0} ürün" gösteriyordu). Deneme bir hatayı ortaya çıkardı: kısmi toplamada ürün, sitelerinden biri toplanınca "toplandı" sayılıyor ve diğer sitenin eski satırları siliniyordu. Düzeltme: eski satırlar ürün + site çifti başına korunur; teslim kapısı da her sitenin tabloda görünmesini ister (`eksik kaynak`). Deneme tablosu repoya girmedi.
- **Sonuç:** 7 Aralık sayfasında 97 kart, 94 satır (3 kararsız: gece lambası, mini lamba, seyyar lamba). 94 satırın 78'i 1.197 TL üst bandı dışında; Masa Lambası karar 5 gereği hâlâ `veri_topla`, Bauhaus örneklemi büyütür ama eylemi değiştirmez. "Sadece Mağazada" rozetli 9 ürünün fiyatı sayfada herkese açık olduğu için satır yazılır, rapora sayılır.
