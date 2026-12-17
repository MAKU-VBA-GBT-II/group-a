"""Üç ajanlık ACP zinciri, geri gönderme döngüsü ve yerel web arayüzü testleri."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import urllib.request

from src.acp_cekirdek import (
    ACPClient,
    ACPError,
    choose_permission,
    load_chain_config,
    local_login_environment,
    popen_session_kwargs,
    stop_process,
    trace_command,
)
from src.acp_web import create_web_server
from src.acp_zincir import (
    _prepare_clean_outputs,
    build_prompt,
    run_chain,
    validate_ajan1_output,
)

MOCK_AGENT = r"""
import json
from pathlib import Path
import sys

for _stream in (sys.stdin, sys.stdout):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")

role = sys.argv[1]
scenario = sys.argv[2]
state_file = Path(sys.argv[3])
cwd = Path(sys.argv[4])

def recv():
    return json.loads(sys.stdin.readline())

def send(**msg):
    print(json.dumps({"jsonrpc": "2.0", **msg}), flush=True)

assert recv()["method"] == "initialize"
send(id=1, result={"protocolVersion": 1})
assert recv()["method"] == "session/new"
send(id=2, result={"sessionId": f"s-{role}"})
prompt_msg = recv()
assert prompt_msg["method"] == "session/prompt"
prompt_text = prompt_msg["params"]["prompt"][0]["text"]

counts = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
turn = counts.get(role, 0) + 1
counts[role] = turn
state_file.write_text(json.dumps(counts), encoding="utf-8")
prompts_log = state_file.parent / f"prompts_{role}.json"
prev_prompts = json.loads(prompts_log.read_text(encoding="utf-8")) if prompts_log.exists() else []
prev_prompts.append(prompt_text)
prompts_log.write_text(json.dumps(prev_prompts, ensure_ascii=False), encoding="utf-8")

if scenario == "web_permission" and role == "ajan1":
    send(id=3, method="session/request_permission", params={
        "sessionId": f"s-{role}",
        "toolCall": {"title": "Ajan 1 çalıştır", "rawInput": {"command": "python3 -m src.ajan1.calistir"}},
        "options": [
            {"kind": "allow_once", "optionId": "allow_1"},
            {"kind": "reject_once", "optionId": "reject_1"},
        ],
    })
    perm_reply = recv()
    assert perm_reply["result"]["outcome"] == {"outcome": "selected", "optionId": "allow_1"}

data_dir = cwd / "data"
data_dir.mkdir(parents=True, exist_ok=True)
(cwd / "runs" / role).mkdir(parents=True, exist_ok=True)
(cwd / "runs" / role / f"iz-{turn}.json").write_text("{}", encoding="utf-8")

if role == "ajan1":
    (data_dir / "ajan1-cikti.csv").write_text(
        "bizim_urun,kategori\nRuj,Kozmetik\n", encoding="utf-8"
    )
elif role == "ajan2":
    if scenario == "red_2_to_1" and turn == 1:
        (data_dir / "ajan2-zarf.json").write_text(json.dumps({
            "durum": "red",
            "hedef_ajan": "ajan1",
            "gerekce": "72 saat kuralı düştü",
            "sorunlu_alanlar": ["satir[2].cekilme_zamani"],
        }, ensure_ascii=False), encoding="utf-8")
    elif scenario == "max_retry":
        (data_dir / "ajan2-zarf.json").write_text(json.dumps({
            "durum": "red",
            "hedef_ajan": "ajan1",
            "gerekce": f"Sürekli red #{turn}",
            "sorunlu_alanlar": ["satir[2].cekilme_zamani"],
        }, ensure_ascii=False), encoding="utf-8")
    else:
        (data_dir / "ajan2-cikti.json").write_text('{"ok": true}\n', encoding="utf-8")
        (data_dir / "ajan2-zarf.json").write_text(json.dumps({
            "durum": "onay",
            "hedef_ajan": "ajan3",
            "gerekce": "Ajan 2 doğrulaması geçti.",
            "sorunlu_alanlar": [],
        }, ensure_ascii=False), encoding="utf-8")
elif role == "ajan3":
    if scenario == "red_3_to_2" and turn == 1:
        (data_dir / "ajan3-zarf.json").write_text(json.dumps({
            "durum": "red",
            "hedef_ajan": "ajan2",
            "gerekce": "Masa Lambası kar_durumu hatalı",
            "sorunlu_alanlar": ["urunler[0].oneri.kar_durumu"],
        }, ensure_ascii=False), encoding="utf-8")
    elif scenario == "beklemede":
        (data_dir / "ajan3-ara-rapor.json").write_text(json.dumps({
            "durum": "beklemede",
            "bekleme_nedeni": "canlı kontrol kaydı eksik",
        }, ensure_ascii=False), encoding="utf-8")
    else:
        (data_dir / "ajan3-nihai-rapor.json").write_text('{"durum": "onay"}\n', encoding="utf-8")
        (data_dir / "ajan3-zarf.json").write_text(json.dumps({
            "durum": "onay",
            "hedef_ajan": None,
            "gerekce": "Tüm denetimler geçti.",
            "sorunlu_alanlar": [],
        }, ensure_ascii=False), encoding="utf-8")

send(method="session/update", params={
    "sessionId": f"s-{role}",
    "update": {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": f"{role} tamam"}},
})
send(id=prompt_msg["id"], result={"stopReason": "end_turn"})
"""


class ACPChainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.state_file = self.root / "mock_counts.json"
        self.config = {
            "ajan": "mock",
            "ajanlar": ["mock"],
            "komut": [sys.executable, "-c", "pass"],
            "zaman_asimi_saniye": 10,
            "rol_zaman_asimi_saniye": {"ajan1": 15, "ajan2": 12, "ajan3": 14},
            "max_geri_gonderme": 2,
        }

    def tearDown(self):
        self.tmp.cleanup()

    def make_spawner(self, scenario, extra_env=None):
        def spawn(role, _config, cwd):
            env = None
            if extra_env:
                env = dict(os.environ)
                env.update(extra_env)
            return subprocess.Popen(
                [sys.executable, "-u", "-c", MOCK_AGENT, role, scenario, str(self.state_file), str(cwd)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                env=env,
                **popen_session_kwargs(),
            )
        return spawn

    def test_1_happy_path_end_to_end(self):
        ozet = run_chain(
            cwd=self.root,
            config=self.config,
            gorev="Tam akışı çalıştır",
            stream_stdout=False,
            spawn_agent=self.make_spawner("happy"),
        )
        self.assertEqual(ozet["durum"], "onay")
        self.assertEqual(ozet["geri_gonderme_sayisi"], 0)
        self.assertEqual([a["rol"] for a in ozet["adimlar"]], ["ajan1", "ajan2", "ajan3"])
        self.assertTrue((self.root / ozet["nihai_rapor_yolu"]).is_file())
        session_dir = self.root / ozet["oturum_klasoru"]
        self.assertTrue((session_dir / "oturum.jsonl").is_file())
        self.assertTrue((session_dir / "ozet.json").is_file())

        expected_md5 = hashlib.md5((self.root / "data/ajan1-cikti.csv").read_bytes()).hexdigest()
        prompts_3 = json.loads((self.root / "prompts_ajan3.json").read_text(encoding="utf-8"))
        self.assertIn(f"--ajan1_md5 {expected_md5}", prompts_3[0])

    def test_2_red_loop_ajan2_to_ajan1_then_onay(self):
        ozet = run_chain(
            cwd=self.root,
            config=self.config,
            gorev="Red sonrası düzeltme",
            stream_stdout=False,
            spawn_agent=self.make_spawner("red_2_to_1"),
        )
        self.assertEqual(ozet["durum"], "onay")
        self.assertEqual(ozet["geri_gonderme_sayisi"], 1)
        self.assertEqual([a["rol"] for a in ozet["adimlar"]], ["ajan1", "ajan2", "ajan1", "ajan2", "ajan3"])
        prompts_1 = json.loads((self.root / "prompts_ajan1.json").read_text(encoding="utf-8"))
        self.assertEqual(len(prompts_1), 2)
        self.assertIn("72 saat kuralı düştü", prompts_1[1])
        self.assertIn("satir[2].cekilme_zamani", prompts_1[1])
        self.assertIn("tur-2-red-ajan2-to-ajan1.json", prompts_1[1])

    def test_3_red_loop_ajan3_to_ajan2_skips_ajan1(self):
        ozet = run_chain(
            cwd=self.root,
            config=self.config,
            gorev="Ajan 3'ten Ajan 2'ye red",
            stream_stdout=False,
            spawn_agent=self.make_spawner("red_3_to_2"),
        )
        self.assertEqual(ozet["durum"], "onay")
        self.assertEqual(ozet["geri_gonderme_sayisi"], 1)
        self.assertEqual([a["rol"] for a in ozet["adimlar"]], ["ajan1", "ajan2", "ajan3", "ajan2", "ajan3"])
        prompts_2 = json.loads((self.root / "prompts_ajan2.json").read_text(encoding="utf-8"))
        self.assertIn("Masa Lambası kar_durumu hatalı", prompts_2[1])
        self.assertIn("urunler[0].oneri.kar_durumu", prompts_2[1])

    def test_4_max_retry_cap_stops_cleanly(self):
        ozet = run_chain(
            cwd=self.root,
            config=self.config,
            gorev="Sınır testi",
            stream_stdout=False,
            spawn_agent=self.make_spawner("max_retry"),
        )
        self.assertEqual(ozet["durum"], "red_ust_sinir")
        self.assertEqual(ozet["geri_gonderme_sayisi"], 2)
        self.assertEqual([a["rol"] for a in ozet["adimlar"]], ["ajan1", "ajan2", "ajan1", "ajan2", "ajan1", "ajan2"])
        self.assertIn("Sürekli red #3", ozet["son_zarf"]["gerekce"])

    def test_5_ajan3_beklemede_stops_without_retry(self):
        ozet = run_chain(
            cwd=self.root,
            config=self.config,
            gorev="Beklemede testi",
            stream_stdout=False,
            spawn_agent=self.make_spawner("beklemede"),
        )
        self.assertEqual(ozet["durum"], "beklemede")
        self.assertEqual(ozet["geri_gonderme_sayisi"], 0)
        self.assertTrue((self.root / ozet["ara_rapor_yolu"]).is_file())

    def test_6_trace_command_allows_safe_python_modules(self):
        self.assertEqual(
            trace_command("python3 -m src.ajan1.calistir --urun Ruj"),
            "python3 -m src.ajan1.calistir [maskeli] [maskeli]",
        )
        self.assertEqual(
            trace_command("python3 -m src.ajan1.teslim"),
            "python3 -m src.ajan1.teslim",
        )
        self.assertEqual(
            trace_command("python3 -m os.system"),
            "python3 -m [maskeli]",
        )

    def test_7_load_chain_config_and_legacy_fallback(self):
        cfg_path = self.root / "cfg.json"
        cfg_path.write_text(json.dumps({
            "ajan": "claude",
            "zaman_asimi_saniye": 120,
            "ajanlar": {"claude": {"komut": ["echo", "ok"]}},
        }), encoding="utf-8")
        loaded = load_chain_config(cfg_path)
        self.assertEqual(loaded["max_geri_gonderme"], 2)
        self.assertEqual(loaded["rol_zaman_asimi_saniye"], {"ajan1": 120, "ajan2": 120, "ajan3": 120})

        cfg_path.write_text(json.dumps({
            "ajan": "claude",
            "zaman_asimi_saniye": 120,
            "max_geri_gonderme": 2,
            "rol_zaman_asimi_saniye": {"ajan1": 600, "ajan2": 180, "ajan3": 300},
            "ajanlar": {"claude": {"komut": ["echo", "ok"]}},
        }), encoding="utf-8")
        loaded2 = load_chain_config(cfg_path)
        self.assertEqual(loaded2["rol_zaman_asimi_saniye"], {"ajan1": 600, "ajan2": 180, "ajan3": 300})

        with self.assertRaises(ACPError):
            load_chain_config(cfg_path, selected_agent="yok")

    def test_8_web_ui_end_to_end_with_permission(self):
        cfg_path = self.root / "cfg.json"
        cfg_path.write_text(json.dumps({
            "ajan": "mock",
            "zaman_asimi_saniye": 10,
            "max_geri_gonderme": 2,
            "rol_zaman_asimi_saniye": {"ajan1": 15, "ajan2": 15, "ajan3": 15},
            "ajanlar": {"mock": {"komut": [sys.executable, "-c", "pass"]}},
        }), encoding="utf-8")
        server = create_web_server(cfg_path, self.root, port=0, spawn_agent=self.make_spawner("web_permission"))
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{port}"
            html = urllib.request.urlopen(f"{base}/").read().decode("utf-8")
            self.assertIn("Sepetix Analitik", html)

            cfg_json = json.loads(urllib.request.urlopen(f"{base}/api/config").read().decode("utf-8"))
            self.assertEqual(cfg_json["ajan"], "mock")

            req = urllib.request.Request(
                f"{base}/api/start",
                data=json.dumps({"gorev": "Web testi", "ajan": "mock"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req) as resp:
                self.assertEqual(resp.status, 202)

            approved = False
            final_state = None
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                st = json.loads(urllib.request.urlopen(f"{base}/api/state").read().decode("utf-8"))
                if st.get("bekleyen_izin") and not approved:
                    perm_req = urllib.request.Request(
                        f"{base}/api/permission",
                        data=json.dumps({
                            "istek_id": st["bekleyen_izin"]["istek_id"],
                            "option_id": "allow_1",
                        }).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(perm_req) as presp:
                        self.assertEqual(presp.status, 200)
                    approved = True
                if st.get("durum") not in ("hazir", "calisiyor"):
                    final_state = st
                    break
                time.sleep(0.05)

            self.assertTrue(approved)
            self.assertIsNotNone(final_state)
            self.assertEqual(final_state["durum"], "onay")
            self.assertEqual(final_state["ozet"]["durum"], "onay")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_9_windows_compat_send_stop_and_permission(self):
        with mock.patch("src.acp_cekirdek.os.name", "nt"), \
             mock.patch("src.acp_cekirdek.sys.stdin.isatty", return_value=True), \
             mock.patch("src.acp_cekirdek.select.select") as mock_select:
            res = choose_permission(
                {"title": "Test"},
                [{"kind": "allow_once", "optionId": "a1"}],
                5,
            )
            self.assertIsNone(res)
            mock_select.assert_not_called()

        fake_stdin = io.BytesIO()
        fake_stdout = io.BytesIO(b"")
        fake_proc = mock.MagicMock()
        fake_proc.stdin = fake_stdin
        fake_proc.stdout = fake_stdout
        fake_proc.pid = 12345

        with mock.patch("src.acp_cekirdek.os.name", "nt"):
            client = ACPClient(fake_proc, 5, lambda *args, **kwargs: None)
            client.send(time.monotonic() + 2, id=1, method="initialize", params={})
            sent = json.loads(fake_stdin.getvalue().decode("utf-8"))
            self.assertEqual(sent["method"], "initialize")
            stop_process(fake_proc)
            fake_proc.terminate.assert_called_once()
            client.closed.set()
            client.reader.join(timeout=1)

    def test_10_ajan1_teslim_gate_blocks_failed_report(self):
        (self.root / "data").mkdir(parents=True, exist_ok=True)
        (self.root / "data" / "ajan1-cikti.csv").write_text(
            "bizim_urun,kategori\nRuj,Kozmetik\n", encoding="utf-8"
        )
        runs_dir = self.root / "runs" / "ajan1"
        runs_dir.mkdir(parents=True, exist_ok=True)
        rapor = runs_dir / "2026-12-05T20-00-00+03-00.json"
        rapor.write_text(json.dumps({
            "teslim": {"sonuc": "dustu", "sorunlar": ["eksik ürün: Ruj"]},
        }, ensure_ascii=False), encoding="utf-8")

        with self.assertRaisesRegex(ACPError, "teslim kapısı geçemedi"):
            validate_ajan1_output(self.root)

        rapor.write_text(json.dumps({
            "teslim": {"sonuc": "gecti", "sorunlar": []},
        }, ensure_ascii=False), encoding="utf-8")
        red_yanit = runs_dir / "2026-12-05T20-01-00+03-00-red-yanit.json"
        red_yanit.write_text(json.dumps({
            "teslim": {"sonuc": "dustu", "sorunlar": ["yok sayilmali"]},
        }), encoding="utf-8")
        info = validate_ajan1_output(self.root)
        self.assertEqual(info["satir"], 1)

    def test_11_red_prompts_include_red_cli_flags(self):
        red1 = {
            "kaynak_ajan": "ajan2",
            "zarf_yolu": "runs/x/tur-2-red-ajan2-to-ajan1.json",
            "gerekce": "72 saat kuralı düştü",
            "sorunlu_alanlar": ["satir[2].cekilme_zamani"],
        }
        p1 = build_prompt("ajan1", "Görev", red_info=red1)
        self.assertIn("--red runs/x/tur-2-red-ajan2-to-ajan1.json", p1)

        red2 = {
            "kaynak_ajan": "ajan3",
            "zarf_yolu": "runs/x/tur-3-red-ajan3-to-ajan2.json",
            "gerekce": "Fiyat farkı uyumsuz",
            "sorunlu_alanlar": ["fiyat.satir[2].onerilen_fiyat_tl"],
        }
        p2 = build_prompt("ajan2", "Görev", red_info=red2)
        self.assertIn("--red_zarfi runs/x/tur-3-red-ajan3-to-ajan2.json", p2)

    def test_11a_prompts_use_platform_python_and_preserve_previous_ajan2_output(self):
        for role in ("ajan1", "ajan2", "ajan3"):
            prompt = build_prompt(role, "Görev")
            expected = "python" if sys.platform.startswith("win") else "python3"
            self.assertIn(expected, prompt)

        data_dir = self.root / "data"
        data_dir.mkdir()
        previous_output = data_dir / "ajan2-cikti.json"
        previous_output.write_text('{"onceki": true}', encoding="utf-8")
        (data_dir / "ajan2-zarf.json").write_text("eski zarf", encoding="utf-8")

        _prepare_clean_outputs(self.root, "ajan2")

        self.assertTrue(previous_output.is_file())
        self.assertFalse((data_dir / "ajan2-zarf.json").exists())

    def test_11b_cp1252_mock_agent_utf8(self):
        # Windows cp1252 alt süreç konsolu benzetimi: Türkçe karakterler ve → bozulmamalı (#158).
        ozet = run_chain(
            cwd=self.root,
            config=self.config,
            gorev="Görev: Türkçe → UTF-8 testi",
            stream_stdout=False,
            spawn_agent=self.make_spawner("red_2_to_1", extra_env={"PYTHONIOENCODING": "cp1252"}),
        )
        self.assertEqual(ozet["durum"], "onay")
        prompts_1 = json.loads((self.root / "prompts_ajan1.json").read_text(encoding="utf-8"))
        self.assertIn("Görev: Türkçe → UTF-8 testi", prompts_1[1])
        self.assertIn("72 saat kuralı düştü", prompts_1[1])

    def test_12_web_ui_red_loop_no_deadlock_and_error_state(self):
        cfg_path = self.root / "cfg.json"
        cfg_path.write_text(json.dumps({
            "ajan": "mock",
            "zaman_asimi_saniye": 10,
            "max_geri_gonderme": 2,
            "rol_zaman_asimi_saniye": {"ajan1": 15, "ajan2": 15, "ajan3": 15},
            "ajanlar": {"mock": {"komut": [sys.executable, "-c", "pass"]}},
        }), encoding="utf-8")
        server = create_web_server(cfg_path, self.root, port=0, spawn_agent=self.make_spawner("red_2_to_1"))
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{port}"
            req = urllib.request.Request(
                f"{base}/api/start",
                data=json.dumps({"gorev": "Web red testi", "ajan": "mock"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req) as resp:
                self.assertEqual(resp.status, 202)

            final_state = None
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                st = json.loads(urllib.request.urlopen(f"{base}/api/state").read().decode("utf-8"))
                if st.get("durum") not in ("hazir", "calisiyor"):
                    final_state = st
                    break
                time.sleep(0.05)

            self.assertIsNotNone(final_state)
            self.assertEqual(final_state["durum"], "onay")
            self.assertEqual(final_state["ozet"]["geri_gonderme_sayisi"], 1)
            self.assertEqual(final_state["nihai_rapor"], {"durum": "onay"})

            # Cross-origin POST reddedilmeli
            bad_req = urllib.request.Request(
                f"{base}/api/start",
                data=json.dumps({"gorev": "CSRF"}).encode("utf-8"),
                headers={"Content-Type": "application/json", "Origin": "https://evil.example"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(bad_req)
            self.assertEqual(ctx.exception.code, 403)
        finally:
            server.stop_event.set()
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_13_permission_wait_extends_deadline_and_bash_timeout(self):
        env = local_login_environment()
        self.assertEqual(env["BASH_DEFAULT_TIMEOUT_MS"], "600000")
        self.assertEqual(env["BASH_MAX_TIMEOUT_MS"], "600000")

        agent_code = """
import json, sys, time
for _s in (sys.stdin, sys.stdout):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8")
assert json.loads(sys.stdin.readline())["method"] == "initialize"
print(json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": 1}}), flush=True)
assert json.loads(sys.stdin.readline())["method"] == "session/new"
print(json.dumps({"jsonrpc": "2.0", "id": 2, "result": {"sessionId": "s1"}}), flush=True)
p = json.loads(sys.stdin.readline())
print(json.dumps({"jsonrpc": "2.0", "method": "session/update", "params": {
    "sessionId": "s1",
    "update": {"sessionUpdate": "tool_call", "toolCallId": "t1", "kind": "execute", "rawInput": {"command": "python3 src/ajan1/calistir.py"}}
}}), flush=True)
print(json.dumps({"jsonrpc": "2.0", "id": 9, "method": "session/request_permission", "params": {
    "sessionId": "s1",
    "toolCall": {"toolCallId": "t1"},
    "options": [{"kind": "allow_once", "optionId": "ok"}]
}}), flush=True)
reply = json.loads(sys.stdin.readline())
assert reply["result"]["outcome"] == {"outcome": "selected", "optionId": "ok"}
time.sleep(0.25)
print(json.dumps({"jsonrpc": "2.0", "id": p["id"], "result": {"stopReason": "end_turn"}}), flush=True)
"""
        proc = subprocess.Popen(
            [sys.executable, "-u", "-c", agent_code],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, **popen_session_kwargs(),
        )
        seen_tools = []

        def slow_perm(tool, options, timeout):
            seen_tools.append(tool)
            time.sleep(0.35)
            return "ok"

        client = ACPClient(proc, 0.4, lambda *a, **k: None, permission=slow_perm, stream_stdout=False)
        try:
            self.assertEqual(client.run(self.root, "test"), "end_turn")
            self.assertEqual(seen_tools[0]["rawInput"]["command"], "python3 src/ajan1/calistir.py")
        finally:
            client.close()

    def test_14_ajan1_missing_teslim_on_real_report_blocked(self):
        (self.root / "data").mkdir(parents=True, exist_ok=True)
        (self.root / "data" / "ajan1-cikti.csv").write_text(
            "bizim_urun,kategori\nRuj,Kozmetik\n", encoding="utf-8"
        )
        runs_dir = self.root / "runs" / "ajan1"
        runs_dir.mkdir(parents=True, exist_ok=True)
        rapor = runs_dir / "2026-12-06T04-00-00+03-00.json"
        rapor.write_text(json.dumps({"baslangic": "2026-12-06T04:00:00+03:00"}), encoding="utf-8")

        with self.assertRaisesRegex(ACPError, "teslim kontrolü çalıştırılmadı"):
            validate_ajan1_output(self.root)

    def test_16_prompts_forbid_background_and_cd_wrapper(self):
        for role in ("ajan1", "ajan2", "ajan3"):
            prompt = build_prompt(role, "Görev")
            self.assertIn("run_in_background: false", prompt)
            self.assertIn("ScheduleWakeup", prompt)
            self.assertIn("cd", prompt)

    def test_17_prompts_enforce_role_boundaries(self):
        prompts = {role: build_prompt(role, "Görev") for role in ("ajan1", "ajan2", "ajan3")}
        for role, prompt in prompts.items():
            with self.subTest(role=role):
                self.assertIn("Rol sınırı", prompt)
                self.assertIn("Çekirdek", prompt)
                self.assertIn("yönetir", prompt)
                self.assertIn("ASLA çağırma", prompt)

        self.assertIn("src/ajan2_analiz.py", prompts["ajan1"])
        self.assertIn("src/ajan3_denetim.py", prompts["ajan1"])
        self.assertIn("src.ajan1", prompts["ajan2"])
        self.assertIn("src/ajan3_denetim.py", prompts["ajan2"])
        self.assertIn("src.ajan1", prompts["ajan3"])
        self.assertIn("src/ajan2_analiz.py", prompts["ajan3"])


if __name__ == "__main__":
    unittest.main()
