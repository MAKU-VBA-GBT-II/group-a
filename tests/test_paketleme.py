"""Paketleme, çapraz platform ortam ve tek komutlu başlatıcı (baslat.py) birim testleri."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import baslat
from src.acp_cekirdek import (
    DEMO_COMMAND,
    default_config_path,
    load_agent,
    load_chain_config,
    local_login_environment,
    trace_command,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


class PaketlemeVeBaslatTest(unittest.TestCase):
    def test_config_example_json_no_bom_and_three_agents(self):
        cfg_path = REPO_ROOT / "config.example.json"
        raw = cfg_path.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
        data = json.loads(raw.decode("utf-8"))
        self.assertEqual(data["ajan"], "claude")
        self.assertEqual(data["zaman_asimi_saniye"], 120)
        self.assertEqual(data["max_geri_gonderme"], 2)
        self.assertEqual(
            data["rol_zaman_asimi_saniye"],
            {"ajan1": 600, "ajan2": 300, "ajan3": 300},
        )
        self.assertEqual(
            data["ajanlar"],
            {
                "claude": {"komut": ["npx", "-y", "@agentclientprotocol/claude-agent-acp"]},
                "codex": {"komut": ["npx", "-y", "@agentclientprotocol/codex-acp"]},
                "vibe": {"komut": ["vibe-acp"]},
            },
        )
        for name in ("claude", "codex", "vibe"):
            with self.subTest(ajan=name):
                chain_cfg = load_chain_config(cfg_path, selected_agent=name)
                self.assertEqual(chain_cfg["ajan"], name)

    def test_gitignore_ignores_venvs(self):
        lines = {
            line.strip()
            for line in (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        }
        self.assertIn(".venv/", lines)
        self.assertIn("venv/", lines)

    def test_local_login_environment_posix_and_windows_venv_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            cwd = Path(tmp)
            posix_bin = cwd / ".venv" / "bin"
            win_scripts = cwd / ".venv" / "Scripts"
            posix_bin.mkdir(parents=True)
            win_scripts.mkdir(parents=True)

            base_env = {
                "PATH": f"{posix_bin}{os.pathsep}/usr/bin",
                "ANTHROPIC_API_KEY": "secret-1",
                "OPENAI_API_KEY": "secret-2",
                "KEEP_ME": "ok",
            }
            with mock.patch.dict("os.environ", base_env, clear=True):
                with mock.patch("src.acp_cekirdek.os.name", "posix"):
                    env_posix = local_login_environment(cwd=cwd)
                self.assertEqual(env_posix["PYTHONUTF8"], "1")
                self.assertEqual(env_posix["KEEP_ME"], "ok")
                self.assertNotIn("ANTHROPIC_API_KEY", env_posix)
                self.assertNotIn("OPENAI_API_KEY", env_posix)
                parts_posix = env_posix["PATH"].split(os.pathsep)
                self.assertEqual(parts_posix[0], str(posix_bin))
                self.assertEqual(parts_posix.count(str(posix_bin)), 1)

                with mock.patch("src.acp_cekirdek.os.name", "nt"):
                    env_win = local_login_environment(cwd=cwd)
                self.assertEqual(env_win["PYTHONUTF8"], "1")
                parts_win = env_win["PATH"].split(os.pathsep)
                self.assertEqual(parts_win[0], str(win_scripts))

    def test_load_agent_supports_selected_agent(self):
        cfg_path = REPO_ROOT / "config.example.json"
        cmd_default, timeout = load_agent(cfg_path)
        self.assertEqual(cmd_default, ["npx", "-y", "@agentclientprotocol/claude-agent-acp"])
        self.assertEqual(timeout, 120)

        cmd_codex, _ = load_agent(cfg_path, selected_agent="codex")
        self.assertEqual(cmd_codex, ["npx", "-y", "@agentclientprotocol/codex-acp"])

        cmd_vibe, _ = load_agent(cfg_path, selected_agent="vibe")
        self.assertEqual(cmd_vibe, ["vibe-acp"])

    def test_default_config_path_prefers_config_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            example = root / "config.example.json"
            example.write_text("{}", encoding="utf-8")
            self.assertEqual(default_config_path(root), example)

            local = root / "config.json"
            local.write_text("{}", encoding="utf-8")
            self.assertEqual(default_config_path(root), local)

    def test_trace_command_keeps_demo_command(self):
        self.assertEqual(trace_command(DEMO_COMMAND), DEMO_COMMAND)
        win_demo = (
            "python -c \"from pathlib import Path; "
            "print(len(Path('docs/oneri.md').read_text(encoding='utf-8').splitlines()))\""
        )
        with mock.patch("src.acp_cekirdek.DEMO_COMMAND", win_demo):
            self.assertEqual(trace_command(win_demo), win_demo)

    def test_baslat_venv_python_path_and_marker(self):
        venv = Path("/tmp/demo/.venv")
        self.assertEqual(
            baslat.venv_python_path(venv, is_windows=False),
            venv / "bin" / "python",
        )
        self.assertEqual(
            baslat.venv_python_path(venv, is_windows=True),
            venv / "Scripts" / "python.exe",
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            req = root / "requirements.txt"
            req.write_text("pandas>=2.0\n", encoding="utf-8")
            digest = baslat.requirements_hash(req)
            marker = root / ".venv" / baslat.MARKER_NAME
            self.assertFalse(baslat.marker_is_valid(marker, digest))

            baslat.write_marker(marker, digest)
            self.assertFalse(marker.read_bytes().startswith(b"\xef\xbb\xbf"))
            self.assertTrue(baslat.marker_is_valid(marker, digest))
            self.assertFalse(baslat.marker_is_valid(marker, "wrong-hash"))

    def test_baslat_help_exits_zero(self):
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "baslat.py"), "--help"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("--sadece-kur", proc.stdout)
        self.assertIn("--setup-only", proc.stdout)

    def test_check_acp_tools_clarifies_npx_and_session_not_checked(self):
        buf = StringIO()
        with redirect_stdout(buf):
            report = baslat.check_acp_tools(
                REPO_ROOT / "config.example.json",
                which=lambda name: f"/usr/bin/{name}" if name in ("node", "npx", "vibe-acp") else None,
            )
        out = buf.getvalue()
        self.assertEqual(report["ajanlar"]["claude"], "/usr/bin/npx")
        self.assertEqual(report["ajanlar"]["codex"], "/usr/bin/npx")
        self.assertEqual(report["ajanlar"]["vibe"], "/usr/bin/vibe-acp")
        self.assertIn("paket ilk çalıştırmada indirilir, oturum kontrol edilmedi", out)
        self.assertIn("bulundu (/usr/bin/vibe-acp); oturum kontrol edilmedi", out)
        self.assertNotIn(": hazır (", out)

    def test_baslat_sadece_kur_mocked_flow_and_marker_skip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "requirements.txt").write_text("pandas>=2.0\n", encoding="utf-8")
            (root / "config.example.json").write_text(
                (REPO_ROOT / "config.example.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            py_exe = baslat.venv_python_path(root / ".venv")
            calls = []

            def fake_run(cmd, **kwargs):
                calls.append(cmd)
                if len(cmd) >= 3 and cmd[1:3] == ["-m", "venv"]:
                    py_exe.parent.mkdir(parents=True, exist_ok=True)
                    py_exe.write_text("", encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 0)

            buf = StringIO()
            with redirect_stdout(buf):
                rc1 = baslat.main(
                    ["--sadece-kur"],
                    repo_root=root,
                    run_cmd=fake_run,
                    which=lambda _name: None,
                )
            self.assertEqual(rc1, 0)
            self.assertIn("npx bulunamadı", buf.getvalue())
            self.assertTrue(any(c[1:3] == ["-m", "venv"] for c in calls))
            self.assertTrue(any(c[1:3] == ["-m", "pip"] for c in calls))
            self.assertTrue(any(c[1:4] == ["-m", "playwright", "install"] for c in calls))
            marker = root / ".venv" / baslat.MARKER_NAME
            self.assertTrue(marker.is_file())

            # İkinci çalıştırmada işaretçi geçerliyken pip ve playwright kurulumu atlanmalı.
            calls.clear()
            with redirect_stdout(StringIO()):
                rc2 = baslat.main(
                    ["--setup-only"],
                    repo_root=root,
                    run_cmd=fake_run,
                    which=lambda name: f"/usr/bin/{name}",
                )
            self.assertEqual(rc2, 0)
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][1], "-c")

    def test_baslat_playwright_install_failure_warns_and_writes_false_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "requirements.txt").write_text("pandas>=2.0\n", encoding="utf-8")
            (root / "config.example.json").write_text(
                (REPO_ROOT / "config.example.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            py_exe = baslat.venv_python_path(root / ".venv")
            calls = []

            def fake_run(cmd, **kwargs):
                calls.append(cmd)
                if len(cmd) >= 3 and cmd[1:3] == ["-m", "venv"]:
                    py_exe.parent.mkdir(parents=True, exist_ok=True)
                    py_exe.write_text("", encoding="utf-8")
                if len(cmd) >= 4 and cmd[1:4] == ["-m", "playwright", "install"]:
                    raise subprocess.CalledProcessError(1, cmd)
                return subprocess.CompletedProcess(cmd, 0)

            buf1 = StringIO()
            with redirect_stdout(buf1):
                rc1 = baslat.main(
                    ["--sadece-kur"],
                    repo_root=root,
                    run_cmd=fake_run,
                    which=lambda name: f"/usr/bin/{name}",
                )
            self.assertEqual(rc1, 0)
            self.assertIn("Ajan 1 canlı toplama yapamaz", buf1.getvalue())

            marker = root / ".venv" / baslat.MARKER_NAME
            self.assertTrue(marker.is_file())
            marker_data = json.loads(marker.read_text(encoding="utf-8"))
            self.assertIs(marker_data["playwright_ok"], False)

            # İkinci çalıştırmada işaretçi geçerli sayılmalı, pip tekrarlanmamalı ve uyarı görünmeli.
            calls.clear()
            buf2 = StringIO()
            with redirect_stdout(buf2):
                rc2 = baslat.main(
                    ["--setup-only"],
                    repo_root=root,
                    run_cmd=fake_run,
                    which=lambda name: f"/usr/bin/{name}",
                )
            self.assertEqual(rc2, 0)
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][1], "-c")
            self.assertIn("playwright_ok: false", buf2.getvalue())


if __name__ == "__main__":
    unittest.main()
