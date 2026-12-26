---
name: ajan3-isleme
description: Ajan 3'ün (denetim) ikinci aşaması. Ajan 2 çıktısındaki bütün sayıları ham dosyalardan bağımsız olarak yeniden hesaplar, kaynak kayıtlarını denetler ve önerilen fiyat ile maliyet verilmişse eylem uyumunu ve kâr eşiğini uygular. ajan3-alma geçtikten sonra kullan.
---

# ajan3-isleme: bağımsız doğrulama (Ajan 3)

**Sahibi:** Sema Nur Doğan · **Issue:** #116 · **Önceki:** `ajan3-alma` · **Sonraki:** `ajan3-teslim`

## Kontroller (`src/ajan3_denetim.py` → `isleme()`)

`ajan2_analiz` modülü kullanılmaz; hesap `data/urun-listesi-web.csv`, `data/siparisler-web.csv` ve Ajan 1 CSV'sinden yeniden yapılır.

- Ürün kümesi ve kategoriler.
- Liste fiyatı, rakip medyanı, fiyat farkı, kullanılan/elenen sayısı, satış adedi, ciro.
- Pearson fark–adet ve fark–ciro, gözlem sayısı.
- Her CSV satırı için adresi, zamanı ve satır numarası uyan kaynak kaydı; liste ve sipariş dosyası için zamanlı kayıt.
- Eylem izinli değerlerden biri (medyan yoksa yalnız `veri_topla`); gerekçe boş değil.
- `kar_durumu = maliyet_eksik`; `denetim_bekliyor` yalnız o ürün için geçerli maliyet verilmişse kabul edilir.
- **Boy (#183):** `data/urun-listesi-web.csv`'de ürünün `birim_miktar` değeri varsa medyana yalnız aynı boydaki rakipler girer. Boy kodda yeniden ayrıştırılır (`boy_ayristir`; Ajan 2'nin kodu kullanılmaz): `l` → `ml`, `kg` → `gr`; ml ile gr hiç eşit sayılmaz; rakibin boyu yazılı değilse ya da farklıysa satır elenir. Farklı boy karışmışsa sayılar tutmaz ve red → `ajan2` çıkar. Aynı boyda `ASGARI_AYNI_BOY_RAKIP = 3`'ten az geçerli rakip varsa Ajan 2'nin eylemi `veri_topla` olmalıdır, değilse red. Boyu olmayan ürünler (Ruj, Masa Lambası) eskisi gibi bütün rakiplerle karşılaştırılır. Raporda her ürün için `boy` ve kullanılan rakip sayısı görünür (onayda `karsilastirilan_boy`, `karsilastirilan_rakip_sayisi`).

Medyana girmeyen satır: boyu farklı ya da bilinmeyen (boylu üründe, #183), `elendi` dolu (Saklama Kabı Seti'nde `çoklu paket` hariç), `stok_durumu = yok`, `kdv_dahil ≠ evet` ya da işaretlenmemiş olsa da rakibin `liste_fiyati` değeri web liste fiyatımızın 0,3–3 katı dışında (eşleşme kuralı 2; sınırlar dahil). Hepsi "elenen" sayılır. Medyan da `liste_fiyati` ile yeniden hesaplanır; rakibin indirimli fiyatı karşılaştırmaya girmez (12 Aralık kararı, #169).

## Kâr eşiği (`girdi_tablosu()`, `kar_denetimi()`)

Kaynak ve hesap kontrolleri geçtikten sonra yalnız `--fiyat` dosyasındaki ürünler denetlenir. Birim kâr = önerilen fiyat − birim maliyet; **0 TL'nin üstünde** olmalı. Kampanya cümlesinden indirim yüzdesi türetilmez. Maliyeti kullanıcı girer (#184): maliyeti olmayan ürün kâr denetimine girmez.

**Red mesajı (#186):** Reddedilen fiyat ve neden sayıyla yazılır, ör. `Parfüm: reddedilen fiyat 799.00 TL, 799.00 − 839.30 = -40.30 TL, birim kâr 0 TL'nin üstünde değil (birim maliyet 839.30 TL)`. Ara fiyat reddedilirse `reddedilen ara fiyat …` yazar. Ürün başına tek parça `Ürün: …` biçimindedir ve içinde `; ` bulunmaz (Ajan 2 bu parçayı ürün bazında okur).

**Ara fiyat (#186):** Fiyat satırının kaynağı `…; ara_fiyat; reddedilen=799.00|999.00` ile biterse fiyat aynı kurallarla denetlenir (eylem uyumu, kâr eşiği) ve ayrıca (son reddedilen + liste fiyatı) ÷ 2 değerine, yarım kuruş yukarı yuvarlanarak, eşit olmalıdır; değilse red. Ara fiyat yalnız `kampanya_test_et` ve `fiyati_artir` eyleminde olur. Onayda kalem `reddedilen_fiyatlar_tl` ve `denenen_fiyatlar_tl` taşır.

| Durum | Sonuç |
|---|---|
| Kâr ≤ 0, geçersiz fiyat satırı ya da veride olmayan ürün | Red → `ajan2`, bütün alan yolları |
| Eylem `fiyati_koru` ve fiyat web liste fiyatına eşit değil | Red → `ajan2` |
| Eylem `kampanya_test_et` ve fiyat web liste fiyatından düşük değil | Red → `ajan2` |
| Eylem `fiyati_artir` ve fiyat web liste fiyatından yüksek değil ya da yeniden hesaplanan rakip medyanından yüksek (#185) | Red → `ajan2` |
| Gerçek veride onaylanacak ürün için geçerli canlı kontrol kaydı 3 farklı rakip sayfasından (medyana giren sayfa azsa hepsinden) az | Beklemede |
| Fiyat dosyası yok/boş ya da maliyet dosyasında geçersiz satır | Beklemede |
| Ürünün maliyeti yok (maliyet dosyası hiç verilmedi ya da o ürün dosyada yok), eylem ve fiyat kontrolleri geçti (#184) | Kâr denetlenmeden onay: kalemde `kar_denetimi = yapilmadi`, TL kâr yazılmaz; raporda ve zarf gerekçesinde "Maliyet girilmedi, kârlılık denetlenmedi." |
| Boylu üründe aynı boyda 3'ten az rakip varken eylem `veri_topla` değil, ya da farklı boy ortancaya karışmış (#183) | Red → `ajan2` |
| Ara fiyat son reddedilen ile liste fiyatının ortası değil, ya da `kampanya_test_et`/`fiyati_artir` dışı eylemde (#186) | Red → `ajan2` |
| Listedeki bir ürünün Ajan 2 eylemi `veri_topla` (ör. Masa Lambası), kâr eşiğin üstünde olsa da | Beklemede |
| Listedeki bütün ürünler geçti | Onay (yalnız listelenen ürünler); kalan ürünler nihai raporda `karara_baglanmayan_urunler` altında ve zarf gerekçesinde |

### Maliyet (#184)

Maliyet artık uydurma değil: kullanıcı isterse `urun,birim_maliyet_tl,kaynak,uretim_zamani` CSV'si yükler (web arayüzü ya da `--maliyet`). Eski `data/ajan3-maliyet-gercek-urunler.csv` (liste fiyatı × 0,70, `sentetik_test`) 26 Aralık'ta kaldırıldı; gerekirse yalnız `tests/` altında sentetik örnek olarak durur. Dosya yoksa ya da ürün dosyada yoksa Ajan 3 diğer kontrolleri yapıp onay verir ve raporda **"Maliyet girilmedi, kârlılık denetlenmedi."** yazar (`kar_denetimi: yapilmadi`, kısmi girişte `kismen`); `kâr eşiği` geçen kontroller listesine girmez, `yapilmayan_kontroller` altında yazılır. Maliyet girilen ürünlerde kâr denetimi eskisi gibi çalışır, zararına fiyat reddedilir. Gerçek veride maliyet kaynağı `sentetik_test` ise `maliyet_notu` yine yazılır.

Tutar biçimi: nokta ondalık, en çok iki hane. Ürün fiyat ve maliyet dosyasında tek satır. Zaman saat dilimli ISO 8601.

Fiyat ve maliyet kayıtlarının yaşı kodla denetlenmiyor (bilinen sınırlama): **gerçek veride kayıtlar sayfadan yeniden okunur**; eski kayıtla onay komutu çalıştırılmaz.

## Canlı fiyat doğrulaması (sayfayı tarayıcıda Claude okur, kayıt kodda denetlenir)

Gerçek Ajan 1 verisinde onay komutundan **önce**: denetlenen her ürün için medyana giren en az 3 farklı rakip satırının (3'ten azsa hepsinin) `urun_url` adresini tarayıcıda aç ve görünen fiyatı `runs/ajan3/` altında bir CSV'ye yaz: `urun,urun_url,sayfa_fiyati_tl,kaynak,uretim_zamani` (`uretim_zamani` = kontrol anı; `kaynak` = kontrolün nasıl yapıldığı). Dosyayı `--canli_kontrol` ile ver. Sayfayı açmadan kayıt yazılmaz.

- Geçerli kayıt: adres eşleşiyor, kontrol çekimden sonra ve son 72 saat içinde.
- Sayfada iki fiyat varsa koşulsuz (herkesin ödediği) fiyat yazılır; kart ya da üyelik fiyatı yazılmaz.
- Sayfa fiyatı CSV'den farklıysa red → `ajan1`. Satır `kampanya` ise gerekçe, kampanyanın bitmiş olabileceğini ve Ajan 1'in yeniden toplaması gerektiğini de yazar; bitiş tarihleri Ajan 1 raporundaki `kampanya_bitisleri` listesindedir.
- Onaylanacak bir ürünün geçerli kayıtlı sayfa sayısı bunun altındaysa ya da dosyada geçersiz satır varsa beklemede. Aynı sayfa bir kez sayılır.

Kod sayfaya istek atmaz; kaydın doğruluğu kontrolü yapanın sorumluluğundadır. Sentetik `.example` adreslerine istek atılmaz.

Kampanya eşiği gibi Ajan 2'nin öneri kuralları yeniden denetlenmiyor.
