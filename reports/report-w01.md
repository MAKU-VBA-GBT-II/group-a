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
| #114 | `skills/ajan1-{alma,isleme,teslim,kaynak-ekleme}/SKILL.md`, `src/ajan1/`, `data/ajan1-cikti.csv` (483 satır + başlık, MD5 `728c538d…9f` Issue yorumuyla eşleşiyor), `runs/ajan1/` — PR #126 (`6a60e15`, merge `01f5cd7`); sonrasında #123, #129, #132, #134 (`ab6ae60`), #136 (`f964f7b`, 2 Aralık verisi, merge 2 Aralık) | Tamamlandı |
| #115 | `src/ajan2_analiz.py`, `skills/ajan2-{alma,isleme,teslim}/SKILL.md`, `data/ajan2-cikti.json`, `data/ajan2-onerilen-fiyat.csv`, red kaydı `runs/ajan2/20261127-222206-red.json` — PR #119 (`92bb8c6`, merge `e5d11bd`), #122, #124, #127 (`d8016b7`), #130; 2 Aralık verisiyle yeniden çalıştırma PR #137 açık (merge edilmedi) | Tamamlandı |
| #116 | `src/ajan3_denetim.py`, `skills/ajan3-{alma,isleme,teslim}/SKILL.md`, onay/red/beklemede örnekleri `data/ajan3-*-ornek.json`, gerçek veri çıktısı `data/ajan3-nihai-rapor.json`, `runs/ajan3/` — PR #120 (merge `13e1ab1`), #128 (`2e7b594`) | Tamamlandı |
| #133 | Teslim Issue'su açık; kontrol listesinde bir madde açık (Ebru'nun bağımsız ACP tekrarı) — Issue gövdesi, #113 | Kısmen |

## Devir teslim zinciri
- Ortak sözleşme → ajanlar: #112'de Sema'nın DQ onayı (PR #117, `6564f03`); fiyat girdisi biçimi ve maliyet tazelik sınırı için "açık not" yazılı.
- Ajan 1 → Ajan 2: Ajan 2 gerçek `data/ajan1-cikti.csv` ile çalıştı (#127, `d8016b7`, `4e918ba`); #114'te Tuğba'nın Ajan 2 onayı (`6a60e15` üzerinden) belirtilmiş.
- Ajan 2 → Ajan 3: Ajan 3 gerçek veriyle onay zarfı üretti (#128, `6bbd1a7`, iz `runs/ajan3/20261129-184739-onay.json`); maliyet sentetiktir (`sentetik_test`) ve raporda belirtiliyor (#116).
- Çekirdek ↔ Ajan 1: bu hafta otomatik çağrı yok; Ajan 1 `python -m src.ajan1.teslim` ile elle çalıştırılıp çıktı dosya olarak Çekirdeğe veriliyor (#113, PM kararı); birleştirme 2. haftaya bırakıldı.
- PR incelemeleri: #117, #118 (`21d3c2e`), #119, #126 için Sema/Tuğba onayı Issue yorumlarında kayıtlı. #124, #127–#130, #132, #134 için ayrı DQ onay kaydı bu rapor için doğrulanmadı: kayıt yok.

## Tıkanan / riskler
- #113 / #133: Ebru Türk'ün bağımsız ACP doğrulaması Windows'ta çalışmadı (`select.select` Windows pipe'ı); Claude aboneliği ve Node.js yok. macOS/Linux ve oturum açmış hesap gerekiyor; PR #121 taslak olarak açık.
- Çekirdek Windows'ta çalışmıyor (Hilal ve Tuğba Windows kullanıyor); zincir denemeleri Ali'nin bilgisayarında yapılacak, Windows desteği Hafta 2 işi (#113).
- Ajan 1 verisi 72 saat geçerli ve 2 Aralık 00:52'de doldu (#133, #114); Ajan 1 2 Aralık verisiyle yeniden toplandı (PR #136 merge edildi); Ajan 2 yeniden çalıştırması PR #137'de açık, Ajan 3 yeniden çalıştırma kaydı yok.
- Ajan 3 maliyet verisi sentetik (`data/ajan3-maliyet-gercek-urunler.csv`); Masa Lambası ürünü `veri_topla` durumunda (#116, #128).
- Ajan 1 eşleştirme doğruluğu iyimser sayıdır; test seti 2 Aralık'ta (#133, #134).
- Ajan 1 için `zaman_asimi_saniye` ≥ 600 ayarı Çekirdeğe Hafta 2'de eklenecek (#113).
- Açık Issue'lar: #113, #114, #115, #116 (kanıt yorumları var, kapatılmamış), #133, #109 (`Yeni görev: öneri ve roller`, atanan kayıt yok).
- Cevapsız @mention: kayıt yok (bu raporda tüm yorum akışı satır satır doğrulanmadı).

## Kim ne yaptı
Commit sayıları: `git log origin/main --since=2026-11-26 --no-merges` (yazar adına göre; merge commit'ler hariç).

| Üye | Rol | Commit | Kapattığı Issue |
|---|---|---|---|
| Ali Haydar Polat (`plt0051ct-rgb`) | PM · Çekirdek ve Arayüz (#113) | 5 (3 "Ali Haydar Polat" + 2 "plt0051ct-rgb") | kayıt yok |
| Ebru Türk (`ebruturk`) | Çekirdek ve Arayüz (#113) | 0 (main'de); taslak PR #121 açık | kayıt yok |
| Hilal Elçin Şahin (`hilalelcin-stack`) | Ajan 1 (#114) | 40 ("Hilal Elçin") | kayıt yok |
| Tuğba Tuana Kaygısız (`tugbatuanakaygisiz-web`) | Ajan 2 (#115) | 7 ("Tuana"); ayrıca 8 commit "Claude" adıyla (üyeye atfı kayıt yok) | #101 (29 Kasım'da kapandı) |
| Sema Nur Doğan (`semadogaan`) | Ajan 3 (#116) | 70 ("Sema") | kayıt yok |

## Gelecek hafta
- İnşa Haftası 2 (son tarih 10 Aralık 2026 Perşembe 13:00, Duyuru-11 takvimi): üç ajanın Çekirdek üzerinden uçtan uca bağlanması, denetçi geri gönderme döngüsü, ilerleme ve izin ekranı.
- Çekirdek: ajan başına `zaman_asimi_saniye` ayarı, Windows desteği, `runs/ajan1/` ile Çekirdek kaydının birleştirilmesi (#113).
- Ajan 1: TL/ml karşılaştırması, Bauhaus kaynağı (#114).
- Ebru'nun gerçek ret/onay denemesi macOS/Linux'ta tamamlanana kadar #113 maddesi açık.

<!-- pm-rapor:otomatik -->
_Bu taslak pm-rapor skill'i ile otomatik derlendi; PM tarafından gözden geçirilip merge edilir._
