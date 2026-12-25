---
name: ajan2-teslim
description: Ajan 2'nin (analiz) son aşaması. Analiz sonucunu docs/mesaj-bicimi.md'deki Ajan 2 → Ajan 3 JSON biçiminde yazar, onay ya da red zarfını üretir, runs/ajan2 altına çalışma izi bırakır, Ajan 3'e devreder ve Issue'ya kanıt yorumu yazar. Analiz bittikten sonra kullan.
---

# ajan2-teslim: Ajan 3'e devir ve kanıt (Ajan 2)

**Rol:** Ajan 2 (analiz) · **Sahibi:** Tuğba Tuana Kaygısız · **Issue:** #115 · **Önceki aşama:** `ajan2-isleme` · **Alıcı:** Ajan 3 (Sema, denetim, #116)

## Çıktılar (`src/ajan2_analiz.py` → `calistir()`)

| Dosya | İçerik |
|---|---|
| `--cikti` (varsayılan `data/ajan2-cikti.json`) | `surum`, `veri_turu`, `para_birimi`, `uretim_zamani`, `siparis_donemi`, `urunler`, `iliskiler`. Yalnız onayda yazılır. |
| `--fiyat` (varsayılan `data/ajan2-onerilen-fiyat.csv`) | Ajan 3'ün `--fiyat` girdisi: `urun,onerilen_fiyat_tl,kaynak,uretim_zamani`. Kural `ajan2-isleme` 8. maddede; `veri_topla` ürünleri yazılmaz. Yalnız onayda yazılır. |
| `--zarf` (varsayılan `data/ajan2-zarf.json`) | Onayda `durum = onay`, `hedef_ajan = ajan3`, `sorunlu_alanlar = []`. Redde `hedef_ajan = ajan1` ve hatalı alan yolları. |
| `runs/ajan2/<zaman>-<onay\|red>.json` | Gerçek araç izi: komut, referans zamanı, girdi ve çıktı MD5'leri, aşama, sonuç ve ürün özeti. |

Çıkış kodları: 0 onay, 2 red (Ajan 1'e), 1 kullanım ya da beklenmeyen hata. Argümanlar okunur okunmaz, doğrulamalardan önce eski çıktı ve zarf silinir; böylece ayrıştırma sonrası hiçbir hata yolunda eski bir `onay` zarfı kalmaz. Silmeden önce yollar karşılaştırılır: `--cikti`, `--zarf` ya da `--fiyat` bir girdiyle ya da birbiriyle aynı dosyayı gösteriyorsa hiçbir şey silinmez, betik 1 ile çıkar. (Zorunlu `--girdi` eksikse dosya yolları bilinmediği için silme yapılamaz; betik yine 1 ile çıkar.)

## Kurallar

- `veri_turu`: Tüm satırların `arac` değeri `sentetik-fixture` ise `sentetik_test`, değilse `web_ve_sentetik_siparis`.
- `uretim_zamani`: `--referans` verilirse o (yalnız sentetik test girdisi), verilmezse çalıştırma anı.
- Her sayısal alan `kaynaklar` içinde dosya, seçim ve üretim zamanıyla izlenir. Sürümlenmiş ve değişmemiş dosyada üretim zamanı son commit zamanıdır, değilse dosya zamanı.
- Red durumunda çıktı JSON'u ve önerilen fiyat dosyası yazılmaz, eskileri silinir; hatalı çıktı Ajan 3'e aktarılmaz.
- Çıktı, zarf ve `runs/ajan2/` izi aynı PR'da commit edilir. Kod ya da veri PR'ı DQ onayı olmadan main'e girmez.

## Devir

- **Onay:** #116'ya Ajan 3 için şunlarla yorum yazılır: çıktı, önerilen fiyat ve zarf yolları, commit hash'i, iz dosyası. Ajan 3 kâr ve doğruluk denetimini yapar, gerekirse `ajan1` ya da `ajan2` hedefli red döner.
- **Red:** Zarf #114'e Ajan 1 için yazılır (bkz. `ajan2-alma`).

## Ajan 3'ten red (`hedef_ajan: ajan2`, İnşa Haftası 2, #143)

Çekirdek, Ajan 3'ün red zarfını `runs/<oturum-id>/tur-<n>-red-ajan3-to-ajan2.json` olarak arşivler ve prompt'taki "Zarf dosyası" satırında bu yolu verir. Ajan 2 aynı komutu bu yolla bir kez daha çalıştırır:

`python3 src/ajan2_analiz.py <her zamanki argümanlar> --red_zarfi <Zarf dosyası>`

1. Zarf okunur: `durum = red`, `hedef_ajan = ajan2`, boş olmayan `gerekce` ve `sorunlu_alanlar` şart. Uymuyorsa betik hiçbir şey yazmadan 1 ile çıkar; zarf elle düzeltilmez, Çekirdek'e hata olarak döner.
2. Önceki turun çıktısı (`--cikti`, `--fiyat`) silinmeden okunur. Ajan 3'ün `fiyat.satir[N]` numarası bu fiyat dosyasına göredir (başlık 1).
3. Analiz baştan yapılır; sayı ya da kaynak hataları (`urunler[i].…`, `iliskiler.…`) yeniden hesapla düzelir.
4. `fiyat.satir[N].onerilen_fiyat_tl` ile işaretlenen ürünlerde (kâr eşiği altı ya da eylemle uyumsuz fiyat):
   - `kampanya_test_et` ve `fiyati_artir` → **ara fiyat** (#186): reddedilen fiyat ile liste fiyatının ortası, iki ondalık, yarım kuruş yukarı. Örnek: liste 1.199 TL, rakip medyanı 799 TL reddedildi → (799 + 1.199) ÷ 2 = 999 TL. Artırmada orta nokta liste fiyatına aşağıdan yaklaşır (ör. 672 reddedildi, liste 559 → 615,50). Eylem aynı kalır, fiyat satırının kaynağı `…; ara_fiyat; reddedilen=799.00` olur. Ara fiyat da reddedilirse yeni orta nokta alınır; reddedilen fiyatlar kaynakta sırayla (`|` ile) taşınır, gerekçede "reddettiği fiyatlar sırayla" ve Ajan 3'ün o ürün için son red nedeni yazar.
   - Ürün başına en fazla `--max_geri_gonderme − 1` ara fiyat denenir (varsayılan `2`, Çekirdek `config` değeriyle aynı → 1 ara fiyat). Hak biterse ya da ara fiyat liste fiyatına 1 kuruştan yakın kalırsa `fiyati_koru` olur, önerilen fiyat liste fiyatıdır; gerekçe denenen fiyatları ve nedeni yazar. Böylece son turda Çekirdek'in üst sınırı dolmadan Ajan 3'e liste fiyatı gider ve döngü sonsuza gitmez.
   - Liste fiyatı da reddedildiyse öneri geri çekilir: eylem `fiyati_koru` kalır, fiyat satırı yazılmaz. Ajan 3 bu ürünü "önerilen fiyat yok" diye karara bağlamaz.
   - Düzeltilen önerinin gerekçesi `[Ajan 3 reddi]` ile başlar; sonraki turda bu işaretli ürünlerin kararı korunur.
5. Zarf yine `onay → ajan3` olur, gerekçesine hangi ürünün nasıl değiştiği eklenir. `runs/ajan2/` izinde `ajan3_reddi` alanı (zarf yolu, MD5, gerekçe, sorunlu alanlar, düzeltmeler, eşlenemeyen alanlar) bulunur.

Ajan 2 maliyeti görmez ve fiyatı maliyetin üstüne kendisi çıkarmaz; liste fiyatını aşan bir öneri yapmaz. Geri gönderme Çekirdek'in `max_geri_gonderme` değeriyle sınırlıdır (varsayılan 2): kampanya → ara fiyat → koru sırası bu sınırda biter. Liste fiyatı da reddedilirse öneri geri çekilir. Sınır bir ürün için sayılır; aynı koşuda farklı ürünler sırayla reddedilirse Çekirdek'in toplam sınırı önce dolabilir.

## Örnek dosyalar (sentetik)

| Durum | Komut | Dosyalar |
|---|---|---|
| Onay | `python src/ajan2_analiz.py --girdi data/ornek-ajan1.csv --referans 2026-11-29T18:00:00+03:00 --cikti data/ajan2-cikti-ornek.json --zarf data/ajan2-zarf-ornek.json --fiyat data/ajan2-onerilen-fiyat-ornek.csv` | `data/ajan2-cikti-ornek.json`, `data/ajan2-zarf-ornek.json`, `data/ajan2-onerilen-fiyat-ornek.csv` |
| Red (72 saat aşıldı) | `python src/ajan2_analiz.py --girdi data/ornek-ajan1.csv --referans 2026-12-01T12:00:00+03:00 --cikti data/ajan2-cikti-red-ornek.json --zarf data/ajan2-zarf-red-ornek.json --fiyat data/ajan2-onerilen-fiyat-red-ornek.csv` | `data/ajan2-zarf-red-ornek.json` |

Onay örneğindeki sayılar ve kaynaklar `data/ornek-ajan2.json` ile birebir aynıdır; yalnız `oneri.gerekce` metni farklıdır (`tests/test_ajan2_analiz.py`).

## Kanıt yorumu (Issue #115)

Merge'den sonra yazılır:

`Üretim: ajan2-{alma,isleme,teslim} skill'leri ile, <araç>, prompt özeti: … · PR #<no> · commit <hash> · dosyalar: … · iz: runs/ajan2/<dosya>`

## Nasıl çalıştırılır

Ajana: "ajan2-teslim skill'ini kullanarak analiz sonucunu Ajan 3'e teslim et ve kanıt yorumunu hazırla."
Test: `python3 -m unittest discover -s tests -p 'test_ajan2_analiz.py'`

## Üretim kaydı

27 Kasım 2026: Eski `ajan2-analiz` skill'inin 6. adımından, #115 için Claude (Claude Code) ile yazıldı; Tuğba Tuana Kaygısız'ın incelemesine sunuldu.
28 Kasım 2026: Önerilen fiyat dosyası (`--fiyat`) #120'deki karardan sonra Claude (Claude Code) ile eklendi; Tuğba Tuana Kaygısız'ın incelemesine sunuldu.
5 Aralık 2026: Ajan 3'ten red (`--red_zarfi`) #143 için Claude (Claude Code) ile eklendi; Tuğba Tuana Kaygısız'ın incelemesine sunuldu.
25 Aralık 2026: Red sonrası ara fiyat (#186, `--max_geri_gonderme`) Claude (Claude Code) ile eklendi; Tuğba Tuana Kaygısız'ın incelemesine sunuldu.
