# Sepetix Analitik ACP Çekirdeği

İnşa Haftası 1 (`#113`) ve İnşa Haftası 2 (`#141`). Çekirdek ayardan seçilen Zed ACP aracını alt süreç olarak başlatır; hem tek ajan demosunu hem de **Ajan 1 → Ajan 2 → Ajan 3** uçtan uca zincirini, 2 tur üst limitli geri gönderme döngüsünü, izin onay ekranını ve birleşik oturum kaydını çalıştırır. Bağlantı Zed ACP v1 ve satır başına bir JSON-RPC 2.0 iletisi ile `stdin`/`stdout` üzerinden kurulur (`initialize` → `session/new` → `session/prompt`).

Üç ajanın ortak çağrı komutları, çıktı/zarf dosyaları, çıkış kodları, red zarfı akışı ve zaman aşımı kuralları [ortak çağrı sözleşmesinde](cagri-sozlesmesi.md) tanımlıdır.

## İlk çalıştırma (tek ajan demo, zincir ve web arayüzü)

macOS veya Linux terminalinde Python 3.10+ ve Node.js 22+ gerekir. Örnek ayar Claude Agent ACP adaptörünü `0.113.0` sürümüne sabitler. İlk `npx` çağrısı adaptörü indirebilir. Claude Code'daki yerel hesabınızla oturum açıp `claude auth status` ile kontrol edin. Çekirdek bilinen API anahtarı ve oturum belirteci ortam değişkenlerini alt sürece aktarmaz. Yerel oturumun erişebildiği komut ve dosyalar için adaptörün kendi izin kuralları geçerlidir.

Windows üzerinde boru yazımı (`threading` ile) ve süreç kapatma (`os.name == "nt"`) desteği PR `#147` katkısıyla eklendi. Etkileşimli terminal izin seçimi (`choose_permission`) POSIX `select` kullandığı için Windows'ta doğrudan `None` döner; Windows kullanıcıları etkileşimli izin onayı için yerel web arayüzünü (`python3 src/acp_cekirdek.py --web`) veya WSL ortamını kullanmalıdır. Node.js 22+ ve yerel oturum açılmış Claude Code CLI gereksinimleri tüm platformlar için geçerlidir.

Repo kökünde çalıştırın.

```sh
python3 src/acp_cekirdek.py --demo --log /tmp/sepetix-acp-demo.jsonl
```

**Üç ajanlık zinciri terminalden çalıştırma (`--zincir`):**

```sh
python3 src/acp_cekirdek.py --zincir --gorev "Gratis ve IKEA verilerini topla, analiz et ve denetle"
```

**Yerel web arayüzü ile çalıştırma (`--web`):**

```sh
python3 src/acp_cekirdek.py --web --port 8765
```

Tarayıcıda `http://127.0.0.1:8765` adresi açılır. Arayüz dört bileşeni sunar: (1) iş girişi ve Zed ACP araç seçimi, (2) canlı ilerleme (`Ajan 1 → Ajan 2 → Ajan 3`, geri gönderme tur sayısı, canlı yanıt/araç akışı), (3) tek tıkla izin onay/red ekranı ve (4) son sonuç ile `runs/<oturum-id>/` birleşik oturum özeti.

Demo Claude'dan `docs/oneri.md` içindeki satırları gerçekten saymasını ister. Kendi göreviniz için `--demo` yerine `--prompt "sorunuz"` veya tam zincir için `--zincir --gorev "..."` kullanın. Çalışma dizinini `--cwd` ile seçebilirsiniz. Her çalıştırma için yeni bir kayıt yolu veya `--oturum-klasoru` kullanın. Zincir modunda çıkış kodları: `0` onay, `2` geri gönderme üst sınırı aşıldı, `3` Ajan 3 `beklemede` (eksik girdi), `1` hata.

Araç değiştirmek için `config.example.json` dosyasının yerel bir kopyasında `ajanlar` altına yeni kayıt ekleyin, `ajan` (veya `--ajan` / web arayüzündeki seçici) ile seçin ve `--config` ile verin. `komut` program ve argümanların JSON dizisidir; yeni bir kabuk üzerinden yorumlanmaz. `rol_zaman_asimi_saniye` her ajan için (`ajan1: 600`, `ajan2: 180`, `ajan3: 300`) protokol isteği başına zaman aşımını, `max_geri_gonderme` (varsayılan `2`) geri gönderme üst sınırını belirler; rol bazlı değer verilmezse `zaman_asimi_saniye` kullanılır. Seçilen araç ACP v1 ve bu istemciyle uyumlu yerel giriş akışı sunmalıdır.

## İzin denemesi

Claude varsayılan politikasıyla bazı işlemler için izin istemeyebilir. Aynı güvenli komutla menüyü tekrar görmek için geçici bir deneme çalışma kopyasında Claude'un `.claude/settings.local.json` ayarına şu kuralı ekleyin. Mevcut bir dosyada diğer ayarları koruyun. Yerel ayar dosyasını repoya eklemeyin.

```json
{"permissions":{"ask":["Bash"]}}
```

Etkileşimli terminalde demoyu çalıştırın. İzin isteğinde adaptörün araç/komut ayrıntılarını inceleyip “Bir kez izin ver” veya “Bir kez reddet” seçeneğini seçin. Çekirdek kalıcı izin seçeneklerini sunmaz. Boş ya da geçersiz seçimde veya etkileşimli giriş yoksa izin isteği iptal edilir. İsteğin zaman sınırı aşılırsa tur hata ile biter ve alt süreç kapatılır.

## Oturum izi

Kayıt UTF-8 JSONL'dir. UTC zaman damgalarıyla protokol aşamalarını, araç sırası/türü/durumunu ve izin kararını kaydeder. Adaptör rawInput.command veya rawInput.url bildirdiğinde izin ve araç olayları maskelenmiş komut/URL içerir. Python çağrısının ilk argümanı src/ veya tests/ altında basit bir göreli .py yolu ise günlükte betik adı görünür. Mutlak yollar ve .. bileşenleri maskelenir. Bilinen komut adı ve güvenli argümanlar görünür; serbest argümanlar maskelenir. Web adresinde şema, sunucu ve port görünür. Ürün adresinin tamamı Ajan 1 CSV'sinde izlenir. Eksik alanlar uydurulmaz; aynı çağrının durum güncellemeleri son bilinen bilgiyi taşır. Sabit salt okunur demo komutu tam yazılır. Canlı terminalde kullanıcının incelemesi için ajan metni ve izin ayrıntıları görünür.

27 Kasım 2026 tarihli gerçek Claude Code Pro oturumu kayıtları:

- [Onay denemesi](../runs/insa1-claude-demo-onay.jsonl) — Bash için tek seferlik izin seçildi, komut `completed` durumuna geçti. Canlı yanıtta 114 satır döndü.
- [Red denemesi](../runs/insa1-claude-demo-red.jsonl) — Aynı komut reddedildi ve araç durumu `failed` oldu. ACP turu sonuç mesajıyla kapandı.

Kayıt aracı Python ACP istemcisi ve Claude Agent ACP adaptörü. Claude'a verilen demo görevi özeti: Bash ile `docs/oneri.md` satırlarını salt okunur komutla bir kez say ve sayıyı bildir. Çekirdek ve testlerin üretim aracı Codex. Codex görev özeti: Duyuru 11 için ayarlanabilir tek ajan ACP istemcisini, canlı izin akışını, güvenli oturum izi ve testleri geliştir.

## Test komutları

```sh
python3 -m unittest discover -s tests -p 'test_acp_cekirdek.py' -v
python3 -m unittest discover -s tests -p 'test_acp_zincir.py' -v
python3 -m pip install -r requirements.txt
python3 src/dq_test_g2.py
```

İlk iki komut mock ACP alt süreçleriyle tek-ajan istemcisini, 3 ajanlık zinciri, geri gönderme döngüsünü (`max_geri_gonderme`), zaman aşımlarını, `beklemede` durumunu ve yerel web arayüzünü doğrular. Simülasyon testi ayrı çalışır. Kod ve varsayılan veri dosyaları simülasyon tarafında değiştirilmedi.

## Bağımsız doğrulama — 28 Kasım 2026

Ebru'nun Windows ortamında `python -m unittest discover -s tests -p 'test_acp_cekirdek.py' -v` komutu çalıştırıldı (Python 3.15.0). 11 test başladı; sonuç `FAILED (errors=20)` oldu. Windows'ta `select.select` anonim pipe üzerinde `WinError 10038` veriyor; hata temizliği sırasında `os.killpg` bulunmadığı için ayrıca `AttributeError` oluşuyor. Bu nedenle mock onay ve ret testleri izin kararına ulaşmadı; bu koşu başarılı izin testi kanıtı değildir.

Kurulum ve gerçek ret/onay tekrarı da tamamlanamadı: ortamda Node.js/`npx` ve Claude CLI yok; WSL komutu mevcut olsa da Linux dağıtımı kurulu değil. `claude auth status` çalıştırılamadı ve bu ortamda Claude oturumu doğrulanamadı. Mevcut başarılı Claude oturum kayıtları [Ali'nin 27 Kasım kayıtlarıdır](../runs/insa1-claude-demo-onay.jsonl); bunlar Ebru'nun bağımsız tekrarı değildir. Windows doğrulaması için ayrıca Windows pipe/süreç desteği gerekir; gerçek tekrar bu belgedeki macOS/Linux, Python 3.10+, Node.js 22+ ve yetkili, oturum açmış Claude Code hesabı önkoşullarıyla yapılmalıdır.

### Bağımsız Windows doğrulaması — 5 Aralık 2026

Güncel `main` (`d0b353c`, ACP zinciri ve web arayüzü dahil) üzerinde Windows 11 Pro 10.0.26300 ve Python 3.15.0 ile:

- `python -m unittest discover -s tests -p "test_acp_*.py" -v` — **23 test geçti**.
- `python src/acp_cekirdek.py --web --port 8765` — yerel sunucu `http://127.0.0.1:8765` adresinde başladı ve arayüz tarayıcıda açıldı. İş girişi/ACP aracı, canlı ilerleme ve son sonuç bölümleri görüntülendi.

Bu kontrol web arayüzünün Windows'ta başlatılıp tarayıcıda yüklendiğini doğrular; Claude ACP oturumu başlatılmadığından gerçek ajan zinciri, izin isteği ve uçtan uca oturum kaydı doğrulaması değildir. Gerçek ACP koşuları için yerel Claude oturumu ve Node.js/`npx` gereklidir.

Resmî kaynaklar: [Zed ACP v1](https://agentclientprotocol.com/protocol/v1/overview), [araç ve izin istekleri](https://agentclientprotocol.com/protocol/v1/tool-calls), [Claude Agent ACP](https://github.com/agentclientprotocol/claude-agent-acp).

Üretim: Codex — prompt özeti: #118 incelemesine göre demo dışındaki araç çağrılarını hassas değerleri maskeleyerek izle ve Windows kapsamını açıkla.
