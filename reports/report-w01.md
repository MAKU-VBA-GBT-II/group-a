# Sprint Raporu — Hafta 01 (26.11–03.12.2026)

**Şirket:** Sepetix Analitik (Grup A) · **PM:** Ali Haydar Polat · **Görev:** Çok Ajanlı Şirket Programı — İnşa Haftası 1 (Duyuru-11; son tarih 3 Aralık 2026 Perşembe 13:00)

> Not: Hafta numarası Duyuru-11'deki "İnşa Haftası 1" ifadesinden alındı; önceki raporların (w03–w05) sayımıyla ilişkisi kayıt yok.

## Planlanan
| Issue | Başlık | Atanan | Son tarih |
|---|---|---|---|
| #112 | İnşa Haftası 1 · Ortak mesaj sözleşmesi ve örnek ara dosyalar | @tugbatuanakaygisiz-web, @plt0051ct-rgb, @semadogaan, @hilalelcin-stack | 29 Kasım 2026 Pazar akşamı (hedef) |
| #113 | İnşa Haftası 1 · Çekirdek ve Arayüz (ACP) | @plt0051ct-rgb, @ebruturk | 3 Aralık 2026 13:00 |
| #114 | İnşa Haftası 1 · Ajan 1 — Toplama | @hilalelcin-stack | 3 Aralık 2026 13:00 |
| #115 | İnşa Haftası 1 · Ajan 2 — Analiz | @tugbatuanakaygisiz-web | 3 Aralık 2026 13:00 |
| #116 | İnşa Haftası 1 · Ajan 3 — Denetim | @semadogaan | 3 Aralık 2026 13:00 |
| #133 | İnşa Haftası 1 teslim (@eofdred etiketli) | @plt0051ct-rgb | 3 Aralık 2026 13:00 |

## Yapılan
| Issue | Kanıt (commit / dosya) | Durum |
|---|---|---|
| #112 | `docs/mesaj-bicimi.md`, `data/ornek-ajan1.csv`, `data/ornek-ajan2.json` — PR #117 (`f4df135`, `6564f03`), #125; Issue kapalı (28 Kasım) | Tamamlandı |
| #113 | `src/acp_cekirdek.py`, `config.example.json`, `docs/acp-cekirdek.md`, `runs/insa1-claude-demo-onay.jsonl`, `runs/insa1-claude-demo-red.jsonl` — PR #118 (`7e1e1bc`, merge `8e05c63`). Eksik: Ebru Türk'ün bağımsız tekrarı Windows'ta başarısız (`FAILED (errors=20)`), gerçek Claude denemesi yapılamadı; taslak PR #121 açık | Kısmen |
| #114 | `skills/ajan1-{alma,isleme,teslim,kaynak-ekleme}/SKILL.md`, `src/ajan1/`, `data/ajan1-cikti.csv` (483 satır + başlık; 2 Aralık toplamasında MD5 `396697c0…`, #114 yorumuyla aynı), `runs/ajan1/` — PR #126 (`6a60e15`, merge `01f5cd7`); sonrasında #123, #129, #132, #134 (`ab6ae60`), #136 (`f964f7b`, 2 Aralık verisi), #138 (`aa89ed5`, 2 Aralık test seti 43/43; merge `d87ef03`) | Tamamlandı |
| #115 | `src/ajan2_analiz.py`, `skills/ajan2-{alma,isleme,teslim}/SKILL.md`, `data/ajan2-cikti.json`, `data/ajan2-onerilen-fiyat.csv`, red kaydı `runs/ajan2/20261127-222206-red.json` — PR #119 (`92bb8c6`, merge `e5d11bd`), #122, #124, #127 (`d8016b7`), #130; 2 Aralık verisiyle yeniden çalıştırma ve canlı fiyat kontrolü PR #137 (`b619e12`; merge `93fd135`), iz `runs/ajan2/20261202-210150-onay.json`, `data/ajan3-canli-kontrol.csv` | Tamamlandı |
| #116 | `src/ajan3_denetim.py`, `skills/ajan3-{alma,isleme,teslim}/SKILL.md`, onay/red/beklemede örnekleri `data/ajan3-*-ornek.json`, gerçek veri çıktısı `data/ajan3-nihai-rapor.json`, `runs/ajan3/` — PR #120 (merge `13e1ab1`), #128 (`2e7b594`), 2 Aralık yeniden çalıştırma PR #139 (`63b7a9b`, `049a540`; merge `6b5b88b`), iz `runs/ajan3/20261202-211552-onay.json` | Tamamlandı |
| #133 | Teslim Issue'su açık; kontrol listesinde bir madde açık (Ebru'nun bağımsız ACP tekrarı) — Issue gövdesi, #113 | Kısmen |

## Devir teslim zinciri
- Ortak sözleşme → ajanlar: #112'de Sema'nın DQ onayı (PR #117, `6564f03`); fiyat girdisi biçimi ve maliyet tazelik sınırı için "açık not" yazılı.
- Ajan 1 → Ajan 2: Ajan 2 gerçek `data/ajan1-cikti.csv` ile çalıştı (#127, `d8016b7`, `4e918ba`); 2 Aralık verisiyle yeniden çalıştı (#137, `b619e12`); #114'te Tuğba'nın Ajan 2 onayı (`6a60e15` üzerinden) belirtilmiş.
- Ajan 2 → Ajan 3: Ajan 3 gerçek veriyle onay zarfı üretti (#128, `6bbd1a7`, iz `runs/ajan3/20261129-184739-onay.json`); 2 Aralık verisiyle yeniden onay (5 ürün, #139, iz `runs/ajan3/20261202-211552-onay.json`, #116 yorumu); maliyet sentetiktir (`sentetik_test`) ve raporda belirtiliyor (#116).
- Çekirdek ↔ Ajan 1: bu hafta otomatik çağrı yok; Ajan 1 `python -m src.ajan1.teslim` ile elle çalıştırılıp çıktı dosya olarak Çekirdeğe veriliyor (#113, PM kararı); birleştirme 2. haftaya bırakıldı.
- PR incelemeleri: #117, #118 (`21d3c2e`), #119, #126 için Sema/Tuğba onayı Issue yorumlarında kayıtlı. #137 için Sema DQ onayı (#115 yorumu), #139 için Hilal ve Tuana onayı (#116 yorumu) kayıtlı. #124, #127–#130, #132, #134, #136, #138 için ayrı DQ onay kaydı bu rapor için doğrulanmadı: kayıt yok.

## Tıkanan / riskler
- #113 / #133: Ebru Türk'ün bağımsız ACP doğrulaması Windows'ta çalışmadı (`select.select` Windows pipe'ı); Claude aboneliği ve Node.js yok. macOS/Linux ve oturum açmış hesap gerekiyor; PR #121 taslak olarak açık.
- Çekirdek Windows'ta çalışmıyor (Hilal ve Tuğba Windows kullanıyor); zincir denemeleri Ali'nin bilgisayarında yapılacak, Windows desteği Hafta 2 işi (#113).
- Ajan 1 verisi 72 saat geçerli ve 2 Aralık 00:52'de dolmuştu (#133, #114); Ajan 1 yeniden topladı (#136), Ajan 2 (#137) ve Ajan 3 (#139) bu veriyle yeniden çalıştı; yeni verinin 72 saati 5 Aralık 19:02'de doluyor (#114, #115, #116).
- Ajan 3 maliyet verisi sentetik (`data/ajan3-maliyet-gercek-urunler.csv`); Masa Lambası ürünü `veri_topla` durumunda (#116, #128).
- Ajan 1 eşleştirme doğruluğu: 29 Kasım geliştirme setinde 352/364 (iyimser), 2 Aralık görülmemiş test setinde 43/43 (#114, #134, #138).
- Ajan 1 için `zaman_asimi_saniye` ≥ 600 ayarı Çekirdeğe Hafta 2'de eklenecek (#113).
- Açık Issue'lar: #113, #114, #115, #116 (kanıt yorumları var, kapatılmamış), #133, #109 (`Yeni görev: öneri ve roller`, atanan kayıt yok).
- Cevapsız @mention: kayıt yok (bu raporda tüm yorum akışı satır satır doğrulanmadı).

## Kim ne yaptı
Commit sayıları: `git log origin/main --since=2026-11-26 --no-merges` (yazar adına göre; merge commit'ler hariç).

| Üye | Rol | Commit | Kapattığı Issue |
|---|---|---|---|
| Ali Haydar Polat (`plt0051ct-rgb`) | PM · Çekirdek ve Arayüz (#113) | 5 (3 "Ali Haydar Polat" + 2 "plt0051ct-rgb") | kayıt yok |
| Ebru Türk (`ebruturk`) | Çekirdek ve Arayüz (#113) | 0 (main'de); taslak PR #121 açık | kayıt yok |
| Hilal Elçin Şahin (`hilalelcin-stack`) | Ajan 1 (#114) | 42 (41 "Hilal Elçin" + 1 "Hilal Elçin Şahin") | kayıt yok |
| Tuğba Tuana Kaygısız (`tugbatuanakaygisiz-web`) | Ajan 2 (#115) | 7 ("Tuana"); ayrıca 9 commit "Claude" adıyla (üyeye atfı kayıt yok) | #101 (29 Kasım'da kapandı) |
| Sema Nur Doğan (`semadogaan`) | Ajan 3 (#116) | 77 ("Sema") | kayıt yok |

## Gelecek hafta
- İnşa Haftası 2 (son tarih 10 Aralık 2026 Perşembe 13:00, Duyuru-11 takvimi): üç ajanın Çekirdek üzerinden uçtan uca bağlanması, denetçi geri gönderme döngüsü, ilerleme ve izin ekranı.
- Çekirdek: ajan başına `zaman_asimi_saniye` ayarı, Windows desteği, `runs/ajan1/` ile Çekirdek kaydının birleştirilmesi (#113).
- Ajan 1: TL/ml karşılaştırması, Bauhaus kaynağı (#114).
- Ebru'nun gerçek ret/onay denemesi macOS/Linux'ta tamamlanana kadar #113 maddesi açık.

<!-- pm-rapor:otomatik -->
_Bu taslak pm-rapor skill'i ile otomatik derlendi; PM tarafından gözden geçirilip merge edilir._
