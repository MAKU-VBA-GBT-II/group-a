# Sepetix Analitik — Grup A

VBA II (Veri Bilimi ve Analitik) dersi kapsamındaki **e-ticaret veri şirketi ve çok ajanlı ACP sistemi** deposu.

## Şirket Senaryosu ve Çok Ajanlı Mimari

Sepetix Analitik, e-ticaret kategorilerindeki (kozmetik ve ev yaşam ürünleri) rakip fiyatlarını webden toplar, şirketimizin sentetik sipariş verisi (`data/siparisler-web.csv`) ve ürün listesi (`data/urun-listesi-web.csv`) ile birleştirerek fiyat/kampanya önerisi üretir; ardından tüm hesaplamaları, kaynak kayıtlarını ve kârlılık eşiğini bağımsız olarak denetler.

Sistem **Zed ACP v1** (`initialize` → `session/new` → `session/prompt`) protokolü üzerinden çalışan üç uzman ajan ve bir ortak çekirdekten oluşur:

| Bileşen | Rol ve Sorumluluk | Temel Çıktı / Zarf |
|---|---|---|
| **Ajan 1** (Toplama — `src/ajan1/`) | Gratis, IKEA, Bauhaus ve D&R ürün sayfalarından `robots.txt` kurallarına uyarak koşulsuz rakip fiyatlarını Playwright ile toplar ve `teslim.py` kapısından geçirir. | `data/ajan1-cikti.csv` (19 sütun), `runs/ajan1/<zaman>.json` |
| **Ajan 2** (Analiz — `src/ajan2_analiz.py`) | Ajan 1 tablosunu `docs/mesaj-bicimi.md` sözleşmesine göre doğrular; 72 saatten eski veya bozuk veride `red` zarfıyla Ajan 1'e döner. Geçerli veriyi siparişlerle birleştirip rakip medyanı, fiyat farkı, ciro, Pearson ilişkisi ve fiyat/kampanya önerisi üretir. | `data/ajan2-cikti.json`, `data/ajan2-onerilen-fiyat.csv`, `data/ajan2-zarf.json` |
| **Ajan 3** (Denetim — `src/ajan3_denetim.py`) | Ajan 1 CSV MD5 özetini, 72 saat kuralını, fiyat izlerini ve kaynak kayıtlarını ham dosyalardan bağımsız yeniden hesaplar; birim kâr eşiğini ve canlı kontrol kayıtlarını (`data/ajan3-canli-kontrol.csv`) denetler. Eksik girdide `beklemede`, hatada gerekçeli `red` (`ajan1` veya `ajan2`), onayda nihai rapor yazar. | `data/ajan3-nihai-rapor.json` / `data/ajan3-ara-rapor.json`, `data/ajan3-zarf.json` |
| **Çekirdek ve Geri Gönderme** (`src/acp_cekirdek.py`, `src/acp_zincir.py`, `src/acp_web.py`) | **Ajan 1 → Ajan 2 → Ajan 3** zincirini çalıştırır. İsteğe bağlı kullanıcı maliyet CSV yükleme ve boş şablon indirme (`/api/maliyet-sablonu`), `red` zarfında `max_geri_gonderme = 2` turlu yeniden yönlendirme, tek tıkla izin onayı, üç yönlü karar tablosu (**Artır** / **Koru** / **Düşür**, mevcut ve önerilen fiyat yan yana) ve birleşik oturum kaydı (`runs/<oturum-id>/`) sunar. | `runs/<oturum-id>/ozet.json`, `runs/<oturum-id>/oturum.jsonl` |

## Ön Koşullar

- **Python 3.10+** (CI ortamında Python 3.12 ile test edilir)
- **Node.js 22+** (`npx` üzerinden Zed ACP adaptörlerini başlatmak için)
- **Yerel oturumu açık en az 1 Zed ACP aracı:**
  - `claude-agent-acp` — Claude Code CLI kurulu ve oturumu açık olmalı (`npm install -g @anthropic-ai/claude-code`, ardından `claude` ile giriş yapın ve `claude auth status` çıktısında `"loggedIn": true` gördüğünüzden emin olun)
  - `codex-acp` (Codex CLI yerel oturumu)
  - `vibe-acp` (Mistral Vibe yerel oturumu)

> API anahtarı veya `.env` dosyası kullanılmaz. Çekirdek bilinen API anahtarı ve oturum belirteci ortam değişkenlerini alt sürece aktarmaz; yalnızca aracın kendi yerel oturumu kullanılır.

## İndirip Tek Komutla Çalıştırma

Depoyu klonlayın veya GitHub Release ZIP arşivini indirip klasöre girin:

```sh
git clone https://github.com/MAKU-VBA-GBT-II/group-a.git
cd group-a
```

Tek komutla izole `.venv` sanal ortamını kurun, bağımlılıkları (`requirements.txt` + Playwright Chromium) yükleyin ve yerel web arayüzünü (`http://127.0.0.1:8765`) açın:

```sh
python baslat.py
```

macOS veya Linux ortamında `python` yerine `python3` gerekiyorsa:

```sh
python3 baslat.py
```

Web sunucusunu başlatmadan yalnızca izole `.venv` kurulumunu tamamlamak için (ör. CI veya ön hazırlık):

```sh
python baslat.py --sadece-kur
```

> **İsteğe bağlı maliyet girişi (`#184`) ve üç yönlü karar tablosu (`#185`):** Depoda uydurma `%70` maliyet dosyası (`data/ajan3-maliyet-gercek-urunler.csv`) artık yer almaz. Web arayüzünden boş şablonu indirip (`/api/maliyet-sablonu`) doldurarak CSV yükleyebilir veya terminalde `--zincir --maliyet <dosya.csv>` verebilirsiniz; maliyet girilmezse `--maliyet` ajanlara gönderilmez. Sonuç ekranı **Artır** (`fiyati_artir`), **Koru** (`fiyati_koru`), **Düşür** (`kampanya_test_et`) ve **Veri Topla** (`veri_topla`) kararlarını mevcut ve önerilen fiyatlarla yan yana gösterir.

Terminal üzerinden `--demo`, `--prompt` veya `--zincir` modlarını çalıştırmak ve `--ajan` seçimi yapmak için [ACP Çekirdek Rehberi](docs/acp-cekirdek.md) belgesine, adım adım senaryolar için [Kullanım Kılavuzu](docs/user-manual.md) belgesine bakın.

## `config.example.json` Yapısı

`config.example.json` API anahtarı gerektirmez ve üç resmi Zed ACP demo aracını hazır içerir:

- **`claude`**: `npx -y @agentclientprotocol/claude-agent-acp`
- **`codex`**: `npx -y @agentclientprotocol/codex-acp`
- **`vibe`**: `vibe-acp`

Ayrıca ortak zaman aşımı (`zaman_asimi_saniye`), rol bazlı zaman aşımları (`rol_zaman_asimi_saniye`: `ajan1: 600`, `ajan2: 300`, `ajan3: 600`) ve geri gönderme üst sınırı (`max_geri_gonderme: 2`) bu dosyada tanımlanır. Web arayüzündeki `ACP Aracı` seçicisinden veya terminalde `--ajan claude|codex|vibe` parametresiyle araç değiştirilebilir.

## Gerçek Uçtan Uca Koşudan Örnek Çıktı Özeti

Depoda yer alan gerçek `claude` ve `codex` zincir koşuları hem geri gönderme döngüsünün iki yönünü (`Ajan 2 → Ajan 1` ve `Ajan 3 → Ajan 2`) hem de çoklu ACP aracı uyumluluğunu ([`docs/coklu-arac-testi.md`](docs/coklu-arac-testi.md)) kanıtlar:

1. **Ajan 2 → Ajan 1 geri gönderme ve onay (`claude` — [`runs/20261207-174045-zincir/ozet.json`](runs/20261207-174045-zincir/ozet.json)):**
   - **Durum:** `onay` (`geri_gonderme_sayisi: 1`, `max_geri_gonderme: 2`, toplam 5 adım).
   - **Akış:** Tur 1'de Ajan 1 bayat 2 Aralık verisini (`483` satır, MD5 `396697c066cfda5bcddb5d8164ba259f`) devretti; Ajan 2 `72 saat` kuralından `red` (`hedef_ajan: "ajan1"`) döndü. Tur 2'de Ajan 1 canlı yeniden toplama ile `487` satır (MD5 `d5cc595e3aee96191a5bb14a717e901c`) üretti; Ajan 2 `6` ürünü analiz edip `5` ürün için fiyat önerisiyle `onay` verdi; Ajan 3 `5` ürün için kaynak, hesap ve kâr kontrollerini onaylayıp (`nihai_rapor_md5`: `c205cda22643ace20b7507d00bb02d8a`) Masa Lambası'nı `veri_topla` olarak ayırdı.
2. **Ajan 3 → Ajan 2 maliyet reddi ve onay (`claude` — [`runs/20261209-180206-zincir/ozet.json`](runs/20261209-180206-zincir/ozet.json)):**
   - **Durum:** `onay` (`geri_gonderme_sayisi: 1`, `max_geri_gonderme: 2`, toplam 5 adım).
   - **Akış:** Tur 1'de Ajan 1 `487` satırla devretti (`d5cc595e3aee96191a5bb14a717e901c`), Ajan 2 `onay` verdi (`cikti_md5`: `90e064544cb913b12ef0599f87996ba4`). Ajan 3, Parfüm birim kârı `899.00 − 900.00 = -1.00 TL` olduğu için `hedef_ajan: "ajan2"` reddi (`sorunlu_alanlar`: `["fiyat.satir[4].onerilen_fiyat_tl"]`) üretti. Tur 2'de Çekirdek Ajan 1'i atlayıp yalnızca Ajan 2'yi çalıştırdı; Ajan 2 Parfüm önerisini `kampanya_test_et → fiyati_koru` (`1199.0` TL) olarak güncelledi (`cikti_md5`: `24399966c0fa30da8625b0270d6879a0`) ve Ajan 3 nihai raporu (`nihai_rapor_md5`: `274efb606cee3c470b235bd5f9176950`, Parfüm birim kârı `299.0` TL) onayladı.
3. **İkinci Zed ACP aracıyla rol sınırlı uçtan uca koşu (`codex` — [`runs/20261217-180333-zincir/ozet.json`](runs/20261217-180333-zincir/ozet.json)):**
   - **Durum:** `onay` (`446.4 sn`, toplam 5 adım / `1` geri gönderme `ajan3 → ajan2`, `32` `tool_call`, `0` rol sınırı ihlali). `build_prompt` içindeki açık rol sınırı kuralı sonrası her ajan yalnız kendi betiğini çalıştırmış, Parfüm kâr reddi (`724.00 − 839.30 = -115.30 TL`) Çekirdek üzerinden Ajan 2'ye yönlendirilip `1199.0` TL ile onaylanmıştır (ayrıntılar: [`docs/coklu-arac-testi.md`](docs/coklu-arac-testi.md)).
4. **Web arayüzü üzerinden canlı izin onaylı koşu (`claude` — [`runs/20261217-181143-zincir/ozet.json`](runs/20261217-181143-zincir/ozet.json)):**
   - **Durum:** `onay` (`494.8 sn`, toplam 5 adım / `1` geri gönderme `ajan3 → ajan2`, `28` `tool_call`, **`24` `izin_istendi` / `24` `izin_yaniti` (`allow_once`)**). `.claude/settings.local.json` (`ask: ["Bash"]`) aktifken yerel web arayüzünde üç rolde de izin onay ekranı canlı tetiklenmiştir (`ajan1`: 5, `ajan2`: 4, `ajan3`: 15).
5. **Güncel 4 siteli (D&R dâhil) ve #183–#186, #196–#198 kurallı senkronize `data/` koşuları (`claude` — [`runs/20261228-180621-zincir/ozet.json`](runs/20261228-180621-zincir/ozet.json), [`runs/20261228-181843-zincir/ozet.json`](runs/20261228-181843-zincir/ozet.json), [`runs/20261228-182122-zincir/ozet.json`](runs/20261228-182122-zincir/ozet.json)):**
   - **Maliyetsiz tam zincir (`20261228-180621-zincir`):** `onay` (`693.5 sn`, 3 adım / `0` geri gönderme). `data/ajan1-cikti.csv` (`1058` satır: Gratis, IKEA, Bauhaus ve **D&R** 4 kitap, MD5 `f7795f802d5911356826f8e0e622b116`, Şampuan aynı koşuda 200 karta derin toplandı), aynı boy eşleşmesi (`#183`), `neden.py` değişim nedeni raporu (`data/ajan1-degisim-nedeni.csv`), 4 karar türünün tamamı (`#185`: 4 `fiyati_artir`, 1 `kampanya_test_et`, 4 `fiyati_koru`, 1 `veri_topla`), maliyetsiz onay (`#184`, `kar_denetimi: "yapilmadi"`, `nihai_rapor_md5`: `b1965c92a7faf309c988936e022d30ce`), 28 sayfa canlı Ajan 3 kontrolü ve `oturum.jsonl`'de açık `python3 -m src.ajan1.calistir` (`#198`).
   - **Ara fiyat doğrulaması (`20261228-181843-zincir`):** `onay` (`154.1 sn`, 5 adım / `1` geri gönderme `ajan3 → ajan2`). Parfüm maliyeti `850.00 TL` ile Tur 1 **`799.00 TL`** kâr reddi (`-51.00 TL`) → Tur 2 ara fiyat **`999.00 TL`** (`(799 + 1199) / 2`, `+149.00 TL`) → **ONAY** (`#186`, `denenen_fiyatlar_tl: [799.0, 999.0]`, `nihai_rapor_md5`: `d4dd9d94d280cb19bb4ce17743208712`).
   - **Maliyetli temiz onay ve senkron `data/` (`20261228-182122-zincir`):** `onay` (`92.3 sn`, 3 adım / `0` geri gönderme). Kozmetik + 4 D&R kitap için kullanıcı maliyet CSV'siyle 9 ürün pozitif kârla onaylandı (`nihai_rapor_md5`: `15b61933cfeaf05d864abb92d190f675`); depodaki `data/` çıktıları bu koşuyla birebir eşleşir.

## Ekip Seçimi

Rol ilanları ve değerlendirme sonuçları: BE [#1](https://github.com/MAKU-VBA-GBT-II/group-a/issues/1) · FE [#2](https://github.com/MAKU-VBA-GBT-II/group-a/issues/2) · DQ [#3](https://github.com/MAKU-VBA-GBT-II/group-a/issues/3) (ilanlar kapandı).

## Şirket

| Alan | Değer |
|---|---|
| Şirket adı | Sepetix Analitik |
| Sektör | E-ticaret |
| Teknoloji kararı | Dil: Python · Kütüphaneler: pandas, matplotlib, playwright · Görselleştirme: PNG grafikleri · Protokol: Zed ACP v1 |

> Teknoloji serbesttir; karar Hafta 1'de şirketçe verilip buraya yazılır.

## Üyeler

Kendi satırınızı başlangıç rolünüzle ekleyin. Lider `PM`'dir; diğer üç üye PM'nin işe alımıyla başlangıç rollerine yerleştirilir. Roller Görev 1–3 boyunca dönem planı §1.3'e göre döner:

- Ali Haydar Polat — PM (lider)
- Hilal Elçin Şahin - BE (başlangıç rolü, Backend / Veri Üretici)
- Sema Nur Doğan — FE (başlangıç rolü)
- Tuğba Tuana Kaygısız — DQ (başlangıç rolü, veri analisti ve kalite)
- Ebru Türk — Junior

## Klasör Yapısı

| Yol | Amaç |
|---|---|
| `baslat.py` | Tek komutla `.venv` kurulumu, Playwright hazırlığı ve yerel web arayüzü başlatıcı (`--sadece-kur` destekli) |
| `config.example.json` | Anahtarsız 3 resmi Zed ACP aracı (`claude`, `codex`, `vibe`), rol zaman aşımları ve geri gönderme sınırı |
| `src/` | ACP çekirdeği (`acp_cekirdek.py`, `acp_zincir.py`, `acp_web.py`), Ajan 1–3, simülasyon, analiz ve görselleştirme betikleri |
| `data/` | Üretilen veri, fiyat, maliyet, canlı kontrol ve ajan çıktı/zarf dosyaları (`.csv`, `.json`) |
| `visuals/` | Dışa aktarılmış grafikler (`.png`) |
| `docs/` | [acp-cekirdek.md](docs/acp-cekirdek.md), [user-manual.md](docs/user-manual.md), [cagri-sozlesmesi.md](docs/cagri-sozlesmesi.md), [mesaj-bicimi.md](docs/mesaj-bicimi.md), `veri-sozlugu.md`, `requirements.md` |
| `tests/` | Birim testleri (`test_acp_*.py`, `test_ajan*.py`, `test_mesaj_bicimi.py`), `test-cases.md`, `test-log.md` |
| `runs/` | Birleşik ACP zincir oturumları (`runs/<oturum-id>/`) ve ajan çalışma izleri (`ajan1/`, `ajan2/`, `ajan3/`) |
| `skills/` | Ajan rol skill yönergeleri (`ajan1-*`, `ajan2-*`, `ajan3-*`, `be-*`, `dq-*`, `fe-*`, `pm-rapor`) |
| `reports/` | Haftalık sprint raporları (`report-wXX.md`) |
| `exchange/` | Görev 3 veri değişimi (`output.csv`) |
