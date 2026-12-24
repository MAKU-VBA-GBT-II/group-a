# Test Kaydı — Veri Kalitesi

Her test çalıştırması bu dosyaya bir satır olarak eklenir (bkz. `skills/dq-test/SKILL.md`, adım B4).

| Tarih | Test edilen dosya | Veri commit'i | Komut | Geçti | Kaldı | Not |
|---|---|---|---|---|---|---|
| 2026-10-17 | `data/siparisler.csv` | `fa3b368` | `python src/dq_test.py` | 8 | 0 | İlk çalıştırma; BE verisi (#13) şemaya tam uyuyor. Ayrıntılar `tests/test-cases.md`. |
| 2026-10-18 | `data/siparisler.csv` | `fa3b368` | `python src/dq_test.py` | 8 | 0 | PR #24 (G1-gorsel) birleştikten sonra `main` (`7278b05`) üzerinde DQ kontrolü; grafiklerdeki kategori payları ve en yüksek hafta `docs/analiz-g1.md` ile uyuşuyor (#15). |
| 2026-10-21 | `data/siparisler.csv` | `fa3b368` | `python src/dq_test.py` | 8 | 1 | Hafta 4 test turu, `main` (`ec7db3c`) üzerinde. TC-01…TC-08 geçti; yeni eklenen TC-09 (para alanları 2 ondalık) kaldı: 128 satır → bug #27 (@hilalelcin-stack). Grafik–analiz kontrolünde 2 hata: #28 (ortalama M4 ile uyuşmuyor), #29 (tarih biçimi) → @semadogaan. Analiz (M1–M5) nihai veriyle yeniden hesaplandı, `docs/analiz-g1.md` ile birebir tutarlı (#14). |
| 2026-10-22 | `data/siparisler.csv` | `1f8beb8` | `python src/dq_test.py` | 9 | 0 | #27 düzeltmesi sonrası yeniden test, `main` (`1aad2be`) üzerinde. TC-09 artık geçiyor (biçim dışı satır = 0). `python src/veri_uret.py` yeniden çalıştırıldı, dosya birebir aynı (tohum 42). Analiz (M1–M5) yeni dosyayla yeniden hesaplandı: 51/51 tablo satırı `docs/analiz-g1.md` ile aynı, değerler değişmedi. |
| 2026-10-22 | `data/siparisler.csv` | `1f8beb8` | Elle kontrol (TC-03) | 1 | 0 | Başlıkta 9 sütun var; adlar ve sıra veri sözlüğüyle birebir aynı: `siparis_id, siparis_tarihi, kategori, urun, adet, birim_fiyat, toplam_tutar, sehir, odeme_tipi`. |
| 2026-10-22 | `data/siparisler.csv` | `1f8beb8` | `python src/dq_test.py` | 12 | 0 | TC-10 (şehir/ödeme değerleri), TC-11 (ürün–kategori eşleşmesi), TC-12 (ardışık id + tarih sırası) eklendi; veri sözlüğündeki bu kurallar önceden test edilmiyordu. Kontrol: bu kurallara aykırı 4 satırlık kirli kopya eski 9 testten geçiyordu, yeni testlerde 3'ü kaldı. TC-05 ve TC-10'a sözlükteki "her kategori / her şehir en az bir kez geçer" güvencesi de eklendi; sonuç değişmedi. |

## Görev 2 — Mini Ürün (Hafta 5–6)

Senaryolar Hafta 5'te `tests/test-cases.md`'ye yazılır; "Gerçekleşen/Geçti" bilgisi orada doldurulmaz. Testler koşuldukça sonuçlar buraya tarihli birer satır olarak eklenir (bkz. #47). Eski satırlar düzenlenmez, düzeltme gerekirse yeni satır eklenir. Simülasyon parametreli olduğu için kullanılan parametre değerleri (ör. gün sayısı, ürün sayısı, tohum) "Not" sütununa yazılır.

| Tarih | Test edilen dosya | Veri commit'i | Komut | Geçti | Kaldı | Not |
|---|---|---|---|---|---|---|
| 2026-11-01 | `data/siparisler-g2.csv` | `f9dfca7` | `python src/dq_test_g2.py --grup A B` | 15 | 0 | Görev 2 ilk test turu (#64), `main` (`fe41763`) üzerinde. G2-TC-01…15 (dosya, sütunlar, satır sayısı, tipler, aralıklar, boş değer, sıra, tarih, kategori/kanal/şehir, ürün–kategori, fiyat, ondalık, formül, kampanya, dağılım) geçti. Parametreler: varsayılan (`gun_sayisi=182, gunluk_siparis=40, hafta_sonu_katsayisi=1.3, kampanya_katsayisi=1.5, kampanya_donemleri=2026-03-09:2026-03-15,2026-05-11:2026-05-17, baslangic_tarihi=2026-01-05, musteri_sayisi=1500, tohum=42`). MD5 `1b7f765e40e9b9897c82566a6442b45f`. |
| 2026-11-01 | `src/simulasyon.py` (geçici klasöre çıktı) | `f9dfca7` | `python src/dq_test_g2.py --grup C` | 5 | 0 | Parametre davranışı, `main` (`fe41763`). G2-TC-16 tekrar üretim: 2 çalıştırma + repo dosyası aynı MD5. G2-TC-17 `gun_sayisi=10` → 424, `gun_sayisi=7` → 304; G2-TC-18 `gun_sayisi=10, gunluk_siparis=10` → 106; G2-TC-19 `hafta_sonu_katsayisi=1.0` → 7.560, `kampanya_katsayisi=1.0` → 7.904, `baslangic_tarihi=2026-03-09, gun_sayisi=14` → 760; G2-TC-20 `tohum=7` → 8.208 satır, farklı MD5, A/B yine geçiyor. Hepsi `docs/veri-sozlugu.md` satır sayısı formülüyle birebir. |
| 2026-11-01 | `src/simulasyon.py` | `f9dfca7` | `python src/dq_test_g2.py --grup D` | 0 | 3 | Hata yönetimi, `main` (`fe41763`; PR #72 henüz merge edilmedi). G2-TC-21: `--gun_sayisi 0`, `-3`, `--gunluk_siparis 0` → `TypeError` (NaT); `--musteri_sayisi 10000` → yanıltıcı `musteri_id` mesajı. G2-TC-22: `--kampanya_donemleri 2026-03-09` → `not enough values to unpack`; `2026-03-15:2026-03-09` → **çıkış 0, kampanyasız dosya**; `--baslangic_tarihi 2026-13-01` → `month must be in 1..12`. G2-TC-21+ (sınır): izinli `--gunluk_siparis 1 --hafta_sonu_katsayisi 0.4` → `Kural 5` hatası. → bug #76, #77 (@tugbatuanakaygisiz-web). PR #72 merge edilince D grubu yeniden koşulacak. |
| 2026-11-01 | `data/siparisler-g2.csv` + `src/simulasyon.py` | `f9dfca7` | `python src/dq_test_g2.py` | 23 | 0 | Yeniden test: PR #72 (hata yönetimi) merge edildikten sonra `main` (`e856395`) üzerinde A–D tüm gruplar. A–B 15/15, C 5/5, D 3/3: geçersiz parametrelerin hepsi Türkçe `ValueError` + çıkış 1 + dosya yok; `--kampanya_donemleri 2026-03-15:2026-03-09` artık reddediliyor; izinli `--gunluk_siparis 1 --hafta_sonu_katsayisi 0.4` dosya yazıyor (`max(1, …)`). Varsayılan MD5 `1b7f765e40e9b9897c82566a6442b45f` değişmedi. Bug #76 ve #77 PR #72 ile kapandı. |
| 2026-11-01 | `visuals/*.png` + `docs/analiz-g2.md` | `f9dfca7` | `python src/fe_gorsel.py` + `python src/dq_analiz_g2.py` + `python src/dq_test_g2.py` | 4 | 0 | Son ürün kontrolü, PR #79 (grafikler) merge sonrası `main` (`ffb363e`). (1) Test koşucusu 23/23. (2) Grafik–analiz tutarlılığı: M3 ortalama 460.523,77 TL / 26 hafta / tepe 2026-05-11, M4 %44,3 · %41,4 · %14,3, M2 1.621,78 / 728,95 TL — grafiklerdeki değerler `docs/analiz-g2.md` ile aynı. (3) Repodaki 3 PNG betik çıktısıyla piksel piksel aynı. (4) Histogram taşma kovası ayrı: son üç kova 19 · 55 · 304, dipnotla tutarlı (PR #79 incelemesi). Başka parametreyle (`--gun_sayisi 30 --tohum 7`) grafik başlığı ve kampanya bandı veriden değişiyor. |
| 2026-11-22 | `src/simulasyon.py` (PR #95, `57adbc3`, geçici klasöre çıktı) | `2159a98` | `python src/dq_test_g2.py --grup D` (G2-TC-25 ve 25+ eklenmiş koşucuyla) | 4 | 1 | **Görev 3, PR #95 DQ incelemesi (Hilal).** Semanın kodu üzerinde: G2-TC-21, 22, 21+ ve 25 (6 geçersiz `urun_agirliklari` girdisi: 3 değer, `a`, `-1`, `nan`, `inf`, hepsi 0 → çıkış 1, dosya yok) geçti. **G2-TC-25+ kaldı:** `--urun_agirliklari=1e308,…` (25 × `1e308`, izinli) → toplam taşıyor, çıkış 1, numpy'nin İngilizce `Probabilities do not sum to 1` hatası. Düzeltme PR #95'e eklendi (`963ccbf`). |
| 2026-11-22 | `data/siparisler-g2.csv` + `src/simulasyon.py` (PR #95 + DQ düzeltmesi, `06ea734`) | `2159a98` | `python src/dq_test_g2.py` | 27 | 0 | Yeniden test, A–D tüm gruplar. Varsayılan veri değişmedi (MD5 `1b7f765e…`, 8.208 satır). Yeni: G2-TC-23 ağırlıklı (`1,1,2,0.5,1,4,3,4,1,1,1,3,2,3,1,4,4,1,3,3,2,2,1,3,1`) → 8.208 satır, MD5 farklı, 25 ürün payı `w_i / 53`'ün ±1,5 puan içinde, G2-TC-02…14 geçti · G2-TC-24 boş → MD5 repo ile aynı, ağırlık × 2 → aynı MD5 (normalize) · G2-TC-25 6/6 · G2-TC-25+ 25 × `1e308` → çıkış 0; 1. ürüne 0 → Kablosuz Kulaklık dosyada yok. Parametreler: varsayılanlar (`gun_sayisi=182` … `tohum=42`), ayrıca senaryodaki `urun_agirliklari`. |
| 2026-11-24 | `data/siparisler-g2.csv` + `data/siparisler-web.csv` + `src/simulasyon.py` (PR #102, geçici klasöre çıktı) | `c04a71c` | `python src/dq_test_g2.py` | 36 | 0 | **Görev 3, yeni parametreler (Sema).** `main` (`c04a71c`) üzerinde A–D tüm gruplar. Varsayılan veri değişmedi (MD5 `1b7f765e40e9b9897c82566a6442b45f`, 8.208 satır). Yeni: G2-TC-26 örnek liste / `--fiyat_sapmasi 0.05` → varsayılan MD5 · G2-TC-27 web listesi → 8.208 satır, 25 ürün, 5 kategori, `birim_fiyat` 170,12–15.743,03, 2 çalıştırma + repo `siparisler-web.csv` MD5 `628b4351…` · G2-TC-28 3 ürünlük liste → 95,00–315,00 · G2-TC-29 sapma 0 / 0,1 / 0,5 → aralık dışı 0 · G2-TC-30 ürün başına sapma (U1 100,00 · U2 100,18–299,83 · U3 270,01–330,00) · G2-TC-31 liste × `urun_agirliklari` (25 değer → hata, `0,0,1` → yalnızca U3) · G2-TC-32 BOM/sütun sırası/Türkçe karakter, ilk ürün dosyadaki ilk satır · G2-TC-33 14 bozuk liste ve G2-TC-34 3 bozuk sapma → hepsi çıkış 1, dosya yok, Türkçe `ValueError`. Parametreler: varsayılanlar (`gun_sayisi=182` … `tohum=42`), ayrıca senaryodaki `urun_listesi` / `fiyat_sapmasi` / `urun_agirliklari`. |
| 2026-11-25 | `data/siparisler-g2.csv` + `data/siparisler-web.csv` + `src/simulasyon.py` (PR #107, geçici klasöre çıktı) | `fe02042` | `python src/dq_test_g2.py` | 36 | 0 | **PR #107 denetimi (Sema, Ajan 3).** Varsayılan MD5 `1b7f765e40e9b9897c82566a6442b45f` değişmedi; PR yalnız `docs/` ve `data/web-fiyat-taramasi.csv` değiştiriyor. Site kontrolü (önceki commit'lerde): IKEA Masa Lambaları 94 ürün, n 52, medyan 1.699 TL; MediaMarkt ham HTML'de fiyat var, `?page=2` 12 farklı ürün; D&R ve Migros sözleşme maddeleri doğrulandı; IKEA Battaniyeler 65 ürün, kartlarda "battaniye" geçen yok. `fe02042`: IKEA Battaniye'den çıkarıldı, Issue #109 işaretlendi. Migros tarayıcı testi tekrarlanmadı. Claude ile yapıldı. |

## İnşa Haftası 3 — Temiz klasör provası (Duyuru-14 §3.2)

Çekirdeği yazmayan üye, repoyu yeni bir klasöre klonlayıp yalnız `README.md` adımlarıyla kurulumu ve gerçek bir uçtan uca koşuyu denedi.

| Alan | Değer |
|---|---|
| Tarih | 12 Aralık 2026, 19:24–19:39 (zincir 15 dakika) |
| Deneyen | Hilal Elçin Şahin (Ajan 1; Çekirdeği yazmadı) |
| İşletim sistemi | Windows (PowerShell 5.1) |
| Python / Node.js | Python 3.14.0 / Node.js v24.15.0 |
| Denenen sürüm | PR #168 dalı `fix/insa3-tuana-notlari` (`c496362`), temiz klasöre `git clone` |
| Kurulum | `python baslat.py --sadece-kur` **başarılı**: `.venv`, `requirements.txt`, Playwright Chromium; node, npx ve `claude` aracı bulundu |
| ACP aracı | `claude` (`npx -y @agentclientprotocol/claude-agent-acp`) |
| Koşu | `python baslat.py` → web arayüzü, oturum `runs/20261212-162405-zincir/` (prova klasöründe; repoya konmadı) |
| Sonuç | Zincir uçtan uca çalıştı; durum `red_ust_sinir`, geri gönderme 2/2 |

**Akış:** Ajan 1 ilk turda bayat 7 Aralık tablosunu devretti → Ajan 2 72 saat kuralıyla `red → ajan1` → Ajan 1 canlı topladı → Ajan 2 onay → Ajan 3 `red → ajan1` (15 Gratis sayfasında sarı "Kampanya Fiyatı" kutusu, tabloda ana fiyat) → Ajan 1 yeniden topladı ama etiketi tanımadığı için aynı tabloyu üretti → Çekirdek üst sınırda durdu. Üst sınırlı geri gönderme gerçek ortamda kanıtlandı; onayla bitmemesinin nedeni veri (Gratis'in yeni etiketi), kurulum değil.

**Bulunan eksikler ve durumları:**
1. **Kurulum:** İlk koşuda `session/prompt başarısız (JSON-RPC kodu: -32000)`. Neden: Claude Code komut satırı aracı kurulu ve giriş yapılmış değildi; masaüstü uygulamasındaki giriş `claude-agent-acp` için yetmiyor. `npm install -g @anthropic-ai/claude-code`, `claude` içinde giriş ve `claude auth status` (`"loggedIn": true`) sonrası çalıştı. README'ye bu adım eklenmeli (#168 yorumu).
2. **Hata mesajı:** Çekirdek ajanın hata metnini göstermiyor, yalnız kodu gösteriyor; "Authentication required" görünseydi neden hemen anlaşılırdı (#168 yorumu).
3. **Araç kontrolü:** `baslat.py`, npx ile başlayan her aracı "hazır" gösteriyor; bilgisayarda olmayan `codex` de "hazır" göründü (#168 yorumu).
4. **Veri:** Gratis "Kampanya Fiyatı" kutusu şartsız kampanya olarak tanındı, sepette doğrulandı (#169; Ajan 1 teslimi 12 Aralık 19:52'de GEÇTİ, 340 kampanya satırı).

Düzeltmeler `main`'e girdikten sonra prova aynı adımlarla tekrarlanacak (beklenen: `onay`). Claude ile yapıldı.

## Geri bildirim #176 — Güncel `main` üzerinde temiz klasör `onay` provası

Çekirdeği yazmayan üye, güncel `main` dalını sıfırdan yeni bir klasöre klonlayıp yalnız `README.md` + `python baslat.py` adımlarıyla kurulumu ve web arayüzünden canlı bir uçtan uca koşuyu çalıştırdı.

| Alan | Değer |
|---|---|
| Tarih | 24 Aralık 2026, 22:45–22:54 TR (zincir 529 sn) |
| Deneyen | Tuana (`@tugbatuanakaygisiz-web`, Ajan 2; Çekirdeği yazmadı) |
| İşletim sistemi | Windows 11 (`10.0.26300.10251`, PowerShell 5.1) |
| Python / Node.js | Python 3.12.9 / Node.js v24.15.0 |
| Denenen sürüm | `main` `f3ddab7`, masaüstünde yeni boş klasöre `git clone` |
| Kurulum | `python baslat.py` **başarılı**: `.venv`, `requirements.txt`, Playwright Chromium indirildi; node, npx, `claude` ve `codex` bulundu, `vibe` PATH'te yok (bilgi); arayüz `http://127.0.0.1:8765` açıldı |
| Ön koşul | Claude Code CLI bilgisayarda yoktu; README'deki adımla `npm install -g @anthropic-ai/claude-code` + `claude` ile giriş, `claude auth status` → `"loggedIn": true` |
| ACP aracı | `claude` (`npx -y @agentclientprotocol/claude-agent-acp`) |
| Görev | "Gratis, IKEA ve Bauhaus rakip fiyatlarını topla, analiz et ve denetle" |
| Oturum | [`runs/20261224-194536-zincir/ozet.json`](../runs/20261224-194536-zincir/ozet.json) (oturum kaydı ve zarflar aynı klasörde) |
| Sonuç | **`onay`**; 5 adım, geri gönderme 1/2 (`ajan3 → ajan2`), 31 `tool_call` |

**Akış:** Ajan 1 canlı topladı (560 satır, MD5 `dd88176062bda46ce72a96eb3cb37350`) → Ajan 2 6 ürünü analiz etti, 5 ürüne fiyat önerdi, `onay` → Ajan 3 Parfüm kâr reddi (`799.00 − 839.30 = -40.30 TL`, `sorunlu_alanlar: fiyat.satir[4].onerilen_fiyat_tl`) → Çekirdek yalnız Ajan 2'yi yeniden çağırdı, Parfüm `kampanya_test_et → fiyati_koru` (1199 TL) → Ajan 3 5 ürünü onayladı (`nihai_rapor_md5` `406674df12b136d1c70743fc79b026f5`), Masa Lambası `veri_topla`. Ajan 3'ün 9 kontrolünün hepsi geçti, 15 adreste canlı fiyat kontrolü yazıldı.

**Notlar:**
1. 12 Aralık provasındaki `red_ust_sinir` bu koşuda görülmedi; #169/#172/#175 düzeltmeleri sonrası zincir `onay` ile bitti.
2. Bu prova yerel izin sorma ayarı (`.claude/settings.local.json`) olmadan yapıldı; `izin_istendi = 0`. Canlı izin kanıtı ayrı koşuda: `runs/20261217-181143-zincir` (#178).
3. Prova klasöründe üretilen `data/` çıktıları repoya konmadı; `data/` 17 Aralık koşusuyla senkron kalıyor (#179). Repoya yalnız oturum klasörü eklendi.
4. Maliyetler sentetik (`sentetik_test`); kâr sonucu gerçek maliyeti göstermez.

Kurulumu ve koşuyu Tuana kendi bilgisayarında yaptı; kayıt satırını Claude ile hazırladı.
