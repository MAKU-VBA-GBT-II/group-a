"""Tek ajan için Zed ACP v1 terminal istemcisi."""
import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import queue
import re
import select
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
from urllib.parse import urlsplit

MAX_FRAME = 8 * 1024 * 1024
if sys.platform.startswith("win"):
    DEMO_COMMAND = (
        "python -c \"from pathlib import Path; "
        "print(len(Path('docs/oneri.md').read_text(encoding='utf-8').splitlines()))\""
    )
else:
    DEMO_COMMAND = """python3 -c 'from pathlib import Path; print(len(Path("docs/oneri.md").read_text().splitlines()))'"""
DEMO_PROMPT = (
    "Sadece Bash aracıyla aşağıdaki salt okunur komutu aynen bir kez çalıştır. "
    "Başka araç kullanma ve dosya değiştirme. Sonuçta yalnız satır sayısını söyle.\n"
    + DEMO_COMMAND
)
TOOL_KINDS = {
    "read", "edit", "delete", "move", "search", "execute", "think", "fetch",
    "switch_mode", "other",
}
TOOL_STATUSES = {"pending", "in_progress", "completed", "failed"}
PERMISSION_KINDS = ("allow_once", "reject_once")


class ACPError(Exception):
    pass


def terminal_text(value):
    return "".join(c for c in value if c in "\n\t" or c.isprintable())


def trace_url(value):
    """Kullanıcı bilgisi, sorgu ve parçayı günlükten çıkar."""
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return "[maskeli]"
        host = parsed.hostname
        if ":" in host:
            host = f"[{host}]"
        port = f":{parsed.port}" if parsed.port else ""
        return f"{parsed.scheme}://{host}{port}" + ("/[yol]" if parsed.path.strip("/") else "/")
    except ValueError:
        return "[maskeli]"


_PYTHON_NAMES = {"python", "python.exe", "python3", "python3.exe"}
_SHELL_NAMES = {"sh", "bash", "zsh", "dash"}
_SHELL_SEPARATORS = {";", "&&", "||", "|"}


def _normalize_python_token(word):
    if not word or word.startswith("-") or "=" in word:
        return None
    raw_name = Path(word.replace("\\", "/")).name.lower()
    if raw_name in _PYTHON_NAMES:
        return "python3" if raw_name.startswith("python3") else "python"
    return None


def trace_command(value, _depth=0):
    if value == DEMO_COMMAND:
        return value
    try:
        words = shlex.split(value)
    except ValueError:
        return "[maskeli]"
    if not words:
        return "[maskeli]"
    # Serbest argümanlar; kod, belirteç veya kişisel dosya yolu içerebilir.
    programs = {"python", "python3", "git", "curl", "node", "npm", "ls", "cat", "wc", "head", "grep", "playwright"}
    raw_program = Path(words[0].replace("\\", "/")).name.lower()
    py_program = _normalize_python_token(words[0])
    if words[0] in programs:
        program = words[0]
    elif py_program:
        program = py_program
    else:
        program = "[maskeli]"
    safe = [program]
    seen_python = program in {"python", "python3"}
    in_python_c = False
    shell_c_pending = False
    is_shell = raw_program in _SHELL_NAMES
    for index, word in enumerate(words[1:], 1):
        if shell_c_pending:
            shell_c_pending = False
            safe.append(trace_command(word, _depth=_depth + 1) if _depth < 2 else "[maskeli]")
            continue
        if is_shell and word in {"-c", "-lc"}:
            shell_c_pending = True
            safe.append(word if word == "-c" else "[maskeli]")
            continue
        if word in _SHELL_SEPARATORS:
            seen_python = False
            in_python_c = False
            safe.append("[maskeli]")
            continue
        py_word = None if in_python_c else _normalize_python_token(word)
        if py_word:
            seen_python = True
            in_python_c = False
            safe.append(py_word)
            continue
        if seen_python and not in_python_c:
            prev_word = words[index - 1]
            if prev_word == "-m":
                mod_match = re.fullmatch(r"((?:src|tests)(?:\.[A-Za-z0-9_]+)+)([;|&>].*)?", word)
                if mod_match:
                    safe.append(mod_match.group(1))
                    if mod_match.group(2):
                        safe.append("[maskeli]")
                        if any(sep in mod_match.group(2) for sep in (";", "&", "|")):
                            seen_python = False
                            in_python_c = False
                    continue
            elif (_normalize_python_token(prev_word) or (index == 1 and program in {"python", "python3"})) and (
                re.fullmatch(r"(?:src|tests)/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+\.py", word)
            ):
                safe.append(word)
                continue
        if seen_python and word == "-c":
            in_python_c = True
        if word.startswith(("https://", "http://")):
            safe.append(trace_url(word))
        elif word in {"-m", "-c", "-l", "--version", "status", "diff", "log", "show", "unittest", "discover"}:
            safe.append(word)
        else:
            safe.append("[maskeli]")
    return " ".join(safe)


def trace_input(tool):
    raw = tool.get("rawInput")
    raw = raw if isinstance(raw, dict) else {}
    fields = {}
    command = raw.get("command")
    if isinstance(command, str):
        fields["komut"] = trace_command(command)
    elif tool.get("title") == DEMO_COMMAND:
        fields["komut"] = DEMO_COMMAND
    url = raw.get("url")
    if isinstance(url, str):
        fields["url"] = trace_url(url)
    return fields


def choose_permission(tool, options, timeout):
    if not sys.stdin.isatty() or timeout <= 0:
        return None
    title = terminal_text(str(tool.get("title", "Araç isteği")))
    raw = tool.get("rawInput")
    print(f"\nİzin isteği — {title}", file=sys.stderr)
    if raw is not None:
        print(terminal_text(json.dumps(raw, ensure_ascii=False)), file=sys.stderr)
    for number, option in enumerate(options, 1):
        action = {"allow_once": "Bir kez izin ver", "reject_once": "Bir kez reddet"}
        print(f"  {number}. {action[option['kind']]}", file=sys.stderr)
    print("  0. İptal (varsayılan)\nSeçim> ", end="", flush=True, file=sys.stderr)
    if os.name == "nt":
        return None
    ready, _, _ = select.select([sys.stdin], [], [], timeout)
    if ready:
        answer = sys.stdin.readline().strip()
        return {str(i): o["optionId"] for i, o in enumerate(options, 1)}.get(answer)
    print("\nİzin süresi doldu.", file=sys.stderr)
    return None


_AUTH_ERROR_PATTERNS = (
    "authentication required",
    "not logged in",
    "login required",
    "unauthorized",
    "api key is missing",
    "not authenticated",
)


def _safe_rpc_error_hint(raw_message):
    """Ham sunucu mesajını sızdırmadan bilinen kimlik/oturum hataları için sabit Türkçe ipucu üret."""
    if not isinstance(raw_message, str):
        return ""
    lowered = raw_message.lower()
    if any(pat in lowered for pat in _AUTH_ERROR_PATTERNS):
        return " — aracın yerel oturumu açık olmayabilir (ör. claude auth status)"
    return ""


class ACPClient:
    def __init__(self, process, timeout, record, permission=choose_permission,
                 on_text=None, on_tool=None, stream_stdout=True):
        self.process = process
        self.timeout = timeout
        self.record = record
        self.permission = permission
        self.on_text = on_text
        self.on_tool = on_tool
        self.stream_stdout = stream_stdout
        self.frames = queue.Queue(maxsize=256)
        self.session = None
        self.request_id = 0
        self.tools = {}
        self.closed = threading.Event()
        self.reader = threading.Thread(target=self.read_frames, daemon=True)
        if os.name != "nt":
            os.set_blocking(process.stdin.fileno(), False)
        self.reader.start()

    def queue_frame(self, item):
        while not self.closed.is_set():
            try:
                self.frames.put(item, timeout=0.1)
                return
            except queue.Full:
                continue

    def close(self):
        self.closed.set()
        stop_process(self.process)
        self.reader.join(timeout=2)
        if not self.reader.is_alive():
            try:
                self.process.stdout.close()
            except OSError:
                pass

    def read_frames(self):
        try:
            while not self.closed.is_set() and (frame := self.process.stdout.readline(MAX_FRAME + 1)):
                if len(frame) > MAX_FRAME or not frame.endswith(b"\n"):
                    self.queue_frame(ACPError("ACP iletisi çok uzun veya eksik."))
                    return
                try:
                    self.queue_frame(json.loads(frame.decode("utf-8")))
                except (ValueError, RecursionError):
                    self.queue_frame(ACPError("Bozuk ACP JSON iletisi."))
                    return
            self.queue_frame(ACPError("ACP süreci yanıtı tamamlamadan kapandı."))
        except OSError:
            self.queue_frame(ACPError("ACP çıktısı okunamadı."))

    def send(self, deadline, **message):
        data = json.dumps({"jsonrpc": "2.0", **message}, ensure_ascii=False)
        pending = memoryview(data.encode("utf-8") + b"\n")
        if os.name == "nt":
            writer_error = []

            def write_windows():
                try:
                    self.process.stdin.write(pending)
                    self.process.stdin.flush()
                except (OSError, BrokenPipeError) as error:
                    writer_error.append(error)

            writer = threading.Thread(target=write_windows, daemon=True)
            writer.start()
            remaining = max(0, deadline - time.monotonic())
            writer.join(timeout=remaining)
            if writer.is_alive():
                raise ACPError("ACP sürecine yazma zaman aşımı.")
            if writer_error:
                raise ACPError("ACP sürecine yazılamadı.") from None
            return
        stream = self.process.stdin.fileno()
        while pending:
            remaining = max(0, deadline - time.monotonic())
            if not select.select([], [stream], [], remaining)[1]:
                raise ACPError("ACP sürecine yazma zaman aşımı.")
            try:
                sent = os.write(stream, pending)
            except BlockingIOError:
                continue
            except OSError:
                raise ACPError("ACP sürecine yazılamadı.") from None
            pending = pending[sent:]

    def request(self, method, **params):
        self.request_id += 1
        request_id = self.request_id
        deadline = time.monotonic() + self.timeout
        self.record("istek", metot=method)
        self.send(deadline, id=request_id, method=method, params=params)
        while (remaining := deadline - time.monotonic()) > 0:
            try:
                message = self.frames.get(timeout=remaining)
            except queue.Empty:
                break
            if isinstance(message, Exception):
                raise message
            if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
                raise ACPError("Geçersiz JSON-RPC 2.0 iletisi.")
            if "method" in message:
                deadline = self.handle_agent(message, deadline)
                continue
            if type(message.get("id")) is not int or message["id"] != request_id:
                raise ACPError("ACP yanıt kimliği beklenen istekle eşleşmiyor.")
            if "error" in message:
                error = message["error"]
                code = error.get("code") if isinstance(error, dict) else None
                code = code if type(code) is int else "bilinmiyor"
                raw_msg = error.get("message") if isinstance(error, dict) else None
                hint = _safe_rpc_error_hint(raw_msg)
                raise ACPError(f"{method} başarısız (JSON-RPC kodu: {code}){hint}.")
            result = message.get("result")
            if not isinstance(result, dict):
                raise ACPError(f"{method} sonucu nesne olmalı.")
            return result
        raise ACPError(f"{method} zaman aşımına uğradı.")

    def handle_agent(self, message, deadline):
        method = message["method"]
        params = message.get("params", {})
        if not isinstance(method, str) or not isinstance(params, dict):
            raise ACPError("Geçersiz ACP yöntem iletisi.")
        if "id" in message:
            if method != "session/request_permission":
                self.send(deadline, id=message["id"], error={"code": -32601, "message": "Method not found"})
                return deadline
            if not self.session or params.get("sessionId") != self.session:
                self.send(deadline, id=message["id"], error={"code": -32602, "message": "Invalid session"})
                return deadline
            return self.handle_permission(message["id"], params, deadline)
        elif method == "session/update" and self.session and params.get("sessionId") == self.session:
            update = params.get("update")
            if not isinstance(update, dict):
                raise ACPError("Geçersiz oturum güncellemesi.")
            self.show_update(update)
        return deadline

    def handle_permission(self, request_id, params, deadline):
        tool, offered = params.get("toolCall"), params.get("options")
        if not isinstance(tool, dict) or not isinstance(offered, list):
            self.send(deadline, id=request_id, error={"code": -32602, "message": "Invalid permission request"})
            return deadline
        options = [
            item for item in offered
            if isinstance(item, dict) and item.get("kind") in PERMISSION_KINDS
            and isinstance(item.get("optionId"), str)
        ]
        display_tool = dict(tool)
        tid = tool.get("toolCallId")
        if isinstance(tid, str) and tid in self.tools:
            cached = self.tools[tid]
            raw = display_tool.get("rawInput")
            if not isinstance(raw, dict) or not raw:
                fallback_raw = {}
                if "komut" in cached:
                    fallback_raw["command"] = cached["komut"]
                if "url" in cached:
                    fallback_raw["url"] = cached["url"]
                if fallback_raw:
                    display_tool["rawInput"] = fallback_raw
            if not display_tool.get("title") and cached.get("tur"):
                display_tool["title"] = cached["tur"]
        self.record("izin_istendi", **trace_input(display_tool))
        wait_start = time.monotonic()
        selected = self.permission(display_tool, options, max(1.0, deadline - wait_start)) if options else None
        deadline += max(0.0, time.monotonic() - wait_start)
        decision = next((option for option in options if option["optionId"] == selected), None)
        outcome = {"outcome": "cancelled"}
        if decision:
            outcome = {"outcome": "selected", "optionId": decision["optionId"]}
        self.send(max(deadline, time.monotonic() + 5), id=request_id, result={"outcome": outcome})
        self.record("izin_yaniti", karar=decision["kind"] if decision else "cancelled")
        return deadline

    def show_update(self, update):
        update_type = update.get("sessionUpdate")
        if update_type == "agent_message_chunk":
            content = update.get("content")
            if isinstance(content, dict) and content.get("type") == "text":
                value = content.get("text")
                if isinstance(value, str):
                    text = terminal_text(value)
                    if self.on_text:
                        self.on_text(text)
                    if self.stream_stdout:
                        print(text, end="", flush=True)
        elif update_type in ("tool_call", "tool_call_update"):
            tool_id = update.get("toolCallId")
            if not isinstance(tool_id, str) or not tool_id:
                raise ACPError("ACP araç çağrısı kimliği eksik.")
            tool = self.tools.setdefault(tool_id, {"sira": len(self.tools) + 1})
            kind = update.get("kind")
            status = update.get("status")
            if isinstance(kind, str) and kind in TOOL_KINDS:
                tool["tur"] = kind
            if isinstance(status, str) and status in TOOL_STATUSES:
                tool["durum"] = status
            tool.update(trace_input(update))
            title = update.get("title")
            label = terminal_text(title) if isinstance(title, str) else tool.get("tur", "araç")
            if self.on_tool:
                self.on_tool({**tool, "etiket": label})
            if self.stream_stdout:
                print(f"\n[Araç {tool['sira']}] {label} · {tool.get('durum', 'güncellendi')}", flush=True)
            self.record(update_type, **tool)

    def run(self, cwd, prompt):
        initialized = self.request("initialize", protocolVersion=1, clientCapabilities={},
                                   clientInfo={"name": "sepetix-analitik", "version": "0.1"})
        version = initialized.get("protocolVersion")
        if type(version) is not int or version != 1:
            raise ACPError("Ajan ACP v1 protokolünü kabul etmedi.")
        self.record("baglandi", protokol=1)
        session = self.request("session/new", cwd=str(cwd), mcpServers=[])
        self.session = session.get("sessionId")
        if not isinstance(self.session, str) or not self.session:
            raise ACPError("Ajan geçerli oturum kimliği döndürmedi.")
        self.record("oturum_acildi")
        result = self.request("session/prompt", sessionId=self.session,
                              prompt=[{"type": "text", "text": prompt}])
        reason = result.get("stopReason")
        if reason not in ("end_turn", "max_tokens", "max_turn_requests", "refusal", "cancelled"):
            raise ACPError("Ajan geçerli bir durma nedeni döndürmedi.")
        self.record("oturum_sonu", neden=reason)
        if self.stream_stdout:
            print(f"\n[Oturum sonucu] {reason}")
        return reason


def _valid_command(command):
    return (
        isinstance(command, list)
        and bool(command)
        and all(isinstance(arg, str) and arg and "\0" not in arg for arg in command)
    )


def _valid_timeout(timeout):
    return type(timeout) in (int, float) and math.isfinite(timeout) and timeout > 0


def load_chain_config(path, selected_agent=None):
    """Zincir ayarlarını, mevcut ajanları, rol zaman aşımlarını ve geri gönderme üst sınırını doğrula."""
    try:
        config = json.loads(Path(path).read_text(encoding="utf-8"))
        agents = config["ajanlar"]
        if not isinstance(agents, dict) or not agents:
            raise ValueError
        chosen = selected_agent or config["ajan"]
        if chosen not in agents:
            raise ValueError
        for spec in agents.values():
            if not isinstance(spec, dict) or not _valid_command(spec.get("komut")):
                raise ValueError
        timeout = config["zaman_asimi_saniye"]
        if not _valid_timeout(timeout):
            raise ValueError
        max_retries = config.get("max_geri_gonderme", 2)
        if type(max_retries) is not int or not 0 <= max_retries <= 10:
            raise ValueError
        raw_roles = config.get("rol_zaman_asimi_saniye", {})
        if not isinstance(raw_roles, dict):
            raise ValueError
        role_timeouts = {}
        for role in ("ajan1", "ajan2", "ajan3"):
            val = raw_roles.get(role, timeout)
            if not _valid_timeout(val):
                raise ValueError
            role_timeouts[role] = val
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        raise ACPError("Ayar dosyasını, seçili ajanı, komutu, zaman aşımlarını ve geri gönderme sınırını kontrol edin.") from None
    return {
        "ajan": chosen,
        "ajanlar": list(agents.keys()),
        "komut": agents[chosen]["komut"],
        "zaman_asimi_saniye": timeout,
        "rol_zaman_asimi_saniye": role_timeouts,
        "max_geri_gonderme": max_retries,
    }


def default_config_path(cwd=None):
    """Varsayılan ayar dosyasını döndür: varsa config.json, yoksa config.example.json."""
    base = Path(cwd) if cwd is not None else Path(__file__).resolve().parent.parent
    local_cfg = base / "config.json"
    if local_cfg.is_file():
        return local_cfg
    example_cfg = base / "config.example.json"
    if example_cfg.is_file():
        return example_cfg
    return Path(__file__).resolve().parent.parent / "config.example.json"


def load_agent(path, selected_agent=None):
    """Ayar dosyasından seçili veya varsayılan ajanın komutunu ve zaman aşımını oku."""
    try:
        config = json.loads(Path(path).read_text(encoding="utf-8"))
        chosen = selected_agent or config["ajan"]
        agent = config["ajanlar"][chosen]
        command = agent["komut"]
        timeout = config["zaman_asimi_saniye"]
        if not isinstance(command, list) or not command or not all(
            isinstance(arg, str) and arg and "\0" not in arg for arg in command
        ):
            raise ValueError
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
            raise ValueError
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        raise ACPError("Ayar dosyasını, seçili ajanı, komutu ve pozitif zaman aşımını kontrol edin.") from None
    return command, timeout


def local_login_environment(cwd=None):
    """Yerel oturum ortamını API anahtarlarından arındır, UTF-8 ve .venv PATH'ini ekle."""
    blocked = {
        "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY", "CODEX_API_KEY",
        "GEMINI_API_KEY", "GOOGLE_API_KEY", "MISTRAL_API_KEY", "CLAUDECODE",
        "CLAUDE_CODE_SESSION_ACCESS_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN",
    }
    env = {key: value for key, value in os.environ.items() if key not in blocked}
    env.setdefault("BASH_DEFAULT_TIMEOUT_MS", "600000")
    env.setdefault("BASH_MAX_TIMEOUT_MS", "600000")
    env["PYTHONUTF8"] = "1"

    bin_dir = "Scripts" if os.name == "nt" else "bin"
    candidates = []
    if cwd is not None:
        candidates.append(os.path.join(os.fspath(cwd), ".venv", bin_dir))
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidates.append(os.path.join(repo_root, ".venv", bin_dir))
    exe_dir = os.path.dirname(os.path.abspath(sys.executable))
    if (
        os.path.isfile(os.path.join(os.path.dirname(exe_dir), "pyvenv.cfg"))
        or sys.prefix != sys.base_prefix
    ):
        candidates.append(exe_dir)

    prepend = []
    seen = set()
    for candidate in candidates:
        if os.path.isdir(candidate):
            norm = os.path.normcase(os.path.normpath(candidate))
            if norm not in seen:
                seen.add(norm)
                prepend.append(candidate)

    existing = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    for item in existing:
        norm = os.path.normcase(os.path.normpath(item))
        if norm not in seen:
            seen.add(norm)
            prepend.append(item)
    env["PATH"] = os.pathsep.join(prepend)
    return env


def resolve_command(command):
    """Windows .cmd/.exe dâhil komut yürütülebilirini PATH üzerinden çözümle."""
    resolved = shutil.which(command[0]) if command else None
    if resolved:
        return [resolved, *command[1:]]
    return list(command)


def popen_session_kwargs():
    """Alt süreç oturum başlatma parametreleri (POSIX süreç grubu / Windows uyumlu)."""
    return {"start_new_session": True} if os.name != "nt" else {}


def stop_process(process):
    if os.name == "nt":
        process.terminate()
    else:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except (ProcessLookupError, AttributeError):
            if getattr(process, "poll", lambda: 0)() is None:
                process.terminate()
        except PermissionError:
            # macOS, çıkmış fakat henüz beklenmemiş grup liderinde EPERM döndürebilir.
            process.terminate()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            process.kill()
        else:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, AttributeError):
                process.kill()
            except PermissionError:
                process.kill()
        process.wait()
    try:
        process.stdin.close()
    except (AttributeError, OSError):
        pass


def private_log(path, flags):
    return os.open(path, flags, 0o600)


def configure_utf8_streams():
    """Windows cp1252/cp1254 konsollarında UTF-8/Türkçe ve → çıktısı için akışları ayarla."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def main():
    configure_utf8_streams()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--cwd", type=Path, default=Path.cwd())
    parser.add_argument("--log", type=Path)
    parser.add_argument("--gorev", help="--zincir için görev metni")
    parser.add_argument("--oturum-klasoru", type=Path, help="--zincir için isteğe bağlı çıktı klasörü")
    parser.add_argument("--maliyet", type=Path, default=None, help="--zincir için isteğe bağlı kullanıcı maliyet CSV dosyası")
    parser.add_argument("--ajan", help="--config içinden kullanılacak ACP aracı adı")
    parser.add_argument("--host", default="127.0.0.1", help="--web için dinleme adresi")
    parser.add_argument("--port", type=int, default=8765, help="--web için port")
    task = parser.add_mutually_exclusive_group(required=True)
    task.add_argument("--prompt")
    task.add_argument("--demo", action="store_true")
    task.add_argument("--zincir", action="store_true")
    task.add_argument("--web", action="store_true")
    args = parser.parse_args()
    config_path = args.config if args.config is not None else default_config_path(args.cwd)

    if args.zincir:
        if not args.gorev or not args.gorev.strip():
            parser.error("--zincir için --gorev zorunludur")
        from src.acp_zincir import run_chain_cli
        return run_chain_cli(
            config_path=config_path,
            cwd=args.cwd,
            gorev=args.gorev.strip(),
            oturum_klasoru=args.oturum_klasoru,
            selected_agent=args.ajan,
            maliyet_yolu=args.maliyet,
        )
    if args.web:
        from src.acp_web import serve_web
        return serve_web(
            config_path=config_path,
            cwd=args.cwd,
            host=args.host,
            port=args.port,
        )
    if not args.log:
        parser.error("--demo ve --prompt için --log zorunludur")

    try:
        command, timeout = load_agent(config_path, selected_agent=args.ajan)
        with open(args.log, "x", encoding="utf-8", opener=private_log) as log:
            def record(event, **fields):
                row = {"zaman": datetime.now(timezone.utc).isoformat(), "olay": event, **fields}
                print(json.dumps(row, ensure_ascii=False), file=log, flush=True)

            record("baslangic", gorev="satir_sayimi_demo" if args.demo else "kullanici_gorevi")
            try:
                process = subprocess.Popen(
                    resolve_command(command), cwd=args.cwd.resolve(), env=local_login_environment(cwd=args.cwd.resolve()),
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    **popen_session_kwargs(),
                )
                client = ACPClient(process, timeout, record)
                try:
                    reason = client.run(args.cwd.resolve(), DEMO_PROMPT if args.demo else args.prompt)
                    return 0 if reason == "end_turn" else 1
                finally:
                    client.close()
            except (ACPError, OSError, KeyboardInterrupt) as error:
                record("hata", tur=type(error).__name__)
                raise
    except ACPError as error:
        print(f"Hata: {error}", file=sys.stderr)
    except FileExistsError:
        print("Hata: kayıt zaten var; yeni bir kayıt yolu seçin.", file=sys.stderr)
    except OSError:
        print("Hata: ajan başlatılamadı veya kayıt yazılamadı; komutu ve yolları kontrol edin.", file=sys.stderr)
    except KeyboardInterrupt:
        print("\nOturum kullanıcı tarafından kesildi.", file=sys.stderr)
        return 130
    return 1


if __name__ == "__main__":
    _repo_root = str(Path(__file__).resolve().parent.parent)
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)
    sys.exit(main())
