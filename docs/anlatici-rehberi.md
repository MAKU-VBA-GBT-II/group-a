# Final demosu · Anlatıcı rehberi

**Şirket:** Sepetix Analitik (Grup A) · **Görev:** Duyuru-14 / Duyuru-15 · **Sunum:** 31 Aralık 2026 Perşembe

Duyuru 15 ile rastgele anlatıcı seçimi kalktı: **Çekirdek (`Ali Haydar Polat`)** grubun sözcüsüdür ve programın tamamını baştan sona anlatır; **her ajan sahibi kendi ajanını** (ne alıyor, ne yapıyor, ne veriyor) kendi cümleleriyle anlatır. Bu rehber hem sözcünün tüm akışı özetlemesi hem de sunum öncesi ortak prova içindir: her bölümde **1 dakikalık anlatım**, **gösterilecek dosya** ve **sorulabilecek sorular** var. Kurulum adımları, görev metni ve demo akışı PM'in demo planındadır; burada yalnız anlatım vardır.

Kaynaklar: [ortak çağrı sözleşmesi](cagri-sozlesmesi.md), [ortak mesaj biçimi](mesaj-bicimi.md), [ACP Çekirdeği](acp-cekirdek.md), [eşleşme tanımları](eslesme-tanimlari.md), `skills/ajan*-*/SKILL.md`.

---

## 0. Herkesin bilmesi gereken 30 saniye

Sepetix Analitik bir e-ticaret şirketi. Sistem rakip sitelerden fiyat toplar (**Ajan 1**), bunları kendi liste fiyatlarımız ve sipariş verimizle karşılaştırıp öneri üretir (**Ajan 2**), sonra her şeyi bağımsız olarak yeniden hesaplayıp kâr eşiğine göre onaylar ya da geri gönderir (**Ajan 3**). Üçünü **Çekirdek** sırayla çağırır. Ajanlar birbirine doğrudan mesaj atmaz: her biri çıktısını ve kararını (**zarf**) dosyaya yazar, Çekirdek dosyayı okuyup bir sonrakini çağırır. Bir ajan sorun bulursa zarfına `red` ve düzeltecek ajanı yazar; Çekirdek o ajanı gerekçeyle yeniden çağırır. Bu **geri gönderme** en fazla 2 kez olur.

```
Ajan 1 (toplama) ──CSV──▶ Ajan 2 (analiz) ──JSON──▶ Ajan 3 (denetim) ──▶ onay / nihai rapor
     ▲                        │      ▲                     │
     └──── red (ajan1) ───────┘      └──── red (ajan2) ────┤
     └──────────────────── red (ajan1) ────────────────────┘
```

---

## 1. Çekirdek ve arayüz (Ali, Ebru)

**1 dakikada:**
- Çekirdek (`src/acp_cekirdek.py`, `src/acp_zincir.py`, `src/acp_web.py`) seçilen aracı (Claude Code, Codex ya da Mistral Vibe) **Zed ACP v1** ile alt süreç olarak başlatır: `initialize` → `session/new` → `session/prompt`. Her ajan ayrı bir ACP oturumunda kendi skill'ini ve betiğini çalıştırır.
- **Taşıma kanalı dosyadır.** Ekrandaki akış yalnız ilerleme içindir; karar `data/ajan2-zarf.json` ve `data/ajan3-zarf.json` dosyalarından okunur.
- **Devir kontrolleri:** Ajan 1 → Ajan 2 geçişinde Çekirdek tabloyu, Ajan 1'in teslim kapısının `gecti` olduğunu ve dosyanın MD5'ini kendisi hesaplar; bu MD5'i Ajan 3'e verir. Her adımdan önce eski zarfları siler ki eski çıktı sızmasın.
- **Red gelince:** Zarfı `runs/<oturum>/tur-<n>-red-<kaynak>-to-<hedef>.json` olarak arşivler, hedef ajanı yeni oturumla gerekçe ve sorunlu alanlarla çağırır. Ajan 1 düzeltirse zincir Ajan 2'den, Ajan 2 düzeltirse Ajan 3'ten devam eder.
- **Üst sınır:** `max_geri_gonderme = 2`. Sonra yine red gelirse çökmeden `red_ust_sinir` ile durur.
- **Çıkış kodları (zincir):** `0` onay · `2` üst sınır aşıldı · `3` Ajan 3 beklemede (eksik girdi) · `1` hata.
- **Zaman aşımı:** Ajan 1 600 sn (tarayıcıyla toplama), Ajan 2 300 sn, Ajan 3 600 sn (`config.example.json`). Ajan 2'ninki Codex koşusunda 180 sn yetmeyince 300'e çıkarıldı (`docs/coklu-arac-testi.md`); Ajan 3'ünki D&R kitaplarının eklediği canlı kontrol sayfaları nedeniyle 600 sn'ye yükseltildi.
- **Araçtan bağımsız:** Aynı zincir Claude Code ve Codex ile gerçekten koşuldu, ikisi de `onay` (`docs/coklu-arac-testi.md`); Mistral Vibe ayarda hazır. Araç oturumu açık değilse (ör. `-32000`) Çekirdek hatanın açıklamasını da gösterir.
- **Kurulum (`baslat.py`):** İzole `.venv`, paketler, Chromium; Çekirdek ajan sürecine `.venv`'i `PATH`'in başına ve `PYTHONUTF8=1`'i verir. Böylece her işletim sisteminde `python` `.venv`'dekidir ve Türkçe karakter Windows konsolunu çökertmez.
- **Rol sınırı (`#177`):** `build_prompt` her ajana yalnızca kendi betiğini çalıştırmasını, başka ajanın betiğini çağırmamasını ve red döngüsünü yalnız Çekirdek'e bırakmasını kesin kural olarak iletir.
- **İsteğe bağlı maliyet girişi (`#184`) ve `max_geri_gonderme` (`#186`):** Sabit `%70` uydurma maliyet dosyası (`data/ajan3-maliyet-gercek-urunler.csv`) kaldırıldı. Kullanıcı isterse web arayüzünden boş şablonu indirip (`/api/maliyet-sablonu`) maliyet CSV yükleyebilir veya terminalde `--zincir --maliyet <dosya.csv>` verebilir; Çekirdek bu dosyayı oturuma arşivleyip hem Ajan 2'ye hem Ajan 3'e `--maliyet` ile aktarır (verilmezse göndermez). Ajan 2'ye her çağrıda `--max_geri_gonderme <N>` geçirilir.
- **Arayüzün 4 kartı:** iş girişi, araç seçimi ve isteğe bağlı maliyet CSV yükleme / şablon indirme · canlı ilerleme (adım, tur, geri gönderme sayacı) · izin onay ekranı · üç yönlü karar tablosu (**Artır** / **Koru** / **Düşür** / **Veri Topla**, mevcut ve önerilen fiyat yan yana, `#185`), nihai / `beklemede` ara raporu ve oturum özeti.

**Gösterilecek:** Arayüzde geri gönderme sayacı; `runs/<oturum>/ozet.json` (`durum`, `geri_gonderme_sayisi`, `adimlar`) ve `oturum.jsonl` (her ACP mesajı, araç çağrıları).

**Sorulabilir:** *Neden dosya üzerinden?* Ekran çıktısı araçtan araca değişir; dosya ve şema değişmez, denetlenebilir. · *Neden üst sınır 2?* Aynı hatada sonsuz döngüyü ve abonelik tüketimini önlemek; 2 tur gerçek düzeltmeye yetiyor. · *API anahtarı nerede?* Yok; araç kendi yerel oturumunu kullanır, Çekirdek anahtar ortam değişkenlerini alt sürece geçirmez.

---

## 2. Ajan 1 · Toplama (Hilal)

**1 dakikada:**
- **Kaynaklar:** Gratis (Nemlendirici, Şampuan, Parfüm, Güneş Kremi, Ruj), IKEA ve Bauhaus (Masa Lambası), D&R (Roman, Deneme, Şiir Kitabı, Çocuk Kitabı). Her site için `robots.txt`, kullanım koşulları ve tarayıcı gerekip gerekmediği kontrol edildi (`docs/oneri.md`).
- **Alma (`ajan1-alma`):** Playwright ile kategori sayfaları; robots.txt'ye, Crawl-delay'e, 429 ve zaman aşımına uyarak bekler; kategori başına en fazla 100 ürün. Bauhaus'ta kaydırma servisi robots.txt'de yasak olduğu için `?sayfa=5` ile tek istek.
- **İşleme (`ajan1-isleme`):** Karşılaştırma fiyatı **herkesin şartsız ödediği fiyat**tır. Kart/üyelik fiyatı ("Gold&Platinum Özel Fiyat") yalnız rapora gider. Gratis'in "Kampanya Fiyatı" kutusu sepette kartsız uygulandığı doğrulandığı için şartsız sayılır (`fiyat_turu = kampanya`). Eşleşme ürünün işlevine göre; çoklu paket ve fiyat bandı dışı satırlar silinmez, `elendi` ile işaretlenir. **Bant rakibin normal fiyatıyla** (liste fiyatımızın 0,3–3 katı): geçici kampanya ürünün türünü değiştirmez; Ajan 2 ve Ajan 3 de aynı kuralı kullanır.
- **Teslim (`ajan1-teslim`):** Göndermeden önce tabloyu Ajan 2'nin kendi kontrol fonksiyonundan geçirir. **24 saat tazelik kapısı:** eski ürünleri bir kez yeniden toplar. Eksik ürün, eksik kaynak (iki siteli üründe bir site düşerse) ve şüpheli satır düşüşü teslimi durdurur. MD5'i ve 72 saatin dolacağı zamanı rapora yazar; teslimden geçen tablonun özetini **fiyat hafızasına** ekler.
- **Red gelince:** `--red <zarf>` yalnız sorunlu ürünleri yeniden toplar; her alan için sonucu (`duzeltildi`, `degismedi` …) `runs/ajan1/<zaman>-red-yanit.json`'a yazar.

**Gösterilecek:** `data/ajan1-cikti.csv` (19 sütun; `urun_url`, `cekilme_zamani`, `arac = playwright`), `runs/ajan1/<zaman>.json` (açılan sayfalar, elenenler, teslim sonucu), `python -m src.ajan1.gecmis --ozet` (Gratis'in kampanyaya ne zaman girdiği; `--reel` ile fiyat düzeyi TÜİK TÜFE'ye göre düzeltilmiş).

**Sorulabilir:** *Site engellerse?* Ajan 1 bekleme kurallarına uyar; yine gelmezse o sitenin eski satırları korunur, teslim kapısı bayat veriyi geçirmez ve zincir gerekçesiyle durur. · *Neden 24 saat, Ajan 2'de 72?* Aradaki 48 saat Ajan 2 ve 3'ün işleme payı. · *Kampanya Fiyatı'nın şartsız olduğunu nereden biliyorsunuz?* Gizli pencerede şart yok; Gratis Kart'sız hesapla sepette %60 indirim uygulandı (skill'in 12 Aralık karar kaydı).

---

## 3. Ajan 2 · Analiz (Tuana)

**1 dakikada:**
- **Alma (`ajan2-alma`):** 19 sütun ve sırası, zorunlu alanlar, izinli değerler, fiyat biçimi, fiyat izi (`ham_fiyat_metni` = karşılaştırma fiyatı), adresler, **72 saat kuralı** (`0 ≤ referans − cekilme_zamani ≤ 72 saat`). Tek satır bile düşerse girdinin tamamı `red → ajan1`; hatalı her alan `satir[<n>].<alan>` yoluyla yazılır.
- **İşleme (`ajan2-isleme`):** **Normal fiyat normal fiyatla:** bant ve rakip medyanı rakibin liste fiyatıyla; geçici indirim karşılaştırmaya girmez, ürün başına `kampanya_notu` olarak ayrı raporlanır (kaç rakip indirimde, ortalama indirim, indirimli medyan) ve öneri gerekçesinin sonuna not düşülür. **Aynı boy kuralı (#183):** Ürün listesinde boyu yazılı ürünlerde (`50 ml`, `300 ml`) yalnız aynı boydaki rakiplerden medyan alınır (`l→ml`, `kg→gr`, `ml` ile `gr` karışmaz; en az `ASGARI_AYNI_BOY_RAKIP = 3` rakip yoksa `veri_topla`). Elenmeyen satırlardan rakip medyanı; `fiyat_farki_yuzde = 100 × (bizim − medyan) / medyan`; siparişlerden satış adedi ve ciro (yalnız `Teslim Edildi`); fark–adet ve fark–ciro Pearson.
- **Öneri:** Medyan yoksa ya da Masa Lambası ise `veri_topla`; fark %10'dan büyükse `kampanya_test_et` (düşür), −%10'dan küçükse `fiyati_artir` (artır, rakip medyanına kadar); arada `fiyati_koru` (#185). Maliyet girilmediyse `kar_durumu = maliyet_eksik`; girildiyse `denetim_bekliyor` (#184) — kâr kararı Ajan 3'ün.
- **Teslim (`ajan2-teslim`):** `data/ajan2-cikti.json`, `data/ajan2-onerilen-fiyat.csv` (önerilen fiyat kaynağı izlenen bir sayı: liste fiyatımız ya da rakip medyanı), `data/ajan2-zarf.json`. Ajan 3 `red → ajan2` verirse `--red_zarfi` ile düzeltir; doğrudan liste fiyatına dönmek yerine `(son reddedilen + liste) ÷ 2` (yarım kuruş yukarı) ara fiyatını dener (#186), geri gönderme hakkı biterse liste fiyatını korur.
- **Çıkış:** `0` onay (`hedef_ajan: ajan3`) · `2` red (`hedef_ajan: ajan1`) · `1` hata.

**Gösterilecek:** `data/ajan2-zarf.json`, `runs/ajan2/<zaman>-red.json` (7 Aralık: 72 saat reddi), `data/ajan2-cikti.json` içinde bir ürünün `kaynaklar` listesi.

**Sorulabilir:** *Gratis %60 kampanyadayken neden fiyat düşürmüyoruz?* Kampanya geçici; bizim kalıcı liste fiyatımız rakibin normal fiyatıyla kıyaslanır, kampanya `kampanya_notu`'nda görünür. Eski kuralla Parfüm için 519,50 TL önerilirdi, birim maliyet 900 TL. · *Her sayının kaynağı nerede?* JSON'daki `kaynaklar`: alan, kaynak dosya/adres, seçim, üretim zamanı. · *Neden %10 eşiği?* Ajan 2'nin kararı (`KAMPANYA_ESIGI`), skill'de ve testlerde sabit.

---

## 4. Ajan 3 · Denetim (Sema)

**1 dakikada:**
- **Alma (`ajan3-alma`):** Ajan 1 CSV'sinin MD5'i Çekirdek'in verdiğiyle aynı mı; 72 saat kendi denetim anına göre; Ajan 2 zarfı `onay` ve `hedef_ajan = ajan3` mı.
- **İşleme (`ajan3-isleme`):** Ajan 2'nin kodunu kullanmadan her şeyi **ham dosyalardan yeniden hesaplar** (medyan, fark, satış, Pearson, kaynak kayıtları); bant ve medyan Ajan 2 ile aynı kuralla, rakibin normal fiyatıyla; boyu yazılı üründe (Şampuan 300 ml, Parfüm 50 ml…) yalnız aynı boydaki rakiplerle (#183), aynı boyda 3'ten az rakip varsa `veri_topla` şart. **Canlı kontrol:** Her ürün için medyana giren en az 3 rakip sayfası tarayıcıda yeniden açılır, sayfada görünen fiyat tablodakiyle karşılaştırılır (kampanya varsa kampanya fiyatı); kayıt `uretim_zamani ≥ cekilme_zamani` olmalı.
- **Kâr eşiği:** Maliyeti kullanıcı girer (#184). Girilen ürün için birim kâr = önerilen fiyat − birim maliyet, 0 TL'nin üstünde olmalı; değilse `red → ajan2` ve mesaj reddedilen fiyatı ve nedeni sayıyla yazar (#186). Maliyet girilmediyse Ajan 3 diğer kontrolleri yapıp onaylar ve rapora "Maliyet girilmedi, kârlılık denetlenmedi." yazar, TL kâr göstermez. **Ara fiyat (#186):** Ajan 2 reddedilen fiyat ile liste fiyatının ortasını önerirse Ajan 3 onu aynı kurallarla denetler ve ortanın doğru hesaplandığına bakar. Fiyat dosyası ya da canlı kontrol eksikse `beklemede` (zarf yazılmaz).
- **Kime geri gönderir:** Veri yanlışsa (ör. sayfadaki fiyat tablodakinden farklı) `ajan1`; analiz ya da önerilen fiyat yanlışsa `ajan2`.
- **Çıkış:** `0` onay (`hedef_ajan: null`, nihai rapor) · `2` red · `3` beklemede · `1` hata. Maliyet girilmediyse rapor ve zarf bunu yazar; `sentetik_test` kaynaklı maliyette sentetik olduğu da ayrıca yazılır.

**Gösterilecek:** `data/ajan3-nihai-rapor.json` (ürün başına fiyat, karar, karşılaştırılan boy ve rakip sayısı; maliyet girildiyse kâr; karara bağlanmayan ürünler), `data/ajan3-canli-kontrol.csv`, `runs/20261209-180206-zincir/tur-3-red-ajan3-to-ajan2.json` (Parfüm: 899 − 900 = −1 TL).

**Sorulabilir:** *Ajan 2'ye neden güvenmiyor?* Denetçi bağımsız olmalı; aynı kodu kullansaydı aynı hatayı onaylardı. · *Masa Lambası neden karara bağlanmıyor?* Liste fiyatımız 399 TL'de kaldığı için örneklem yanlı (eşleşme tanımları, karar 5); Ajan 2 `veri_topla` diyor.

---

## 5. Ortak mesaj biçimi (herkes)

- **Ajan 1 → Ajan 2:** UTF-8 CSV, 19 sütun; her fiyatın kaynağı `urun_url`, zamanı `cekilme_zamani`.
- **Ajan 2 → Ajan 3:** JSON; ürün başına medyan, fark, satış, öneri ve `kaynaklar`.
- **Zarf (dört alan):** `durum` (`onay`/`red`), `hedef_ajan` (`ajan1`/`ajan2`/`ajan3`/`null`), `gerekce` (boş olamaz), `sorunlu_alanlar` (ör. `satir[2].cekilme_zamani`, `urunler[0].rakip_medyan_fiyati`; onayda boş).

---

## 6. Gerçek oturum kayıtları (canlı koşu aksarsa bunlar açılır)

| Oturum | Ne gösterir | Sonuç |
|---|---|---|
| `runs/20261207-174045-zincir/` | Ajan 2 → Ajan 1 geri gönderme: 2 Aralık tablosu 72 saati geçmiş, Ajan 1 canlı yeniden topladı | `onay`, geri gönderme 1 |
| `runs/20261207-175111-zincir/` | Geri göndermesiz temiz zincir | `onay`, geri gönderme 0 |
| `runs/20261209-180206-zincir/` | Ajan 3 → Ajan 2 geri gönderme: Parfüm maliyeti 900 TL, önerilen fiyat 899 TL | `onay`, geri gönderme 1 |
| `runs/20261217-180333-zincir/` | **Codex** ile rol sınırı düzeltmeli temiz uçtan uca koşu (ikinci ACP aracı, `#177`), 446 sn, 32 araç çağrısı, 0 rol ihlali | `onay`, geri gönderme 1 |
| `runs/20261217-181143-zincir/` | Yerel web arayüzünde canlı izin onaylı **Claude** koşusu (`#178`), 24/24 `izin_istendi`/`izin_yaniti` (`allow_once`), 0 rol ihlali | `onay`, geri gönderme 1 |
| `runs/20261224-194536-zincir/` | Windows 11 temiz klasör `onay` provası (`#176`, PR `#182`, `tests/test-log.md`) | `onay`, geri gönderme 1 |
| `runs/20261228-180621-zincir/` | Güncel 4 site / 1058 satır (**D&R 4 kitap** + Şampuan 200 kart derin toplama), `#183` aynı boy, `#184` maliyetsiz onay, `#185` 4 karar türü, `neden.py` ve `#198` açık modül izi (`claude`) | `onay`, geri gönderme 0 |
| `runs/20261228-181843-zincir/` | `#186` canlı ara fiyat (`Parfüm` `799 → RED → 999 TL → ONAY`, maliyet `850 TL`, `denenen_fiyatlar_tl: [799.0, 999.0]`) | `onay`, geri gönderme 1 |
| `runs/20261228-182122-zincir/` | Güncel `data/` senkron kullanıcı maliyetli temiz onay (5 kozmetik + 4 D&R kitap pozitif kârla onaylı, `#184`/`#185`) | `onay`, geri gönderme 0 |

Her oturumda: `ozet.json` (durum ve adımlar), `oturum.jsonl` (araç izleri), `tur-<n>-…` dosyaları (o turun zarfı).

---

Üretim: Claude. Prompt özeti: "Duyuru-14 §6'daki rastgele anlatıcı için, repodaki sözleşme ve skill belgelerinden Çekirdek ve 3 ajan için kısa anlatım, gösterilecek dosya ve olası sorular içeren ortak bir rehber yaz."
