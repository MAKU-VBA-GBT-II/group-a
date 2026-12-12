# Çoklu Zed ACP Aracı Testi ve Karşılaştırma Notu

Bu belge, **Duyuru 14 §1** (*"Model / araç değişince bozuluyor mu?"*) gereksinimi kapsamında aynı üç ajanlı Sepetix Analitik zincirinin (`Ajan 1 → Ajan 2 → Ajan 3`) **en az iki farklı resmi Zed ACP aracıyla** çalıştırıldığını ve sonuçların karşılaştırıldığını belgeler.

## 1. Test Edilen Araçlar ve Yapılandırma (`config.example.json`)

| Araç Anahtarı | Başlatma Komutu (`config.example.json`) | Öğretim Elemanı Demo Listesi | Durum |
|---|---|---|---|
| `claude` | `npx -y @agentclientprotocol/claude-agent-acp` | Evet | Doğrulandı (`onay`, geri gönderme 2 yönü de kanıtlandı) |
| `codex` | `npx -y @agentclientprotocol/codex-acp` | Evet | Doğrulandı (`onay`, 3 adımda `84` araç çağrısı) |
| `vibe` | `vibe-acp` | Evet | `config.example.json`'da hazır tanımlı |

> Her iki doğrulanan araçta da API anahtarı veya `.env` dosyası kullanılmamıştır (`local_login_environment()` bilinen anahtar değişkenlerini alt süreçten çıkarır; araçların kendi yerel oturumu kullanılır).

---

## 2. Oturum Karşılaştırması

| Oturum Kimliği | ACP Aracı | Tarih (UTC) | Sonuç | Süre | Adım / Geri Gönderme | Toplam `tool_call` | İzin İsteği (`izin_istegi`) |
|---|---|---|---|---:|---:|---:|---:|
| [`runs/20261207-174045-zincir/ozet.json`](../runs/20261207-174045-zincir/ozet.json) | `claude` | 2026-12-07 | `onay` | `430.5 sn` | 5 / 1 (`ajan2 → ajan1`) | 63 | 0 |
| [`runs/20261209-180206-zincir/ozet.json`](../runs/20261209-180206-zincir/ozet.json) | `claude` | 2026-12-09 | `onay` | `86.0 sn` | 5 / 1 (`ajan3 → ajan2`) | 18 | 0 |
| [`runs/20261212-183102-zincir/ozet.json`](../runs/20261212-183102-zincir/ozet.json) | `codex` | 2026-12-12 | `onay` | `544.2 sn` | 3 / 0 | 84 | 0 |

### Codex (`runs/20261212-183102-zincir`) Adım Dökümü

- **Adım 1 (`ajan1`):** `374.6 sn` · `54` `tool_call` · `data/ajan1-cikti.csv` (`404` satır, MD5 `1fdffeaa4f937d3a6d8e6d91ba1063da`)
- **Adım 2 (`ajan2`):** `62.1 sn` · `14` `tool_call` · `data/ajan2-cikti.json` (`cikti_md5`: `0414e21e06aacdf6d47857cc0b852114`, `6` ürün analiz, `5` önerilen fiyat) → `durum: "onay"` (`hedef_ajan: "ajan3"`)
- **Adım 3 (`ajan3`):** `107.5 sn` · `16` `tool_call` · Gratis canlı fiyat kontrolü + kârlılık denetimi → `durum: "onay"` (`nihai_rapor_md5`: `a7d947d2729b2e0b615d21b83ecfbb74`, `5` ürün onay, Masa Lambası `veri_topla`)

---

## 3. Gözlemlenen Davranış Farkları ve Çözülen Sorunlar

1. **Ajan 2 zaman aşımı bulgusu (`180 sn → 300 sn`):**
   - `claude` genellikle Ajan 2 rolünde tek betik çağrısı ve az sayıda dosya okumasıyla ~30–60 sn içinde tamamlanırken, 12 Aralık'taki ilk `codex` denemesinde Ajan 2 rolü birden fazla doğrulama/inceleme `tool_call` adımı (32 çağrı) çalıştırdığı için önceki `rol_zaman_asimi_saniye.ajan2 = 180` sınırında `session/prompt zaman aşımına uğradı` hatası verdi.
   - Bunun üzerine [`config.example.json`](../config.example.json), [`docs/acp-cekirdek.md`](acp-cekirdek.md), [`docs/cagri-sozlesmesi.md`](cagri-sozlesmesi.md) ve [`README.md`](../README.md) içinde `ajan2` zaman aşımı **`300` saniyeye** yükseltildi (`tests/test_paketleme.py` güncellendi). Güncelleme sonrası `codex` zinciri (`20261212-183102-zincir`) kesintisiz `onay` ile tamamlandı.
2. **`npx` ilk indirme gecikmesi:**
   - `npx -y @agentclientprotocol/codex-acp` ilk çalıştırmada paket indirmesi nedeniyle `initialize` aşamasında ~40 sn sürebilmektedir (sonraki çalıştırmalarda önbellekten saniyeler içinde açılır).
   - Bu nedenle `baslat.py` içindeki `check_acp_tools` mesajı `npx` tabanlı araçlar için paketin ilk çalıştırmada indirileceğini açıkça belirtecek şekilde güncellenmiştir.
3. **Ajan 1 / Ajan 3 veri ayrımı:**
   - Codex koşusu sırasında Ajan 1'in geçici olarak önerdiği kaynak kodu denemeleri mevcut Ajan 1 PR'ı (`#169`) ile çakışmaması için bu daldaki kod dosyalarına yansıtılmamış; yalnızca gerçek `codex` zincir oturum izi (`runs/20261212-183102-zincir/` ve ilgili `runs/ajan{1,2,3}/` izleri) ve zaman aşımı yapılandırma düzeltmesi korunmuştur.
