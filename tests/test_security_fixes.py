import ast
import importlib.util
import os
import shutil
import subprocess
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
LIB_DIR = REPO_ROOT / "lib"
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestSecurityFixes(unittest.TestCase):
    def test_rfc_disabled_by_default_in_config(self):
        stubs = {}
        if "pygments.styles" not in sys.modules:
            pyg = types.ModuleType("pygments")
            pyg_styles = types.ModuleType("pygments.styles")
            pyg_styles.get_all_styles = lambda: []
            pyg.styles = pyg_styles
            stubs["pygments"] = pyg
            stubs["pygments.styles"] = pyg_styles

        with mock.patch.dict(sys.modules, stubs), mock.patch.dict(
            os.environ, {"HOME": "/tmp", "CHEATSH_PATH_WORKDIR": "/tmp/.cheat.sh"}
        ):
            cfg_mod = _load_module(
                "cheatsh_config_test", REPO_ROOT / "lib" / "config.py"
            )

        self.assertNotIn("rfc", cfg_mod.CONFIG["adapters.active"])
        self.assertFalse(
            any(route == "rfc" for _, route in cfg_mod.CONFIG["routing.pre"]),
            "routing.pre must not keep an active ^rfc/ route when rfc adapter is disabled",
        )

    def test_adapter_rfc_command_sanitization(self):
        pkg = types.ModuleType("adapter_pkg")
        pkg.__path__ = [str(REPO_ROOT / "lib" / "adapter")]
        base_mod = types.ModuleType("adapter_pkg.adapter")

        class _DummyAdapter(object):
            pass

        base_mod.Adapter = _DummyAdapter
        with mock.patch.dict(
            sys.modules, {"adapter_pkg": pkg, "adapter_pkg.adapter": base_mod}
        ):
            cmd_mod = _load_module(
                "adapter_pkg.cmd", REPO_ROOT / "lib" / "adapter" / "cmd.py"
            )

        adp = cmd_mod.AdapterRfc()
        adp._command = ["/abs/share/adapters/rfc.sh"]

        # Valid numeric, keyword, and meta queries are preserved
        self.assertEqual(
            adp._get_command("rfc/2616"), ["/abs/share/adapters/rfc.sh", "2616"]
        )
        self.assertEqual(
            adp._get_command("rfc/HTTP 1.1"), ["/abs/share/adapters/rfc.sh", "HTTP 1.1"]
        )
        for meta in (":list", ":describe", ":help", ":usage"):
            self.assertEqual(
                adp._get_command("rfc/" + meta), ["/abs/share/adapters/rfc.sh", meta]
            )

        # Leading option flags cannot survive sanitization
        cmd_flag = adp._get_command("rfc/-re root")
        self.assertTrue(len(cmd_flag) == 2 and not cmd_flag[1].startswith("-"))
        self.assertEqual(adp._get_command("rfc/---"), [])
        self.assertEqual(adp._get_command("rfc/   "), [])

    def test_rfc_shell_script_uses_end_of_options_and_mktemp(self):
        script = (REPO_ROOT / "share" / "adapters" / "rfc.sh").read_text(
            encoding="utf-8"
        )
        self.assertIn('grep -i -F -- "$ARG"', script)
        self.assertIn("mktemp /tmp/RFC_get/rfc_get_web_resp_XXXXXX.html", script)
        self.assertNotIn(
            "\r\n", script, "share/adapters/rfc.sh must keep Unix LF line endings"
        )

        bash_bin = shutil.which("bash")
        if bash_bin:
            res = subprocess.run(
                [bash_bin, "-n", "share/adapters/rfc.sh"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, f"bash -n failed: {res.stderr}")

    def test_html_renderer_escapes_query_and_blocks_resub_octal_bypass(self):
        fake_cfg = types.ModuleType("config")
        fake_cfg.CONFIG = {"path.internal.ansi2html": "dummy"}
        fake_globals = types.ModuleType("globals")
        fake_globals.error = lambda msg: (_ for _ in ()).throw(RuntimeError(msg))
        fake_buttons = types.ModuleType("buttons")
        fake_buttons.TWITTER_BUTTON = ""
        fake_buttons.GITHUB_BUTTON = ""
        fake_buttons.GITHUB_BUTTON_FOOTER = ""
        fake_fe = types.ModuleType("frontend")
        fake_ansi = types.ModuleType("frontend.ansi")
        fake_ansi.visualize = lambda *a, **k: ("ok", True)
        fake_fe.ansi = fake_ansi

        with mock.patch.dict(
            sys.modules,
            {
                "config": fake_cfg,
                "globals": fake_globals,
                "buttons": fake_buttons,
                "frontend": fake_fe,
                "frontend.ansi": fake_ansi,
            },
        ):
            html_mod = _load_module(
                "cheatsh_html_test", REPO_ROOT / "lib" / "frontend" / "html.py"
            )

        fake_proc = mock.MagicMock()
        fake_proc.returncode = 0
        fake_proc.communicate.return_value = (
            b"<html><head></head><body><pre>demo</pre></body></html>",
            b"",
        )

        # 1. Octal escape payload must NOT expand into raw quotes or HTML tags
        octal_payload = r"\042\076\074svg\040onload=alert(1)\076"
        with mock.patch.object(html_mod, "Popen", return_value=fake_proc):
            rendered = html_mod._render_html(
                octal_payload, "demo", False, "", ["python", "ls"], {"quiet": True}
            )
        self.assertIn(f"<title>cheat.sh/{octal_payload}</title>", rendered)
        self.assertIn(f'value="{octal_payload}"', rendered)
        self.assertNotIn("<svg", rendered)

        # 2. Raw HTML metacharacters are properly HTML-escaped
        raw_payload = '"><script>alert(1)</script>'
        with mock.patch.object(html_mod, "Popen", return_value=fake_proc):
            rendered_raw = html_mod._render_html(
                raw_payload, "demo", True, "", ["a'b"], {"quiet": True}
            )
        self.assertNotIn("<script>", rendered_raw)
        self.assertIn("&quot;&gt;&lt;script&gt;", rendered_raw)
        self.assertIn("a&#x27;b", rendered_raw)

        # 3. Normal queries and editable links remain intact
        with mock.patch.object(html_mod, "Popen", return_value=fake_proc):
            rendered_ok = html_mod._render_html(
                "python/ls", "demo", True, "", ["python/ls"], {"quiet": True}
            )
        self.assertIn("<title>cheat.sh/python/ls</title>", rendered_ok)
        self.assertIn('value="python/ls"', rendered_ok)
        self.assertIn(
            'href="https://github.com/chubin/cheat.sheets/edit/master/sheets/_python/ls"',
            rendered_ok,
        )

    def test_shellx_proxy_disabled_by_default_and_pins_loopback_when_enabled(self):
        app_src = (REPO_ROOT / "bin" / "app.py").read_text(encoding="utf-8")
        tree = ast.parse(app_src)
        proxy_node = next(
            n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_proxy"
        )
        proxy_src = ast.get_source_segment(app_src, proxy_node)

        captured = {}

        class _FakeResponse(object):
            def __init__(self, body, status_code=200, headers=None, mimetype=None):
                self.body = body
                self.status_code = status_code
                self.headers = headers
                self.mimetype = mimetype

        class _FakeUpstreamResp(object):
            content = b"ok"
            status_code = 200
            raw = types.SimpleNamespace(headers={})

        def _fake_request(**kwargs):
            captured.update(kwargs)
            return _FakeUpstreamResp()

        def _run_proxy(url, args=None, env_enabled=False):
            captured.clear()
            fake_req = types.SimpleNamespace(
                url=url,
                args=args or {},
                method="GET",
                headers=[("Host", "169.254.169.254"), ("User-Agent", "curl/8.0")],
                get_data=lambda: b"",
                cookies={},
            )
            ns = {
                "os": os,
                "request": fake_req,
                "Response": _FakeResponse,
                "requests": types.SimpleNamespace(request=_fake_request),
            }
            exec(compile(proxy_src, "bin/app.py", "exec"), ns)
            env_patch = {"CHEATSH_ENABLE_SHELLX_PROXY": "1"} if env_enabled else {}
            with mock.patch.dict(os.environ, env_patch, clear=False):
                if not env_enabled:
                    os.environ.pop("CHEATSH_ENABLE_SHELLX_PROXY", None)
                return ns["_proxy"]()

        # Disabled by default -> 403 and zero outbound calls
        resp_disabled = _run_proxy("http://169.254.169.254/:shell-x/test", env_enabled=False)
        self.assertEqual(resp_disabled.status_code, 403)
        self.assertEqual(captured, {})

        # Explicitly enabled -> ignores attacker Host header and pins 127.0.0.1:3000
        resp_enabled = _run_proxy(
            "http://evil.internal/:shell-x/run?q=a+b",
            args={"q": "a b"},
            env_enabled=True,
        )
        self.assertEqual(resp_enabled.status_code, 200)
        self.assertEqual(captured["url"], "http://127.0.0.1:3000/?arg=a&arg=b")


if __name__ == "__main__":
    unittest.main()
