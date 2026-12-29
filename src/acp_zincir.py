"""Üç ajanlık (Ajan 1 → Ajan 2 → Ajan 3) Zed ACP zinciri, geri gönderme ve birleşik oturum kaydı."""
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys

from src.acp_cekirdek import (
    ACPClient,
    ACPError,
    choose_permission,
    load_chain_config,
    local_login_environment,
    popen_session_kwargs,
    private_log,
    resolve_command,
)

ROLES = ("ajan1", "ajan2", "ajan3")

AJAN1_CSV = Path("data/ajan1-cikti.csv")
AJAN2_JSON = Path("data/ajan2-cikti.json")
AJAN2_ZARF = Path("data/ajan2-zarf.json")
AJAN2_FIYAT = Path("data/ajan2-onerilen-fiyat.csv")
AJAN3_ARA_RAPOR = Path("data/ajan3-ara-rapor.json")
AJAN3_NIHAI_RAPOR = Path("data/ajan3-nihai-rapor.json")
AJAN3_ZARF = Path("data/ajan3-zarf.json")


def _python_command():
    return "python" if sys.platform.startswith("win") else "python3"


AJAN3_CANLI = Path("data/ajan3-canli-kontrol.csv")
MALIYET_SUTUNLARI = ("urun", "birim_maliyet_tl", "kaynak", "uretim_zamani")
TR_TZ = timezone(timedelta(hours=3))
DEFAULT_TEMPLATE_PRODUCTS = (
    "Nemlendirici",
    "Şampuan",
    "Parfüm",
    "Güneş Kremi",
    "Ruj",
    "Masa Lambası",
    "Roman",
    "Deneme",
    "Şiir Kitabı",
    "Çocuk Kitabı",
)


def build_cost_template_csv(cwd=None):
    """Kullanıcının doldurması için birim_maliyet_tl alanı boş CSV şablonu üret."""
    now_iso = datetime.now(TR_TZ).replace(microsecond=0).isoformat()
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(MALIYET_SUTUNLARI)
    for urun in DEFAULT_TEMPLATE_PRODUCTS:
        writer.writerow([urun, "", "kullanici_girisi", now_iso])
    return buf.getvalue()


def normalize_cost_csv_text(text):
    """Kullanıcının yüklediği maliyet CSV metnini doğrula ve temiz UTF-8 LF CSV döndür."""
    if not isinstance(text, str):
        raise ACPError("Maliyet CSV içeriği metin olmalıdır.")
    cleaned = text.lstrip("\ufeff")
    if not cleaned.strip():
        raise ACPError("Maliyet CSV dosyası boş.")
    try:
        reader = csv.DictReader(io.StringIO(cleaned))
        fields = [f.strip() for f in (reader.fieldnames or []) if isinstance(f, str)]
        if not set(MALIYET_SUTUNLARI) <= set(fields):
            raise ACPError(
                "Maliyet CSV başlığı en az urun, birim_maliyet_tl, kaynak, uretim_zamani sütunlarını içermelidir."
            )
        rows = list(reader)
    except csv.Error:
        raise ACPError("Maliyet CSV biçimi geçersiz.") from None

    now_iso = datetime.now(TR_TZ).replace(microsecond=0).isoformat()
    seen = set()
    valid_rows = []
    for line_no, raw in enumerate(rows, start=2):
        row = {str(k).strip(): (str(v).strip() if v is not None else "") for k, v in raw.items() if k is not None}
        if not any(row.values()):
            continue
        raw_cost = row.get("birim_maliyet_tl", "")
        if not raw_cost:
            continue
        urun = row.get("urun", "")
        if not urun:
            raise ACPError(f"Maliyet CSV satır {line_no}: urun alanı boş olamaz.")
        if urun in seen:
            raise ACPError(f"Maliyet CSV satır {line_no}: yinelenen ürün '{urun}'.")
        try:
            cost_val = Decimal(raw_cost)
        except InvalidOperation:
            raise ACPError(f"Maliyet CSV satır {line_no}: geçersiz birim_maliyet_tl '{raw_cost}'.") from None
        if not cost_val.is_finite() or cost_val < 0:
            raise ACPError(f"Maliyet CSV satır {line_no}: birim_maliyet_tl sonlu ve negatif olmayan sayı olmalıdır.")
        kaynak = row.get("kaynak", "") or "kullanici_girisi"
        uretim_zamani = row.get("uretim_zamani", "") or now_iso
        try:
            parsed_dt = datetime.fromisoformat(uretim_zamani.replace("Z", "+00:00"))
            if parsed_dt.utcoffset() is None:
                raise ValueError
        except ValueError:
            raise ACPError(
                f"Maliyet CSV satır {line_no}: uretim_zamani saat dilimli ISO 8601 olmalıdır."
            ) from None
        seen.add(urun)
        valid_rows.append([urun, f"{cost_val:.2f}", kaynak, uretim_zamani])

    if not valid_rows:
        raise ACPError("Maliyet CSV dosyasında en az bir ürün için geçerli birim_maliyet_tl girilmelidir.")

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(MALIYET_SUTUNLARI)
    writer.writerows(valid_rows)
    return buf.getvalue()


def file_md5(path):
    """Dosyanın ham baytlarından küçük harfli MD5 özetini hesapla."""
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def _relative_posix(path, cwd):
    try:
        return Path(path).resolve().relative_to(Path(cwd).resolve()).as_posix()
    except ValueError:
        return str(path)


def _latest_ajan1_collection_report(cwd):
    folder = Path(cwd) / "runs" / "ajan1"
    if not folder.is_dir():
        return None
    reports = sorted(
        (p for p in folder.glob("*.json") if not p.name.endswith("-red-yanit.json")),
        key=lambda item: (item.stat().st_mtime_ns, item.name),
    )
    return reports[-1] if reports else None


def _latest_ajan1_red_reply(cwd):
    folder = Path(cwd) / "runs" / "ajan1"
    if not folder.is_dir():
        return None
    replies = sorted(
        folder.glob("*-red-yanit.json"),
        key=lambda item: (item.stat().st_mtime_ns, item.name),
    )
    return replies[-1] if replies else None


def validate_ajan1_output(cwd):
    """Ajan 1 CSV çıktısını ve son toplama/teslim kapısı sonucunu doğrula."""
    csv_path = Path(cwd) / AJAN1_CSV
    if not csv_path.is_file():
        raise ACPError("Ajan 1 beklenen çıktı dosyasını (data/ajan1-cikti.csv) üretmedi.")
    try:
        with open(csv_path, encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
    except (OSError, UnicodeDecodeError, csv.Error):
        raise ACPError("Ajan 1 çıktısı (data/ajan1-cikti.csv) UTF-8 CSV olarak okunamadı.") from None
    if not rows:
        raise ACPError("Ajan 1 çıktısı (data/ajan1-cikti.csv) hiç veri satırı içermiyor.")
    rapor_path = _latest_ajan1_collection_report(cwd)
    if rapor_path is not None:
        try:
            rapor = json.loads(rapor_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rapor = None
        if isinstance(rapor, dict):
            teslim = rapor.get("teslim")
            if "baslangic" in rapor and not isinstance(teslim, dict):
                raise ACPError("Ajan 1 teslim kontrolü çalıştırılmadı veya rapora işlenmedi.")
            if isinstance(teslim, dict):
                sonuc = teslim.get("sonuc")
                if sonuc is not None and sonuc != "gecti":
                    sorunlar = [str(s) for s in teslim.get("sorunlar", [])[:3]]
                    detay = "; ".join(sorunlar) if sorunlar else f"sonuc={sonuc}"
                    raise ACPError(f"Ajan 1 teslim kapısı geçemedi ({detay}).")
    return {
        "yol": AJAN1_CSV.as_posix(),
        "md5": file_md5(csv_path),
        "satir": len(rows),
    }


def validate_envelope(path, allowed_targets):
    """Onay/red zarfını docs/mesaj-bicimi.md kurallarına göre doğrula."""
    p = Path(path)
    if not p.is_file():
        raise ACPError(f"Beklenen zarf dosyası bulunamadı: {p.name}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ACPError(f"Zarf geçerli JSON değil: {p.name}") from None
    if not isinstance(data, dict):
        raise ACPError(f"Zarf bir JSON nesnesi olmalı: {p.name}")
    durum = data.get("durum")
    if durum not in ("onay", "red") or durum not in allowed_targets:
        raise ACPError(f"Geçersiz zarf durumu ({durum!r}): {p.name}")
    hedef = data.get("hedef_ajan")
    if hedef not in allowed_targets[durum]:
        raise ACPError(f"Geçersiz hedef_ajan ({hedef!r}) için durum {durum!r}: {p.name}")
    gerekce = data.get("gerekce")
    if not isinstance(gerekce, str) or not gerekce.strip():
        raise ACPError(f"Zarf gerekce alanı boş olamaz: {p.name}")
    alanlar = data.get("sorunlu_alanlar")
    if not isinstance(alanlar, list) or not all(isinstance(a, str) and a for a in alanlar):
        raise ACPError(f"Zarf sorunlu_alanlar metin dizisi olmalı: {p.name}")
    if durum == "red" and not alanlar:
        raise ACPError(f"Red zarfında sorunlu_alanlar boş olamaz: {p.name}")
    if durum == "onay" and alanlar:
        raise ACPError(f"Onay zarfında sorunlu_alanlar boş dizi olmalı: {p.name}")
    return data


def latest_run_trace(cwd, role):
    """runs/<role>/*.json altındaki en son çalışma izinin göreli yolunu bul."""
    folder = Path(cwd) / "runs" / role
    if not folder.is_dir():
        return None
    files = sorted(folder.glob("*.json"), key=lambda item: (item.stat().st_mtime_ns, item.name))
    if not files:
        return None
    return _relative_posix(files[-1], cwd)


def build_prompt(role, gorev, ajan1_info=None, red_info=None, maliyet_yolu=None, max_geri_gonderme=2):
    """Rol, ortak sözleşme ve varsa geri gönderme zarfına göre ACP promptu kur."""
    python = _python_command()
    calistirma_kurali = (
        "Çalıştırma kuralı: Tüm komutları ön planda (`run_in_background: false`) çalıştır ve "
        "tamamen bitip çıktı dosyalarını yazmadan turu sonlandırma; arka plan işi veya "
        "`ScheduleWakeup` kullanma. Komutları `cd` ile sarmadan doğrudan repo kökünden "
        f"`{python} ...` şeklinde çalıştır.\n"
    )
    red_block = ""
    if red_info:
        alanlar_txt = ", ".join(red_info["sorunlu_alanlar"])
        red_block = (
            "\n\n[GERİ GÖNDERME / RED ZARFI]\n"
            f"- Zarf dosyası: {red_info['zarf_yolu']}\n"
            f"- Kaynak ajan: {red_info['kaynak_ajan']}\n"
            f"- Gerekçe: {red_info['gerekce']}\n"
            f"- Sorunlu alanlar: {alanlar_txt}\n"
            "Önce zarf dosyasını okuyup belirtilen sorunları düzelt ve güncel çıktıyı yeniden üret."
        )

    if role == "ajan1":
        if red_info:
            toplama_komutu = (
                f"1) Red zarfıyla yeniden toplama için `{python} -m src.ajan1.calistir --red {red_info['zarf_yolu']}` "
                "(gerekirse seçili ürünler için `--urun <ÜRÜN> ...`)\n"
            )
        else:
            toplama_komutu = (
                f"1) Tam toplama için `{python} -m src.ajan1.calistir` (veya seçili/bayat ürünler için "
                f"`{python} -m src.ajan1.calistir --urun <ÜRÜN> ...`)\n"
            )
        rol_siniri = (
            "Rol sınırı (KESİN KURAL): Yalnızca kendi rolüne (Ajan 1) ait `src.ajan1.calistir` ve "
            "`src.ajan1.teslim` betiklerini çalıştırıp `data/ajan1-cikti.csv` ve `runs/ajan1/` çıktısını "
            "yazarak turu hemen bitir. `src/ajan2_analiz.py`, `src/ajan3_denetim.py` veya başka ajanlara "
            "ait betikleri ASLA çağırma; başka ajanların çıktı/zarf dosyalarına dokunma ve proje kaynak "
            "kodunu değiştirme. Red veya geri gönderme akışını yalnızca Çekirdek yönetir.\n"
        )
        return (
            f"Görev: {gorev}\n"
            "Rolün: Ajan 1 (Toplama).\n"
            "skills/ajan1-alma/SKILL.md, skills/ajan1-isleme/SKILL.md, skills/ajan1-teslim/SKILL.md "
            "ve docs/cagri-sozlesmesi.md kurallarına uy.\n"
            f"{calistirma_kurali}"
            f"{rol_siniri}"
            "Komutlar (göreceli yollarla repo kökünden çalıştır):\n"
            f"{toplama_komutu}"
            f"2) Teslim kapısı için `{python} -m src.ajan1.teslim`\n"
            "Beklenen çıktı: `data/ajan1-cikti.csv` (19 sütun) ve `runs/ajan1/` altında çalışma raporu."
            f"{red_block}"
        )

    if role == "ajan2":
        red_flag = f" --red_zarfi {red_info['zarf_yolu']}" if red_info else ""
        maliyet_flag = f" --maliyet {maliyet_yolu}" if maliyet_yolu else ""
        rol_siniri = (
            "Rol sınırı (KESİN KURAL): Yalnızca kendi rolüne (Ajan 2) ait `src/ajan2_analiz.py` "
            "betiğini çalıştırıp `data/ajan2-*` ve `runs/ajan2/` çıktısını/zarfını yazarak turu hemen "
            "bitir. `src.ajan1.*` veya `src/ajan3_denetim.py` gibi başka ajanların betiklerini ASLA "
            "çağırma; yerel manuel red dosyası üretip kendi çıktını aynı turda yeniden hesaplama ve "
            "proje kaynak kodunu değiştirme. Red gerekirse geri gönderme döngüsünü yalnızca Çekirdek "
            "yönetir.\n"
        )
        return (
            f"Görev: {gorev}\n"
            "Rolün: Ajan 2 (Analiz).\n"
            "skills/ajan2-alma/SKILL.md, skills/ajan2-isleme/SKILL.md, skills/ajan2-teslim/SKILL.md "
            "ve docs/cagri-sozlesmesi.md kurallarına uy.\n"
            f"{calistirma_kurali}"
            f"{rol_siniri}"
            "Komut (repo kökünden çalıştır):\n"
            f"{python} src/ajan2_analiz.py --girdi data/ajan1-cikti.csv "
            "--urun_listesi data/urun-listesi-web.csv --siparisler data/siparisler-web.csv "
            "--cikti data/ajan2-cikti.json --zarf data/ajan2-zarf.json "
            "--fiyat data/ajan2-onerilen-fiyat.csv --iz_klasoru runs/ajan2 "
            f"--max_geri_gonderme {max_geri_gonderme}{maliyet_flag}{red_flag}\n"
            "Beklenen çıktılar: Onayda `data/ajan2-cikti.json`, `data/ajan2-onerilen-fiyat.csv` ve "
            "`data/ajan2-zarf.json`; redde yalnız `data/ajan2-zarf.json` (`durum: red`, `hedef_ajan: ajan1`)."
            f"{red_block}"
        )

    md5_val = ajan1_info["md5"] if ajan1_info else "<md5>"
    maliyet_arg = f"--maliyet {maliyet_yolu} " if maliyet_yolu else ""
    maliyet_notu = (
        ""
        if maliyet_yolu
        else "Kullanıcı maliyet dosyası girmediği için `--maliyet` verilmedi; kârlılık denetimi yapılmadan diğer kontrollerle raporu üret.\n"
    )
    rol_siniri = (
        "Rol sınırı (KESİN KURAL): Yalnızca kendi rolüne (Ajan 3) ait `src/ajan3_denetim.py` "
        "betiğini (ve gerekiyorsa canlı fiyat kontrolüyle `data/ajan3-canli-kontrol.csv` "
        "güncellemesini) çalıştırıp `data/ajan3-*` ve `runs/ajan3/` çıktısını/zarfını yazarak turu "
        "hemen bitir. `src.ajan1.*` veya `src/ajan2_analiz.py` gibi başka ajanların betiklerini ASLA "
        "çağırma; başka ajanların dosyalarına veya proje kaynak koduna dokunma. Red gerekirse geri "
        "gönderme döngüsünü yalnızca Çekirdek yönetir.\n"
    )
    return (
        f"Görev: {gorev}\n"
        "Rolün: Ajan 3 (Denetim).\n"
        "skills/ajan3-alma/SKILL.md, skills/ajan3-isleme/SKILL.md, skills/ajan3-teslim/SKILL.md "
        "ve docs/cagri-sozlesmesi.md kurallarına uy.\n"
        "ÖNEMLİ KURAL: Gerçek veride `src/ajan3_denetim.py` yalnızca `uretim_zamani >= cekilme_zamani` "
        "olan ve ürün başına medyana giren en az 3 URL içeren `data/ajan3-canli-kontrol.csv` "
        "kayıtlarını kabul eder; bu dosya bayatsa veya eksikse denetim betiğinden önce canlı fiyatları "
        "kontrol edip `data/ajan3-canli-kontrol.csv` dosyasını güncelle.\n"
        f"{maliyet_notu}"
        f"{calistirma_kurali}"
        f"{rol_siniri}"
        "Komut (repo kökünden çalıştır):\n"
        f"{python} src/ajan3_denetim.py --girdi data/ajan2-cikti.json --zarf data/ajan2-zarf.json "
        f"--ajan1 data/ajan1-cikti.csv --ajan1_md5 {md5_val} "
        f"--fiyat data/ajan2-onerilen-fiyat.csv {maliyet_arg}"
        "--canli_kontrol data/ajan3-canli-kontrol.csv --rapor data/ajan3-ara-rapor.json "
        "--nihai_rapor data/ajan3-nihai-rapor.json --cikis_zarf data/ajan3-zarf.json "
        "--iz_klasoru runs/ajan3\n"
        "Beklenen çıktılar: Onayda `data/ajan3-nihai-rapor.json` + `data/ajan3-zarf.json`; "
        "redde `data/ajan3-zarf.json`; eksik veride `data/ajan3-ara-rapor.json` (`durum: beklemede`)."
        f"{red_block}"
    )


def _create_session_dir(cwd, oturum_klasoru):
    if oturum_klasoru is not None:
        target = Path(oturum_klasoru)
        if not target.is_absolute():
            target = Path(cwd) / target
        target.mkdir(parents=True, exist_ok=True)
        return target.resolve()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    runs_dir = Path(cwd) / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    candidate = runs_dir / f"{stamp}-zincir"
    counter = 1
    while candidate.exists():
        counter += 1
        candidate = runs_dir / f"{stamp}-zincir-{counter}"
    candidate.mkdir(parents=True, exist_ok=False)
    return candidate.resolve()


def _copy_if_exists(src_path, dst_path):
    src = Path(src_path)
    if src.is_file():
        shutil.copy2(src, dst_path)
        return True
    return False


def _prepare_clean_outputs(cwd, role):
    if role == "ajan2":
        (Path(cwd) / AJAN2_ZARF).unlink(missing_ok=True)
    elif role == "ajan3":
        (Path(cwd) / AJAN3_ZARF).unlink(missing_ok=True)
        (Path(cwd) / AJAN3_ARA_RAPOR).unlink(missing_ok=True)
        (Path(cwd) / AJAN3_NIHAI_RAPOR).unlink(missing_ok=True)


def run_chain(
    cwd,
    config,
    gorev,
    oturum_klasoru=None,
    permission=choose_permission,
    on_event=None,
    stream_stdout=True,
    spawn_agent=None,
    maliyet_yolu=None,
    maliyet_csv_icerik=None,
):
    """Ajan 1 → Ajan 2 → Ajan 3 ACP zincirini geri gönderme üst sınırıyla yürüt."""
    if maliyet_yolu is not None and maliyet_csv_icerik is not None:
        raise ACPError("maliyet_yolu ve maliyet_csv_icerik aynı anda verilemez.")

    normalized_cost_csv = None
    if maliyet_yolu is not None:
        cost_src = Path(maliyet_yolu)
        if not cost_src.is_file():
            raise ACPError(f"Maliyet dosyası bulunamadı: {maliyet_yolu}")
        try:
            normalized_cost_csv = normalize_cost_csv_text(cost_src.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            raise ACPError(f"Maliyet dosyası UTF-8 olarak okunamadı: {maliyet_yolu}") from None
    elif maliyet_csv_icerik is not None and str(maliyet_csv_icerik).strip():
        normalized_cost_csv = normalize_cost_csv_text(str(maliyet_csv_icerik))

    cwd_path = Path(cwd).resolve()
    session_dir = _create_session_dir(cwd_path, oturum_klasoru)
    log_path = session_dir / "oturum.jsonl"
    ozet_path = session_dir / "ozet.json"
    max_retries = config["max_geri_gonderme"]
    role_timeouts = config["rol_zaman_asimi_saniye"]
    started_at = datetime.now(timezone.utc).isoformat()

    maliyet_rel = None
    if normalized_cost_csv is not None:
        saved_cost_path = session_dir / "kullanici-maliyet.csv"
        saved_cost_path.write_text(normalized_cost_csv, encoding="utf-8", newline="\n")
        saved_cost_path.chmod(0o600)
        maliyet_rel = _relative_posix(saved_cost_path, cwd_path)

    ozet = {
        "oturum_id": session_dir.name,
        "oturum_klasoru": _relative_posix(session_dir, cwd_path),
        "baslangic": started_at,
        "bitis": None,
        "gorev": gorev,
        "acp_araci": config["ajan"],
        "max_geri_gonderme": max_retries,
        "geri_gonderme_sayisi": 0,
        "maliyet_dosyasi": maliyet_rel,
        "ajan2_cikti_yolu": None,
        "ajan2_fiyat_yolu": None,
        "durum": "calisiyor",
        "adimlar": [],
        "son_zarf": None,
        "son_red_yanit": None,
        "nihai_rapor_yolu": None,
        "ara_rapor_yolu": None,
        "hata": None,
    }

    with open(log_path, "x", encoding="utf-8", opener=private_log) as log_fh:
        def emit(event, **fields):
            row = {
                "zaman": datetime.now(timezone.utc).isoformat(),
                "olay": event,
                **fields,
            }
            print(json.dumps(row, ensure_ascii=False), file=log_fh, flush=True)
            if on_event:
                on_event(row)

        emit(
            "zincir_baslangic",
            oturum_id=session_dir.name,
            acp_araci=config["ajan"],
            max_geri_gonderme=max_retries,
            maliyet_dosyasi=maliyet_rel,
        )

        role = "ajan1"
        step_no = 0
        geri_gonderme = 0
        red_info = None
        ajan1_info = None

        try:
            while True:
                step_no += 1
                timeout = role_timeouts[role]
                _prepare_clean_outputs(cwd_path, role)
                if role == "ajan3" and ajan1_info is None:
                    ajan1_info = validate_ajan1_output(cwd_path)

                prompt = build_prompt(
                    role,
                    gorev,
                    ajan1_info=ajan1_info,
                    red_info=red_info,
                    maliyet_yolu=maliyet_rel,
                    max_geri_gonderme=max_retries,
                )
                emit("ajan_basladi", adim=step_no, rol=role, tur=geri_gonderme + 1, zaman_asimi=timeout)
                if stream_stdout:
                    print(f"\n=== [Adım {step_no} · {role} · Tur {geri_gonderme + 1}] ===", flush=True)

                def record_for_role(event, _step=step_no, _role=role, **fields):
                    emit(event, adim=_step, rol=_role, **fields)

                if spawn_agent is not None:
                    process = spawn_agent(role, config, cwd_path)
                else:
                    process = subprocess.Popen(
                        resolve_command(config["komut"]),
                        cwd=cwd_path,
                        env=local_login_environment(cwd=cwd_path),
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL,
                        **popen_session_kwargs(),
                    )

                def handle_text(text, _step=step_no, _role=role):
                    if on_event:
                        on_event({"olay": "metin_parcasi", "adim": _step, "rol": _role, "metin": text})

                def handle_tool(tool, _step=step_no, _role=role):
                    if on_event:
                        on_event({"olay": "arac_durumu", "adim": _step, "rol": _role, **tool})

                client = ACPClient(
                    process,
                    timeout,
                    record_for_role,
                    permission=permission,
                    on_text=handle_text,
                    on_tool=handle_tool,
                    stream_stdout=stream_stdout,
                )
                try:
                    stop_reason = client.run(cwd_path, prompt)
                finally:
                    client.close()

                if stop_reason != "end_turn":
                    raise ACPError(f"{role} beklenmeyen şekilde durdu: {stop_reason}")

                step_record = {
                    "adim": step_no,
                    "rol": role,
                    "tur": geri_gonderme + 1,
                    "stop_reason": stop_reason,
                    "alt_iz": latest_run_trace(cwd_path, role),
                }

                if role == "ajan1":
                    ajan1_info = validate_ajan1_output(cwd_path)
                    step_record["cikti"] = ajan1_info
                    red_yanit_path = _latest_ajan1_red_reply(cwd_path)
                    if red_yanit_path is not None:
                        rel_yanit = _relative_posix(red_yanit_path, cwd_path)
                        step_record["red_yanit"] = rel_yanit
                        ozet["son_red_yanit"] = rel_yanit
                    ozet["adimlar"].append(step_record)
                    emit("ajan_tamamlandi", adim=step_no, rol=role, sonuc="tamam", md5=ajan1_info["md5"])
                    red_info = None
                    role = "ajan2"
                    continue

                if role == "ajan2":
                    zarf = validate_envelope(
                        cwd_path / AJAN2_ZARF,
                        {"onay": {"ajan3"}, "red": {"ajan1"}},
                    )
                    archived_zarf = session_dir / f"tur-{step_no}-ajan2-zarf.json"
                    _copy_if_exists(cwd_path / AJAN2_ZARF, archived_zarf)
                    step_record["zarf"] = zarf
                    step_record["zarf_arsiv"] = _relative_posix(archived_zarf, cwd_path)
                    ozet["son_zarf"] = zarf

                    if zarf["durum"] == "onay":
                        if not (cwd_path / AJAN2_JSON).is_file():
                            raise ACPError("Ajan 2 onay verdi ancak data/ajan2-cikti.json dosyasını üretmedi.")
                        archived_cikti = session_dir / f"tur-{step_no}-ajan2-cikti.json"
                        _copy_if_exists(cwd_path / AJAN2_JSON, archived_cikti)
                        ozet["ajan2_cikti_yolu"] = _relative_posix(archived_cikti, cwd_path)
                        archived_fiyat = session_dir / f"tur-{step_no}-ajan2-fiyat.csv"
                        if _copy_if_exists(cwd_path / AJAN2_FIYAT, archived_fiyat):
                            ozet["ajan2_fiyat_yolu"] = _relative_posix(archived_fiyat, cwd_path)
                        step_record["cikti_md5"] = file_md5(cwd_path / AJAN2_JSON)
                        ozet["adimlar"].append(step_record)
                        emit("ajan_tamamlandi", adim=step_no, rol=role, sonuc="onay")
                        red_info = None
                        role = "ajan3"
                        continue

                    red_copy = session_dir / f"tur-{step_no}-red-ajan2-to-ajan1.json"
                    _copy_if_exists(cwd_path / AJAN2_ZARF, red_copy)
                    ozet["adimlar"].append(step_record)
                    emit("geri_gonderme", adim=step_no, kaynak="ajan2", hedef="ajan1", gerekce=zarf["gerekce"])

                    if geri_gonderme >= max_retries:
                        ozet["durum"] = "red_ust_sinir"
                        ozet["geri_gonderme_sayisi"] = geri_gonderme
                        emit("ust_sinir_asildi", geri_gonderme=geri_gonderme, gerekce=zarf["gerekce"])
                        break

                    geri_gonderme += 1
                    ozet["geri_gonderme_sayisi"] = geri_gonderme
                    red_info = {
                        "kaynak_ajan": "ajan2",
                        "zarf_yolu": _relative_posix(red_copy, cwd_path),
                        "gerekce": zarf["gerekce"],
                        "sorunlu_alanlar": zarf["sorunlu_alanlar"],
                    }
                    role = "ajan1"
                    continue

                # role == "ajan3"
                zarf3_path = cwd_path / AJAN3_ZARF
                ara3_path = cwd_path / AJAN3_ARA_RAPOR
                if zarf3_path.is_file():
                    zarf = validate_envelope(
                        zarf3_path,
                        {"onay": {None}, "red": {"ajan1", "ajan2"}},
                    )
                    archived_zarf = session_dir / f"tur-{step_no}-ajan3-zarf.json"
                    _copy_if_exists(zarf3_path, archived_zarf)
                    step_record["zarf"] = zarf
                    step_record["zarf_arsiv"] = _relative_posix(archived_zarf, cwd_path)
                    ozet["son_zarf"] = zarf

                    if zarf["durum"] == "onay":
                        nihai_path = cwd_path / AJAN3_NIHAI_RAPOR
                        if not nihai_path.is_file():
                            raise ACPError("Ajan 3 onay verdi ancak data/ajan3-nihai-rapor.json dosyasını üretmedi.")
                        archived_nihai = session_dir / f"tur-{step_no}-ajan3-nihai-rapor.json"
                        _copy_if_exists(nihai_path, archived_nihai)
                        step_record["nihai_rapor_md5"] = file_md5(nihai_path)
                        ozet["nihai_rapor_yolu"] = _relative_posix(archived_nihai, cwd_path)
                        ozet["durum"] = "onay"
                        ozet["adimlar"].append(step_record)
                        emit("ajan_tamamlandi", adim=step_no, rol=role, sonuc="onay")
                        break

                    hedef = zarf["hedef_ajan"]
                    red_copy = session_dir / f"tur-{step_no}-red-ajan3-to-{hedef}.json"
                    _copy_if_exists(zarf3_path, red_copy)
                    ozet["adimlar"].append(step_record)
                    emit("geri_gonderme", adim=step_no, kaynak="ajan3", hedef=hedef, gerekce=zarf["gerekce"])

                    if geri_gonderme >= max_retries:
                        ozet["durum"] = "red_ust_sinir"
                        ozet["geri_gonderme_sayisi"] = geri_gonderme
                        emit("ust_sinir_asildi", geri_gonderme=geri_gonderme, gerekce=zarf["gerekce"])
                        break

                    geri_gonderme += 1
                    ozet["geri_gonderme_sayisi"] = geri_gonderme
                    red_info = {
                        "kaynak_ajan": "ajan3",
                        "zarf_yolu": _relative_posix(red_copy, cwd_path),
                        "gerekce": zarf["gerekce"],
                        "sorunlu_alanlar": zarf["sorunlu_alanlar"],
                    }
                    role = hedef
                    continue

                if ara3_path.is_file():
                    try:
                        ara = json.loads(ara3_path.read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        raise ACPError("Ajan 3 ara raporu geçerli JSON değil.") from None
                    if ara.get("durum") != "beklemede":
                        raise ACPError("Ajan 3 zarf üretmeden beklenmeyen ara rapor durumu döndürdü.")
                    archived_ara = session_dir / f"tur-{step_no}-ajan3-ara-rapor.json"
                    _copy_if_exists(ara3_path, archived_ara)
                    step_record["ara_rapor"] = _relative_posix(archived_ara, cwd_path)
                    step_record["bekleme_nedeni"] = ara.get("bekleme_nedeni", "")
                    ozet["ara_rapor_yolu"] = _relative_posix(archived_ara, cwd_path)
                    ozet["durum"] = "beklemede"
                    ozet["adimlar"].append(step_record)
                    emit("ajan_tamamlandi", adim=step_no, rol=role, sonuc="beklemede")
                    break

                raise ACPError("Ajan 3 geçerli zarf veya beklemede ara raporu üretmedi.")
        except (ACPError, OSError, KeyboardInterrupt) as err:
            ozet["durum"] = "kesildi" if isinstance(err, KeyboardInterrupt) else "hata"
            ozet["hata"] = str(err) if str(err) else type(err).__name__
            emit("zincir_hata", tur=type(err).__name__, mesaj=ozet["hata"])
            raise
        finally:
            ozet["bitis"] = datetime.now(timezone.utc).isoformat()
            emit("zincir_sonu", durum=ozet["durum"], geri_gonderme=ozet["geri_gonderme_sayisi"])
            ozet_path.write_text(json.dumps(ozet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            ozet_path.chmod(0o600)

    return ozet


def run_chain_cli(config_path, cwd, gorev, oturum_klasoru=None, selected_agent=None, maliyet_yolu=None):
    """CLI giriş noktası: zinciri çalıştırır ve durum kodunu döndürür."""
    try:
        config = load_chain_config(config_path, selected_agent=selected_agent)
        ozet = run_chain(
            cwd=cwd,
            config=config,
            gorev=gorev,
            oturum_klasoru=oturum_klasoru,
            maliyet_yolu=maliyet_yolu,
        )
    except ACPError as err:
        print(f"Hata: {err}", file=sys.stderr)
        return 1
    except FileExistsError:
        print("Hata: oturum kaydı zaten var; yeni bir --oturum-klasoru seçin.", file=sys.stderr)
        return 1
    except OSError:
        print("Hata: ajan başlatılamadı veya oturum kaydı yazılamadı.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nZincir kullanıcı tarafından kesildi.", file=sys.stderr)
        return 130

    print(f"\n[Zincir sonucu] {ozet['durum']} · oturum: {ozet['oturum_klasoru']}")
    if ozet["durum"] == "onay":
        return 0
    if ozet["durum"] == "red_ust_sinir":
        return 2
    if ozet["durum"] == "beklemede":
        return 3
    return 1
