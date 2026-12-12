"""Sepetix Analitik tek komutlu çapraz platform başlatıcısı."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser

MARKER_NAME = ".sepetix-kurulu.json"
REQUIRED_IMPORTS = ("pandas", "matplotlib", "playwright")


def configure_utf8_streams():
    """Windows konsollarında UTF-8 çıktısı için standart akışları yapılandır."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except OSError:
                pass


def venv_bin_dir(venv_dir, is_windows=None):
    """Sanal ortam yürütülebilir klasörünü (Windows'ta Scripts, POSIX'te bin) döndür."""
    win = (os.name == "nt") if is_windows is None else bool(is_windows)
    return Path(venv_dir) / ("Scripts" if win else "bin")


def venv_python_path(venv_dir, is_windows=None):
    """Sanal ortam içindeki Python yürütülebilirinin yolunu döndür."""
    win = (os.name == "nt") if is_windows is None else bool(is_windows)
    return venv_bin_dir(venv_dir, is_windows=win) / ("python.exe" if win else "python")


def requirements_hash(req_path):
    """requirements.txt dosyasının SHA-256 özetini hesapla."""
    return hashlib.sha256(Path(req_path).read_bytes()).hexdigest()


def read_marker(marker_path):
    """Kurulum işaretçi JSON verisini oku; okunamazsa veya geçersizse None döndür."""
    path = Path(marker_path)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def marker_is_valid(marker_path, req_hash):
    """Kurulum işaretçisi geçerli ve güncel requirements özetiyle uyumlu mu kontrol et."""
    data = read_marker(marker_path)
    return (
        isinstance(data, dict)
        and data.get("requirements_sha256") == req_hash
        and isinstance(data.get("playwright_ok"), bool)
    )


def write_marker(marker_path, req_hash, playwright_ok=True):
    """Kurulum durumunu işaretçi dosyasına UTF-8 JSON (BOM'suz) olarak yaz."""
    path = Path(marker_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "requirements_sha256": req_hash,
        "playwright_ok": bool(playwright_ok),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def default_config_path(repo_root):
    """Varsayılan ayar dosyasını seç: varsa config.json, yoksa config.example.json."""
    root = Path(repo_root)
    local_cfg = root / "config.json"
    if local_cfg.is_file():
        return local_cfg
    return root / "config.example.json"


def venv_env(venv_dir, base_env=None):
    """Sanal ortam bin/Scripts klasörünü PATH başına ekleyen ve PYTHONUTF8=1 ayarlayan ortam döndür."""
    env = dict(os.environ if base_env is None else base_env)
    env["PYTHONUTF8"] = "1"
    bin_dir = str(venv_bin_dir(venv_dir))
    existing = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    norm_bin = os.path.normcase(os.path.normpath(bin_dir))
    deduped = [bin_dir] + [
        p for p in existing if os.path.normcase(os.path.normpath(p)) != norm_bin
    ]
    env["PATH"] = os.pathsep.join(deduped)
    return env


def check_imports(python_exe, env=None, run_cmd=None):
    """Sanal ortam içinde pandas, matplotlib ve playwright içe aktarımlarını doğrula."""
    runner = run_cmd or subprocess.run
    code = f"import {', '.join(REQUIRED_IMPORTS)}"
    result = runner(
        [str(python_exe), "-c", code],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def ensure_venv_and_deps(repo_root, force_reinstall=False, run_cmd=None):
    """İzole .venv ortamını oluştur, bağımlılıkları ve Playwright tarayıcısını kur."""
    runner = run_cmd or subprocess.run
    root = Path(repo_root)
    venv_dir = root / ".venv"
    req_path = root / "requirements.txt"
    marker_path = venv_dir / MARKER_NAME
    python_exe = venv_python_path(venv_dir)
    req_hash = requirements_hash(req_path) if req_path.is_file() else ""
    env = venv_env(venv_dir)

    if (
        not force_reinstall
        and python_exe.is_file()
        and marker_is_valid(marker_path, req_hash)
        and check_imports(python_exe, env=env, run_cmd=runner)
    ):
        marker_data = read_marker(marker_path)
        if marker_data and marker_data.get("playwright_ok") is False:
            print(
                "[Uyarı] Playwright Chromium tarayıcısı daha önce kurulamadı (playwright_ok: false); "
                "Ajan 1 canlı toplama yapamaz, web arayüzü ile Ajan 2 ve Ajan 3 çalışmayı sürdürür. "
                "Yeniden denemek için: python baslat.py --yeniden-kur",
                flush=True,
            )
        return python_exe

    if not python_exe.is_file():
        print("[Sepetix] İzole .venv sanal ortamı oluşturuluyor...", flush=True)
        runner([sys.executable, "-m", "venv", str(venv_dir)], check=True)

    if req_path.is_file():
        print("[Sepetix] Python bağımlılıkları kuruluyor...", flush=True)
        runner([str(python_exe), "-m", "pip", "install", "-r", str(req_path)], env=env, check=True)

    playwright_ok = True
    print("[Sepetix] Playwright Chromium tarayıcısı kuruluyor...", flush=True)
    try:
        pw_result = runner([str(python_exe), "-m", "playwright", "install", "chromium"], env=env, check=True)
        if getattr(pw_result, "returncode", 0) != 0:
            playwright_ok = False
    except (subprocess.CalledProcessError, OSError) as err:
        playwright_ok = False
        print(
            f"[Uyarı] Playwright Chromium tarayıcısı kurulamadı ({err}); "
            "Ajan 1 canlı toplama yapamaz, web arayüzü ile Ajan 2 ve Ajan 3 çalışmayı sürdürür.",
            flush=True,
        )
    else:
        if not playwright_ok:
            print(
                "[Uyarı] Playwright Chromium tarayıcısı kurulamadı; "
                "Ajan 1 canlı toplama yapamaz, web arayüzü ile Ajan 2 ve Ajan 3 çalışmayı sürdürür.",
                flush=True,
            )

    if not check_imports(python_exe, env=env, run_cmd=runner):
        raise RuntimeError("Kurulum sonrası pandas, matplotlib veya playwright içe aktarılamadı.")

    write_marker(marker_path, req_hash, playwright_ok=playwright_ok)
    return python_exe


def check_acp_tools(config_path, which=None):
    """Node.js, npx ve ayarlı ACP araçlarının durumunu raporla (eksikse hata vermez)."""
    lookup = which or shutil.which
    report = {
        "node": lookup("node"),
        "npx": lookup("npx"),
        "ajanlar": {},
    }
    if report["node"]:
        print(f"[Kontrol] node hazır: {report['node']}", flush=True)
    else:
        print("[Uyarı] node bulunamadı; npx tabanlı ACP araçları için Node.js gerekir.", flush=True)

    if report["npx"]:
        print(f"[Kontrol] npx hazır: {report['npx']}", flush=True)
    else:
        print("[Uyarı] npx bulunamadı; claude/codex ACP araçları için npm/npx gerekir.", flush=True)

    cfg_path = Path(config_path)
    if cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cfg = {}
        agents = cfg.get("ajanlar", {}) if isinstance(cfg, dict) else {}
        if isinstance(agents, dict):
            for name, spec in agents.items():
                cmd = spec.get("komut") if isinstance(spec, dict) else None
                exe = cmd[0] if isinstance(cmd, list) and cmd and isinstance(cmd[0], str) else None
                found = lookup(exe) if exe else None
                report["ajanlar"][name] = found
                if found:
                    if exe in ("npx", "npx.cmd"):
                        print(
                            f"[Kontrol] ACP aracı '{name}' ({exe}): çalıştırıcı bulundu ({found}); "
                            "paket ilk çalıştırmada indirilir, oturum kontrol edilmedi.",
                            flush=True,
                        )
                    else:
                        print(
                            f"[Kontrol] ACP aracı '{name}' ({exe}): bulundu ({found}); oturum kontrol edilmedi.",
                            flush=True,
                        )
                else:
                    print(f"[Bilgi] ACP aracı '{name}' ({exe or '?'}) PATH üzerinde bulunamadı.", flush=True)
    return report


def _open_browser_when_ready(host, port, process, open_browser):
    connect_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    url = f"http://{connect_host}:{port}"
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline and process.poll() is None:
        try:
            with socket.create_connection((connect_host, port), timeout=0.3):
                open_browser(url)
                return
        except OSError:
            time.sleep(0.15)


def build_parser():
    """Komut satırı argüman ayrıştırıcısını kur."""
    parser = argparse.ArgumentParser(description="Sepetix Analitik tek komutlu başlatıcı")
    parser.add_argument(
        "--sadece-kur",
        "--setup-only",
        action="store_true",
        dest="sadece_kur",
        help="Yalnız .venv kurulumunu ve araç kontrollerini yap, web arayüzünü başlatma",
    )
    parser.add_argument(
        "--yeniden-kur",
        action="store_true",
        help="İşaretçi dosyası eşleşse bile bağımlılıkları yeniden kur",
    )
    parser.add_argument("--port", type=int, default=8765, help="Web arayüzü portu (varsayılan: 8765)")
    parser.add_argument("--host", default="127.0.0.1", help="Web arayüzü dinleme adresi")
    parser.add_argument("--config", type=Path, default=None, help="İsteğe bağlı ACP ayar dosyası")
    parser.add_argument("--tarayici-acma", action="store_true", help="Tarayıcıyı otomatik açma")
    parser.add_argument("--zincir", action="store_true", help="Web arayüzü yerine doğrudan ACP zincirini çalıştır")
    parser.add_argument("--gorev", default=None, help="--zincir için görev metni")
    parser.add_argument("--ajan", default=None, help="--zincir için kullanılacak ACP aracı adı")
    return parser


def main(argv=None, repo_root=None, run_cmd=None, popen_cmd=None, which=None, open_browser=None):
    """Ana giriş noktası: kurulumu doğrular ve web arayüzünü veya ACP zincirini başlatır."""
    configure_utf8_streams()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.zincir and (not args.gorev or not args.gorev.strip()):
        parser.error("--zincir için --gorev zorunludur")

    root = Path(repo_root) if repo_root is not None else Path(__file__).resolve().parent
    config_path = args.config if args.config is not None else default_config_path(root)
    runner = run_cmd or subprocess.run
    spawner = popen_cmd or subprocess.Popen
    browser_opener = open_browser or webbrowser.open

    try:
        python_exe = ensure_venv_and_deps(root, force_reinstall=args.yeniden_kur, run_cmd=runner)
    except (subprocess.CalledProcessError, RuntimeError, OSError) as err:
        print(f"Hata: Kurulum tamamlanamadı ({err}).", file=sys.stderr)
        return 1

    print(f"[Kontrol] Python bağımlılıkları hazır ({', '.join(REQUIRED_IMPORTS)}).", flush=True)
    check_acp_tools(config_path, which=which)

    if args.sadece_kur:
        print("[Sepetix] Kurulum ve ortam kontrolleri tamamlandı.", flush=True)
        return 0

    env = venv_env(root / ".venv")
    cekirdek = root / "src" / "acp_cekirdek.py"

    if args.zincir:
        cmd = [
            str(python_exe),
            str(cekirdek),
            "--zincir",
            "--config",
            str(config_path),
            "--cwd",
            str(root),
            "--gorev",
            args.gorev.strip(),
        ]
        if args.ajan:
            cmd.extend(["--ajan", args.ajan])
        result = runner(cmd, cwd=str(root), env=env, check=False)
        return result.returncode

    cmd = [
        str(python_exe),
        str(cekirdek),
        "--web",
        "--config",
        str(config_path),
        "--cwd",
        str(root),
        "--host",
        args.host,
        "--port",
        str(args.port),
    ]
    process = spawner(cmd, cwd=str(root), env=env)
    if not args.tarayici_acma:
        threading.Thread(
            target=_open_browser_when_ready,
            args=(args.host, args.port, process, browser_opener),
            daemon=True,
        ).start()
    try:
        return process.wait()
    except KeyboardInterrupt:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        return 0


if __name__ == "__main__":
    sys.exit(main())
