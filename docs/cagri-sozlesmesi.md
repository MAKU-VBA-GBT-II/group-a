# Sepetix Analitik Ortak Çağrı ve Red Zarfı Sözleşmesi

İnşa Haftası 2 · `#141` (Çekirdek ve Arayüz), `#142` (Ajan 1), `#143` (Ajan 2), `#144` (Ajan 3) · [Duyuru 12](https://github.com/MAKU-VBA-GBT-II/ders/blob/main/Duyuru-12_2026-12-04.md).

Bu belge, üç ajanın Çekirdek (`src/acp_cekirdek.py`, `src/acp_zincir.py`, `src/acp_web.py`) tarafından **tek ve belirsizliksiz** biçimde çağrılması, çıktı/zarf dosyalarının yerleri, çıkış kodları, red zarfı geri gönderme döngüsü ve ajan başına zaman aşımı değerleri için tek referanstır. CSV/JSON alan şemaları için [ortak mesaj sözleşmesi](mesaj-bicimi.md) geçerlidir.

---

## 1. Mimari İlke

1. **Zed ACP v1 üzerinden çağrı:** Çekirdek, ajanları düz Python alt süreci olarak değil `initialize` → `session/new` → `session/prompt` protokolüyle çalıştırır. Her ajan kendi skill'ini (`skills/ajanX-*/SKILL.md`) ve ilgili Python betiğini çalıştırır.
2. **Taşıma kanalı dosyadır:** Ara çıktılar ve `onay`/`red` zarfları repo köküne göre göreceli dosya yollarından okunur. `stdout` yalnızca canlı ilerleme akışı ve terminal/web görünümü içindir; Çekirdek tarafından ayrıştırılmaz.
3. **Güvenlik:** Sıfır API anahtarı, sıfır `.env`, sıfır kişisel veri.

---

## 2. Ortak Çağrı Tablosu

| Ajan | Sorumlu | ACP içinde çağrılan komut | Girdi dosyaları | Üretilen çıktı / zarf dosyaları | Çıkış kodları |
|---|---|---|---|---|---|
| **Ajan 1**<br>*(Toplama)* | Hilal | Tam: `python3 -m src.ajan1.calistir`<br>Red zarfı: `python3 -m src.ajan1.calistir --red <zarf_yolu>`<br>Seçili bayat: `python3 -m src.ajan1.calistir --urun <ÜRÜN> ...`<br>Kapı: `python3 -m src.ajan1.teslim` | • `data/urun-listesi-web.csv`<br>• `data/ajan1-rozet-sozlugu.csv`<br>• `docs/eslesme-tanimlari.md`<br>• *(Redde)* Çekirdek'in ilettiği `runs/<oturum-id>/tur-<n>-red-*.json` | • `data/ajan1-cikti.csv` (19 sütun)<br>• `runs/ajan1/<zaman>.json` | `calistir`: `0` tam başarı, `2` kısmi/başarısız kategori, `1` hata<br>`teslim`: `0` geçti, `1` düştü |
| **Ajan 2**<br>*(Analiz)* | Tuana | `python3 src/ajan2_analiz.py --girdi data/ajan1-cikti.csv --urun_listesi data/urun-listesi-web.csv --siparisler data/siparisler-web.csv --cikti data/ajan2-cikti.json --zarf data/ajan2-zarf.json --fiyat data/ajan2-onerilen-fiyat.csv --iz_klasoru runs/ajan2 --max_geri_gonderme <N>` *(kullanıcı maliyet girdiyse `+ --maliyet <kullanici_maliyet_csv>`; Ajan 3 reddiyle yeniden çalışırken `+ --red_zarfi <zarf_yolu>`)* | • `data/ajan1-cikti.csv`<br>• `data/urun-listesi-web.csv`<br>• `data/siparisler-web.csv`<br>• *(İsteğe bağlı)* kullanıcı maliyet CSV'si (`runs/<oturum-id>/kullanici-maliyet.csv`)<br>• *(Redde)* `runs/<oturum-id>/tur-<n>-red-*.json` | • **Onay:** `data/ajan2-cikti.json`, `data/ajan2-onerilen-fiyat.csv`, `data/ajan2-zarf.json` (`durum: "onay"`, `hedef_ajan: "ajan3"`)<br>• **Red:** yalnız `data/ajan2-zarf.json` (`durum: "red"`, `hedef_ajan: "ajan1"`)<br>• **İz:** `runs/ajan2/<zaman>-<durum>.json` | `0` onay<br>`2` red (`hedef_ajan: "ajan1"`)<br>`1` kullanım / beklenmeyen hata |
| **Ajan 3**<br>*(Denetim)* | Sema | `python3 src/ajan3_denetim.py --girdi data/ajan2-cikti.json --zarf data/ajan2-zarf.json --ajan1 data/ajan1-cikti.csv --ajan1_md5 <cekirdek_md5> --fiyat data/ajan2-onerilen-fiyat.csv --canli_kontrol data/ajan3-canli-kontrol.csv --rapor data/ajan3-ara-rapor.json --nihai_rapor data/ajan3-nihai-rapor.json --cikis_zarf data/ajan3-zarf.json --iz_klasoru runs/ajan3` *(kullanıcı maliyet girdiyse `+ --maliyet <kullanici_maliyet_csv>`)* | • `data/ajan2-cikti.json`<br>• `data/ajan2-zarf.json`<br>• `data/ajan1-cikti.csv` + `--ajan1_md5` *(Çekirdek hesaplar)*<br>• `data/ajan2-onerilen-fiyat.csv`<br>• *(İsteğe bağlı)* kullanıcı maliyet CSV'si (`runs/<oturum-id>/kullanici-maliyet.csv`)<br>• `data/ajan3-canli-kontrol.csv` | • **Onay:** `data/ajan3-nihai-rapor.json` + `data/ajan3-zarf.json` (`durum: "onay"`, `hedef_ajan: null`)<br>• **Red:** `data/ajan3-zarf.json` (`durum: "red"`, `hedef_ajan: "ajan1" \| "ajan2"`)<br>• **Beklemede:** `data/ajan3-ara-rapor.json` (`durum: "beklemede"`)<br>• **İz:** `runs/ajan3/<zaman>-<durum>.json` | `0` onay<br>`2` red<br>`3` beklemede *(eksik fiyat / canlı kontrol)*<br>`1` kullanım / beklenmeyen hata |

> **Windows notu:** Tablodaki komut örnekleri POSIX (`python3 ...`) biçimindedir; Windows'ta `.venv\Scripts` içinde yalnız `python.exe` bulunduğundan Çekirdek (`src/acp_zincir.py`) ve Windows çağrıları `python3` yerine `python` kullanır.

### Çekirdek Devir Kontrolleri ve Ajan 3 Canlı Kontrol Kuralı

- **Ajan 1 → Ajan 2 devri:** Çekirdek, `data/ajan1-cikti.csv` dosyasının varlığını, UTF-8 CSV başlığını ve en az 1 veri satırı içerdiğini doğrular; ayrıca `runs/ajan1/` altındaki son toplama raporunda (`*-red-yanit.json` hariç) `teslim` bölümü varsa `teslim.sonuc == "gecti"` olduğunu kontrol eder (düştüyse eksik veriyi Ajan 2'ye geçirmeden durur) ve ham dosya baytlarının küçük harfli MD5 özetini bağımsız olarak hesaplar.
- **Ajan 2 → Ajan 3 devri:** Çekirdek adım öncesinde eski `data/ajan2-zarf.json` dosyasını temizler; adım sonrasında zarfı `mesaj-bicimi.md` kurallarına göre doğrular ve onayda Ajan 3'e `--ajan1_md5` değerini aktarır.
- **Ajan 3 canlı kontrol zaman kuralı (kritik):** `src/ajan3_denetim.py` içindeki `canli_kontrol_oku` işlevi, `data/ajan3-canli-kontrol.csv` satırlarının `uretim_zamani >= cekilme_zamani` (ve son 72 saat içinde) olmasını ve her ürün için medyana giren en az 3 farklı URL'nin doğrulanmasını zorunlu kılar; aksi durumda `3 (beklemede)` döner. Bu nedenle gerçek uçtan uca koşuda Ajan 3, denetim betiğini çalıştırmadan önce `data/ajan3-canli-kontrol.csv` dosyasını tazeleyerek günceller.

---

## 3. Red Zarfı Akışı ve Geri Gönderme Döngüsü

1. **Zarf konumları:** Ajan 2 `data/ajan2-zarf.json`, Ajan 3 `data/ajan3-zarf.json` dosyasını yazar. Çekirdek her adım öncesinde ilgili zarf/ara rapor dosyalarını temizleyerek eski çıktının sızmasını engeller.
2. **Zarf şeması ([mesaj-bicimi.md](mesaj-bicimi.md)):**
   - `durum`: `"onay"` veya `"red"`
   - `hedef_ajan`: `"ajan1" | "ajan2" | "ajan3" | null` (`onay` ise Ajan 2 için `"ajan3"`, Ajan 3 için `null`)
   - `gerekce`: boş olmayan açıklama metni
   - `sorunlu_alanlar`: alan yolları listesi (`red` için en az 1 eleman, `onay` için `[]`)
3. **Hedef ajana gerekçe iletimi:**
   - `red` döndüğünde Çekirdek zarfı oturum klasörüne arşivler: `runs/<oturum-id>/tur-<n>-red-<kaynak>-to-<hedef>.json`.
   - Hedef ajanı (`ajan1` veya `ajan2`) yeni bir ACP oturumuyla çağırır ve prompt içine **arşivlenen zarf dosyasının repo içi yolunu**, tam `gerekce` metnini ve `sorunlu_alanlar` listesini doğrudan yerleştirir.
   - `hedef_ajan == "ajan1"` ise: Ajan 1 sorunlu ürünleri/veriyi (`--red <zarf_yolu>` veya `--urun`) düzeltir → zincir **Ajan 2 → Ajan 3** olarak devam eder.
   - `hedef_ajan == "ajan2"` ise: Ajan 2 mevcut `data/ajan1-cikti.csv` üzerinden `--red_zarfi <zarf_yolu>` ile analizi/fiyatı düzeltir → **Ajan 3** yeniden denetler.
4. **Üst sınır (`max_geri_gonderme = 2`):** En fazla 2 geri gönderme turuna izin verilir. Üst sınır dolduktan sonra yeniden `red` gelirse Çekirdek çökmeden `red_ust_sinir` durumuyla (CLI çıkış kodu `2`) durur; son gerekçeyi, sorunlu alanları ve tur geçmişini gösterir.
5. **`beklemede` durumu (`çıkış 3`):** Ajan 3 `data/ajan3-ara-rapor.json` (`durum: "beklemede"`) ürettiğinde geri gönderme tetiklenmez; Çekirdek eksik girdiyi kullanıcıya bildirip kontrollü biçimde (CLI çıkış kodu `3`) durur.

---

## 4. Ajan Başına Zaman Aşımı ve Ayar Dosyası

`config.example.json` içinde rol bazlı zaman aşımı ve geri gönderme üst sınırı tanımlanır (`rol_zaman_asimi_saniye` tanımlı değilse `zaman_asimi_saniye` yedek olarak kullanılır):

- `ajan1`: **`600` saniye** (`>= 600 sn`, #113 kararı — Playwright tarama + teslim kapısı)
- `ajan2`: **`300` saniye** (CSV/sipariş analizi + ACP/izin payı; Codex çoklu adım toleransı)
- `ajan3`: **`600` saniye** (bağımsız yeniden hesap + D&R kitaplarıyla artan canlı fiyat kontrolü + ACP/izin payı)
- `max_geri_gonderme`: **`2`**

```json
{
  "ajan": "claude",
  "zaman_asimi_saniye": 120,
  "max_geri_gonderme": 2,
  "rol_zaman_asimi_saniye": {
    "ajan1": 600,
    "ajan2": 300,
    "ajan3": 600
  },
  "ajanlar": {
    "claude": {
      "komut": ["npx", "-y", "@agentclientprotocol/claude-agent-acp"]
    },
    "codex": {
      "komut": ["npx", "-y", "@agentclientprotocol/codex-acp"]
    },
    "vibe": {
      "komut": ["vibe-acp"]
    }
  }
}
```

---

## 5. Birleşik Oturum Kaydı (`runs/<oturum-id>/`)

Tek bir zincir koşusunun tüm izleri `runs/<YYYYAAGG-SSDDSS>-zincir/` klasöründe toplanır:

- `oturum.jsonl`: zaman damgası, `tur`, `rol`, `acp_araci`, maskeli komut/URL, araç durumları (`pending`/`completed`/`failed`) ve kullanıcı izin kararları (`allow_once`/`reject_once`/`cancelled`).
- `ozet.json`: başlangıç/bitiş zamanları, görev, ACP aracı, nihai `durum`, `geri_gonderme_sayisi`, adım listesi, `runs/ajan1|2|3/` alt iz bağlantıları ve üretilen çıktı/zarf dosyalarının MD5 özetleri.
- `tur-<n>-*.json`: her turda oluşan zarf ve ara rapor kopyaları.

---

## 6. Veri Tazeliği Notu

Mevcut `data/ajan1-cikti.csv` dosyası `2026-12-02T19:02:29+03:00` çekim zamanına sahiptir ve **5 Aralık 19:02**'de 72 saatlik geçerlilik sınırını doldurur:
- 5 Aralık 19:02 sonrası mevcut CSV, Ajan 2 ve Ajan 3'ten doğal olarak 72 saat `red` zarfı üretir (geri gönderme döngüsü kaydı için kullanılabilir).
- Başarılı uçtan uca onay koşusu için Ajan 1'in taze veri toplaması gerekir.
