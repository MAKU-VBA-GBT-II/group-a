# Sprint Raporu — Hafta 02 (04.12–10.12.2026)

**Şirket:** Sepetix Analitik (Grup A) · **PM:** Ali Haydar Polat · **Görev:** Çok Ajanlı Şirket Programı — İnşa Haftası 2 (Duyuru-12; son tarih 10 Aralık 2026 Perşembe 13:00)

> Not: Hafta numarası Duyuru-12'deki "İnşa Haftası 2" ifadesinden alındı (w01 raporundaki Duyuru-11 → w01 eşlemesi gibi). Duyuru-13 (Yan Görev 5) son tarih içermediği için esas alınmadı. Rapor 9 Aralık 2026 akşamı, `main` · `2976550` durumuyla yenilendi; 10 Aralık'a kadarki gelişmeler yansımadı.

## Planlanan
| Issue | Başlık | Atanan | Son tarih |
|---|---|---|---|
| #141 | İnşa Haftası 2 · Çekirdek ve Arayüz (Zincir, Geri Gönderme ve Arayüz) | @plt0051ct-rgb, @ebruturk | 10 Aralık 2026 13:00 |
| #142 | İnşa Haftası 2 · Ajan 1 — ACP Zinciri ve Red Geri Toplama | @hilalelcin-stack | 10 Aralık 2026 13:00 |
| #143 | İnşa Haftası 2 · Ajan 2 — Gerçek Akış ve Red Zarfı Entegrasyonu | @tugbatuanakaygisiz-web | 10 Aralık 2026 13:00 |
| #144 | İnşa Haftası 2 · Ajan 3 — Denetim ve Son Rapor Entegrasyonu | @semadogaan | 10 Aralık 2026 13:00 |
| #145 | İnşa Haftası 2 teslim | @plt0051ct-rgb | 10 Aralık 2026 13:00 |

Hafta içinde açılan `bug` Issue'ları (planlanmamış): #155 (Çekirdek ve Web Arayüzü kilitlenmesi), #158 (Windows'ta `→` çökmesi); ikisi de atanansız ve 6 Aralık'ta kapandı.

## Yapılan
| Issue | Kanıt (commit / dosya) | Durum |
|---|---|---|
| #141 | `src/acp_cekirdek.py`, `src/acp_zincir.py`, `src/acp_web.py`, `docs/cagri-sozlesmesi.md`, `config.example.json` — PR #146 (`69d8dce`), #152, #153, #159 (`6cc4794`), #161 (`ffed9fe`); 2 gerçek Claude ACP oturumu `runs/20261207-174045-zincir/` (geri gönderme 1, onay) ve `runs/20261207-175111-zincir/` (geri gönderme 0, onay) — PR #162 (`ffd754f`). Issue 6 Aralık'ta kapandı; son kanıt özeti (`93138fe`) sonradan yazıldı | Tamamlandı |
| #142 | `src/ajan1/`, `skills/ajan1-*/SKILL.md`; red geri toplama PR #150 (`ae63fd7`), güvenilirlik PR #154 (`211292b`); `runs/ajan1/2026-12-07T20-41-44+03-00.json` ve `…-red-yanit.json`; `data/ajan1-cikti.csv` (487 satır + başlık, MD5 `d5cc595e…`, doğrulandı). PR #164 (ton eşitleyici kremler, `ca5f751`; merge `2976550`, 9 Aralık) merge edildi; #142 kendi durum özetinde tüm maddeler işaretli, Issue açık | Tamamlandı |
| #143 | `src/ajan2_analiz.py`, `skills/ajan2-*/SKILL.md`, `data/ajan2-cikti.json`, `data/ajan2-onerilen-fiyat.csv`; PR #149 (`fe9efe6`), #156 (`807eda8`), #163 (`4b3eb6b`); izler `runs/ajan2/20261207-204121-red.json`, `…204417-onay.json`, `…205139-onay.json`. Eksik: Ajan 3 → Ajan 2 reddi gerçek ACP koşusunda yok, yalnız testle kanıtlı (#143 yorumu) | Kısmen |
| #144 | `src/ajan3_denetim.py`, `skills/ajan3-*/SKILL.md`, `data/ajan3-nihai-rapor.json`, `data/ajan3-canli-kontrol.csv`; PR #151 (`6ea1003`, `5b9810f`), #160 (`ce146bc`); izler `runs/ajan3/20261207-204747-onay.json`, `…205159-onay.json` | Tamamlandı |
| #145 | Teslim Issue'su açık; kontrol listesinde 7 maddenin 6'sı işaretli, son madde (hoca etiketi `@eofdred`) açık — Issue gövdesi. Etiket, PR #164 netleşince eklenecek diye not düşülmüş; PR #164 sonradan merge edildi, etiket kaydı yok | Kısmen |
| #155, #158 | `bug` Issue'ları kapalı: #155 → PR #152 (`c5ec6ff`, `Closes #155`); #158 → PR #156, #159, #160 (`cc7dd6b`, `6cc4794`, `ce146bc`) | Tamamlandı |

Doğrulama (#145 ve #141 yorumuna göre): `python3 -m unittest discover -s tests` → 193/193 OK (`main` · `93138fe`). Bu rapor için testler yeniden koşulmadı.

## Devir teslim zinciri
- Ajan 1 → Ajan 2: Ajan 2 gerçek `data/ajan1-cikti.csv` ile çalıştı; ilk turda 2 Aralık tablosunu "72 saatten eski" diye `red → ajan1` zarfıyla geri gönderdi (`runs/ajan2/20261207-204121-red.json`), Çekirdek Ajan 1'i `--red` ile yeniden çağırdı, ikinci turda Ajan 2 onayladı (#143, #162).
- Ajan 2 → Ajan 3: Ajan 3 MD5, 72 saat ve kaynak kontrollerini geçip onayladı; 9/9 kontrol, 5 üründe 3'er canlı sayfa (#144, `runs/ajan3/20261207-204747-onay.json`). Masa Lambası `veri_topla` olduğu için karara bağlanmadı (#143, #144).
- Ajan 3 → Ajan 2 (`hedef_ajan: ajan2`): canlı ACP koşusu yok. Kod ve testler var (#149, #156); Sema'nın canlı koşu önerisi #143 altında yorum olarak duruyor, uygulandığına dair kayıt yok.
- PR incelemeleri (#145 kontrol listesine göre): #146 Hilal; #148 Hilal; #149–#151 Ali; #152 Sema; #153 Ali; #154 Sema, Tuana, Ali; #156 Ali; #159 Ebru, Hilal; #160 Sema, Hilal; #161 Sema, Hilal; #162 Hilal, Sema, Tuana; #163 Sema, Hilal. #164 için Tuana (9 Aralık 08:28Z) ve Ali (9 Aralık 17:59Z) onayı, merge aynı gün. Listedeki incelemeler #145 gövdesinden alındı; PR yorumları bu rapor için ayrıca doğrulanmadı.

## Tıkanan / riskler
- PR #164 merge edildi (9 Aralık); #142, #143, #144 ve #145 Issue'ları hâlâ açık (kapanış/kanıt yorumu bekliyor).
- #145 kontrol listesinin son maddesi (teslim Issue'sunda `@eofdred` etiketi) tamamlanmadı; teslim anı 10 Aralık 13:00 (rapor anında yaklaşık 16 saat kaldı).
- Ajan 3 → Ajan 2 reddi gerçek ACP üzerinde kanıtlı değil (#143); Duyuru-12 kontrol listesindeki zorunlu kanıtlar (başarılı koşu + geri göndermeli koşu) ise #162 ile sağlandı.
- Kozmetikte TL/ml karşılaştırması yapılmadı; Şampuan miktar farkı (264/249 ml) fiyatla karşılaştırılıyor, sonraki haftaya bırakıldı (#143 yorumu).
- Ajan 3 maliyeti sentetik; Masa Lambası kararsız (`veri_topla`) (#143, #144).
- Ajan 1 verisi 7 Aralık 20:41–20:43'te toplandı (#143); 72 saat sınırı yaklaşık 10 Aralık 20:41'de doluyor, yani teslim saatinden (13:00) sonra. Canlı kontrol öncesi tazelik yeniden bakılmalı.
- Cevapsız @mention: kayıt yok (yorum akışı satır satır doğrulanmadı).

## Kim ne yaptı
Commit sayıları: `git log origin/main --since=2026-12-04 --no-merges` (yazar adına göre; merge commit'ler hariç).

| Üye | Rol | Commit | Kapattığı Issue |
|---|---|---|---|
| Ali Haydar Polat (`plt0051ct-rgb`) | PM · Çekirdek ve Arayüz (#141) | 7 (6 "plt0051ct-rgb" + 1 "Ali Haydar Polat") | kayıt yok |
| Ebru Türk (`ebruturk`) | Çekirdek ve Arayüz (#141) | 2 (1 "Ebru Türk" + 1 "ebruturk") | kayıt yok |
| Hilal Elçin Şahin (`hilalelcin-stack`) | Ajan 1 (#142) | 5 ("Hilal Elçin"; PR #164 dahil) | kayıt yok |
| Tuğba Tuana Kaygısız (`tugbatuanakaygisiz-web`) | Ajan 2 (#143) | 6 ("Tuana") | kayıt yok |
| Sema Nur Doğan (`semadogaan`) | Ajan 3 (#144) | 3 ("Sema") | kayıt yok |

Kapanan Issue'lar (#133, #141, #155, #158): kapatanı gösteren kayıt Issue verisinde yok; #133 Ali'ye, #141 Ali ve Ebru'ya atanmıştı.

## Gelecek hafta
- İnşa Haftası 3 (Final), son tarih 17 Aralık 2026 Perşembe 13:00 (Duyuru-12 takvimi): en az 2 farklı Zed ACP arka planıyla test, tek komutla kurulum, `final` release ve canlı demo.
- Ajan 2 / Ajan 3: kozmetikte ortak TL/ml kuralı, ürün boyutlarını tanımlara yazma, `docs/mesaj-bicimi.md` güncellemesi (#143).
- Ajan 3 → Ajan 2 reddinin gerçek ACP koşusuyla kanıtlanması (#143, Sema'nın önerisi).
- #142–#145 Issue'larının kapanış/kanıt yorumları ve #145'e son yorum (`@eofdred` etiketi).
- Yan Görev 5: Speak & Switch, 3 hafta boyunca her Perşembe (Duyuru-13).

<!-- pm-rapor:otomatik -->
_Bu taslak pm-rapor skill'i ile otomatik derlendi; PM tarafından gözden geçirilip merge edilir._
