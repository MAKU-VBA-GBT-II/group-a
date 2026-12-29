# Çoklu Zed ACP Aracı Testi ve Karşılaştırma Notu

Bu belge, **Duyuru 14 §1** (*"Model / araç değişince bozuluyor mu?"*) gereksinimi kapsamında aynı üç ajanlı Sepetix Analitik zincirinin (`Ajan 1 → Ajan 2 → Ajan 3`) **en az iki farklı resmi Zed ACP aracıyla** çalıştırıldığını ve sonuçların karşılaştırıldığını belgeler.

## 1. Test Edilen Araçlar ve Yapılandırma (`config.example.json`)

| Araç Anahtarı | Başlatma Komutu (`config.example.json`) | Öğretim Elemanı Demo Listesi | Durum |
|---|---|---|---|
| `claude` | `npx -y @agentclientprotocol/claude-agent-acp` | Evet | Doğrulandı (`onay`, geri gönderme 2 yönü + web canlı izin onayı `24/24` kanıtlandı) |
| `codex` | `npx -y @agentclientprotocol/codex-acp` | Evet | Doğrulandı (`onay`, rol sınırına tam uyan `5` adımlı temiz koşuda `32` `tool_call`) |
| `vibe` | `vibe-acp` | Evet | `config.example.json`'da hazır tanımlı |

> Her iki doğrulanan araçta da API anahtarı veya `.env` dosyası kullanılmamıştır (`local_login_environment()` bilinen anahtar değişkenlerini alt süreçten çıkarır; araçların kendi yerel oturumu kullanılır).

---

## 2. Oturum Karşılaştırması

| Oturum Kimliği | ACP Aracı | Tarih (UTC) | Sonuç | Süre | Adım / Geri Gönderme | Toplam `tool_call` | İzin İsteği (`izin_istendi`) |
|---|---|---|---|---:|---:|---:|---:|
| [`runs/20261207-174045-zincir/ozet.json`](../runs/20261207-174045-zincir/ozet.json) | `claude` | 2026-12-07 | `onay` | `430.5 sn` | 5 / 1 (`ajan2 → ajan1`) | 63 | 0 |
| [`runs/20261209-180206-zincir/ozet.json`](../runs/20261209-180206-zincir/ozet.json) | `claude` | 2026-12-09 | `onay` | `86.0 sn` | 5 / 1 (`ajan3 → ajan2`) | 18 | 0 |
| [`runs/20261212-183102-zincir/ozet.json`](../runs/20261212-183102-zincir/ozet.json) | `codex` *(eski — #177 öncesi)* | 2026-12-12 | `onay` | `544.2 sn` | 3 / 0 | 84 | 0 |
| [`runs/20261217-180333-zincir/ozet.json`](../runs/20261217-180333-zincir/ozet.json) | `codex` *(temiz rol sınırı — #177)* | 2026-12-17 | `onay` | `446.4 sn` | 5 / 1 (`ajan3 → ajan2`) | 32 | 0 |
| [`runs/20261217-181143-zincir/ozet.json`](../runs/20261217-181143-zincir/ozet.json) | `claude` *(web + canlı izin — #178)* | 2026-12-17 | `onay` | `494.8 sn` | 5 / 1 (`ajan3 → ajan2`) | 28 | **24** (`24` `allow_once`) |
| [`runs/20261228-180621-zincir/ozet.json`](../runs/20261228-180621-zincir/ozet.json) | `claude` *(4 site + D&R, #183–#185, #196–#198 maliyetsiz)* | 2026-12-28 | `onay` | `693.5 sn` | 3 / 0 | 36 | 0 |
| [`runs/20261228-181843-zincir/ozet.json`](../runs/20261228-181843-zincir/ozet.json) | `claude` *(canlı ara fiyat `799 → 999` — #186)* | 2026-12-28 | `onay` | `154.1 sn` | 5 / 1 (`ajan3 → ajan2`) | 19 | 0 |
| [`runs/20261228-182122-zincir/ozet.json`](../runs/20261228-182122-zincir/ozet.json) | `claude` *(kozmetik + D&R kullanıcı maliyet CSV'si — #184)* | 2026-12-28 | `onay` | `92.3 sn` | 3 / 0 | 12 | 0 |

### Temiz Codex Koşusu (`runs/20261217-180333-zincir`, #177 Sonrası) Adım Dökümü

`src/acp_zincir.py → build_prompt` içine eklenen açık **Rol sınırı** kuralından sonra yapılan bu koşuda hiçbir ajan başka ajanın betiğini çağırmamış (`0` rol sınırı ihlali), geri gönderme akışı tamamen Çekirdek üzerinden işlemiştir:

- **Adım 1 (`ajan1`, Tur 1):** `216.8 sn` · `9` `tool_call` · `data/ajan1-cikti.csv` (`576` satır, Gratis + IKEA + Bauhaus, MD5 `00e82f2acde5c2edc44fc4db4b171615`) → yalnız `src.ajan1.calistir` + `src.ajan1.teslim` çalıştırıldı.
- **Adım 2 (`ajan2`, Tur 1):** `22.3 sn` · `3` `tool_call` · `data/ajan2-cikti.json` (`cikti_md5`: `efdf0ff5b889f6fa4748cd2888d95e44`, `6` ürün analiz, `5` önerilen fiyat) → `durum: "onay"` (`hedef_ajan: "ajan3"`).
- **Adım 3 (`ajan3`, Tur 1):** `143.0 sn` · `12` `tool_call` · Parfüm birim kârı `724.00 − 839.30 = -115.30 TL` nedeniyle `durum: "red"` (`hedef_ajan: "ajan2"`, `tur-3-red-ajan3-to-ajan2.json`).
- **Adım 4 (`ajan2`, Tur 2):** `26.3 sn` · `4` `tool_call` · `--red_zarfi` ile Parfüm `kampanya_test_et → fiyati_koru` (`1199.0` TL), `cikti_md5`: `938ad1179fb59b274ba33a120d43c76f` → `durum: "onay"`.
- **Adım 5 (`ajan3`, Tur 2):** `38.0 sn` · `4` `tool_call` · `nihai_rapor_md5`: `72811020632a63c4054711554e152912` → `durum: "onay"` (`5` ürün onay, Masa Lambası `veri_topla`).

> **Geçmiş bulgu (`20261212-183102-zincir`):** 12 Aralık Codex koşusu zaman aşımı ayarını doğrulamakla birlikte ajanların birbirinin betiklerini çağırdığı tespit edildiği için `#177` kapsamında `build_prompt` içine kesin rol sınırı eklenmiş ve `20261217-180333-zincir` ile temiz davranış doğrulanmıştır.

### Web Arayüzü Üzerinden Canlı İzin Onayı Kanıtı (`runs/20261217-181143-zincir`, #178)

Yerel web arayüzü (`http://127.0.0.1:8765`, `src/acp_web.py`) üzerinden `.claude/settings.local.json` (`{"permissions":{"ask":["Bash"]}}`) izin politikası aktifken çalıştırılan gerçek `claude` zincirinde, her üç adımda da kullanıcının izin onay ekranında karar verdiği **`24` `izin_istendi` / `24` `izin_yaniti` (`allow_once`)** olayı kaydedilmiştir (`0` rol sınırı ihlali):

- **Adım 1 (`ajan1`, Tur 1):** `207.2 sn` · `5` `tool_call` · **`5` `izin_istendi` → `allow_once`** · `data/ajan1-cikti.csv` (`576` satır: Gratis `389`, IKEA `93`, Bauhaus `94`, MD5 `b648e8a37814dee30058c46beb380ae1`).
- **Adım 2 (`ajan2`, Tur 1):** `21.3 sn` · `2` `tool_call` · **`2` `izin_istendi` → `allow_once`** · `cikti_md5`: `583d418346b26ea18497fbab5d988d24` → `onay` (`ajan3`).
- **Adım 3 (`ajan3`, Tur 1):** `210.8 sn` · `16` `tool_call` · **`12` `izin_istendi` → `allow_once`** · `runs/ajan3/20261217-211819-canli-kontrol.csv` ve `data/ajan3-canli-kontrol.csv` güncellendi; Parfüm `724.00 − 839.30 = -115.30 TL` nedeniyle `red` (`hedef_ajan: "ajan2"`).
- **Adım 4 (`ajan2`, Tur 2):** `22.9 sn` · `2` `tool_call` · **`2` `izin_istendi` → `allow_once`** · Parfüm `1199.0` TL (`fiyati_koru`), `cikti_md5`: `856b3d5987cd01433daf419842dc2d00` → `onay`.
- **Adım 5 (`ajan3`, Tur 2):** `32.6 sn` · `3` `tool_call` · **`3` `izin_istendi` → `allow_once`** · `nihai_rapor_md5`: `768ce7ebff6790807f76001ee4857ec9` → `onay` (`data/` klasöründeki tüm Ajan 1–3 çıktıları bu koşuyla birebir senkronizedir, `#179`).

---

## 3. Gözlemlenen Davranış Farkları ve Çözülen Sorunlar

1. **Rol sınırı kuralı (`#177`):**
   - 12 Aralık'taki ilk `codex` koşusunda (`20261212-183102-zincir`) ajanların başka ajanlara ait betikleri çağırması üzerine `src/acp_zincir.py → build_prompt` içine her rol için açık rol sınırı yasağı eklendi ve `tests/test_acp_zincir.py` (`test_17_prompts_enforce_role_boundaries`) ile test edildi. Güncelleme sonrası `20261217-180333-zincir` koşusu sıfır rol sınırı ihlaliyle ve Çekirdek yönetimli `ajan3 → ajan2` geri gönderme döngüsüyle `onay` aldı.
2. **Ajan 2 zaman aşımı bulgusu (`180 sn → 300 sn`):**
   - `claude` genellikle Ajan 2 rolünde tek betik çağrısı ve az sayıda dosya okumasıyla ~20–60 sn içinde tamamlanırken, 12 Aralık'taki ilk `codex` denemesinde Ajan 2 rolü birden fazla doğrulama/inceleme `tool_call` adımı (32 çağrı) çalıştırdığı için önceki `rol_zaman_asimi_saniye.ajan2 = 180` sınırında `session/prompt zaman aşımına uğradı` hatası verdi.
   - Bunun üzerine [`config.example.json`](../config.example.json), [`docs/acp-cekirdek.md`](acp-cekirdek.md), [`docs/cagri-sozlesmesi.md`](cagri-sozlesmesi.md) ve [`README.md`](../README.md) içinde `ajan2` zaman aşımı **`300` saniyeye** yükseltildi (`tests/test_paketleme.py` güncellendi).
3. **`npx` ilk indirme gecikmesi:**
   - `npx -y @agentclientprotocol/codex-acp` ilk çalıştırmada paket indirmesi nedeniyle `initialize` aşamasında ~40 sn sürebilmektedir (sonraki çalıştırmalarda önbellekten saniyeler içinde açılır).
   - Bu nedenle `baslat.py` içindeki `check_acp_tools` mesajı `npx` tabanlı araçlar için paketin ilk çalıştırmada indirileceğini açıkça belirtecek şekilde güncellenmiştir.
4. **Canlı izin isteği (`izin_istendi` / `izin_yaniti`, `#178`):**
   - Varsayılan CLI izin politikası Bash komutlarını sormadan geçirdiğinden önceki zincir kayıtlarında `izin_istendi = 0` kalmıştı. Web arayüzü + geçici `.claude/settings.local.json` (`ask: ["Bash"]`) ile `20261217-181143-zincir` koşusunda 24 izin isteğinin tamamı canlı web arayüzünden onaylanarak kanıtlandı.
