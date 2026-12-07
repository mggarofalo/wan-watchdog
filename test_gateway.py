"""Offline tests for the gateway client against a loopback fake gateway.

The fake gateway is a real HTTP server on 127.0.0.1, so the errors the client
sees are the ones urllib and http.client actually raise when a gateway hangs
up, truncates an answer or goes silent. It never contacts a real gateway.
"""

import contextlib
import http.server
import io
import pathlib
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import bgw320
import watchdog

RESTART_PAGE = (
    '<html><body><form method="post" action="/cgi-bin/restart.ha">'
    '<input type="hidden" name="nonce" value="abc">'
    '<input type="submit" name="Restart" value="Restart">'
    "</form></body></html>"
)
OK_PAGE = "<html><body>ok</body></html>"
TIMEOUT = 0.5


class FakeGateway(http.server.BaseHTTPRequestHandler):
    """Serves logged-in pages; `behaviour` decides how each request ends."""

    # (method, path) -> "ok" | "hangup" | "truncate" | "silent"
    behaviour: dict[tuple[str, str], str] = {}
    posts: list[str] = []

    def log_message(self, *args):  # keep test output quiet
        pass

    def _respond(self, body: str) -> None:
        mode = self.behaviour.get((self.command, self.path), "ok")
        if mode == "hangup":
            self.close_connection = True
            return
        if mode == "silent":
            time.sleep(TIMEOUT * 3)
            self.close_connection = True
            return
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        if mode == "truncate":
            self.send_header("Content-Length", str(len(data) + 100))
            self.end_headers()
            self.wfile.write(data[:5])
            self.wfile.flush()
            self.close_connection = True
            return
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._respond(RESTART_PAGE if self.path == bgw320.PAGE_RESTART else OK_PAGE)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        self.posts.append(self.rfile.read(length).decode())
        self._respond(OK_PAGE)


class FakeGatewayTestCase(unittest.TestCase):
    def setUp(self):
        FakeGateway.behaviour = {}
        FakeGateway.posts = []
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeGateway)
        self.server.daemon_threads = True
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.host = f"127.0.0.1:{self.server.server_address[1]}"

    def gateway(self) -> bgw320.Gateway:
        return bgw320.Gateway(self.host, "test-code", timeout=TIMEOUT)


class ClientErrorTests(FakeGatewayTestCase):
    def test_hangup_before_answer_is_a_gateway_error(self):
        FakeGateway.behaviour = {("GET", bgw320.PAGE_SYSINFO): "hangup"}
        with self.assertRaises(bgw320.GatewayConnectionLost) as caught:
            self.gateway().system_info()
        self.assertTrue(str(caught.exception).startswith(
            f"{bgw320.PAGE_SYSINFO} -> connection lost:"), caught.exception)

    def test_truncated_answer_is_a_gateway_error(self):
        FakeGateway.behaviour = {("GET", bgw320.PAGE_SYSINFO): "truncate"}
        with self.assertRaises(bgw320.GatewayConnectionLost):
            self.gateway().system_info()

    def test_no_answer_in_time_is_a_gateway_error(self):
        FakeGateway.behaviour = {("GET", bgw320.PAGE_SYSINFO): "silent"}
        with self.assertRaises(bgw320.GatewayConnectionLost):
            self.gateway().system_info()

    def test_nothing_listening_is_still_unreachable(self):
        self.server.shutdown()
        self.server.server_close()
        with self.assertRaises(bgw320.GatewayError) as caught:
            self.gateway().system_info()
        self.assertNotIsInstance(caught.exception, bgw320.GatewayConnectionLost)
        self.assertIn("-> unreachable:", str(caught.exception))


class RestartTests(FakeGatewayTestCase):
    def test_answered_restart_returns_none(self):
        self.assertIsNone(self.gateway().reboot())
        self.assertEqual(len(FakeGateway.posts), 1)
        self.assertIn("Restart=Restart", FakeGateway.posts[0])

    def test_restart_post_dropped_counts_as_sent(self):
        for mode in ("hangup", "truncate", "silent"):
            with self.subTest(mode=mode):
                FakeGateway.posts = []
                FakeGateway.behaviour = {("POST", bgw320.PAGE_RESTART): mode}
                lost = self.gateway().reboot()
                self.assertIsInstance(lost, bgw320.GatewayConnectionLost)
                self.assertIn(f"{bgw320.PAGE_RESTART} -> connection lost:", str(lost))
                self.assertEqual(len(FakeGateway.posts), 1)

    def test_restart_page_dropped_raises_and_sends_nothing(self):
        FakeGateway.behaviour = {("GET", bgw320.PAGE_RESTART): "hangup"}
        with self.assertRaises(bgw320.GatewayConnectionLost):
            self.gateway().reboot()
        self.assertEqual(FakeGateway.posts, [])

    def test_cli_reports_dropped_restart_and_exits_zero(self):
        FakeGateway.behaviour = {("POST", bgw320.PAGE_RESTART): "hangup"}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = bgw320.main(["reboot", "--host", self.host, "--code", "test-code",
                                "--timeout", "1", "--yes"])
        self.assertEqual(code, 0)
        self.assertIn("restart sent; the gateway dropped the connection", out.getvalue())


class WatchdogRecordsDroppedRestartTests(FakeGatewayTestCase):
    def setUp(self):
        super().setUp()
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = pathlib.Path(directory.name) / "state.json"
        with patch.dict("os.environ", {
            "WATCHDOG_EXTERNAL_URL": "https://health.example.test/healthz",
            "BGW_ACCESS_CODE": "test-code", "WATCHDOG_DRY_RUN": "false",
            "WATCHDOG_POST_REBOOT_GRACE": "0",
        }, clear=True):
            self.cfg = watchdog.load_config()
        self.cfg.gateway_host = self.host
        self.cfg.probe_timeout = TIMEOUT
        self.state = watchdog.State(consecutive_failures=5, last_verdict=watchdog.INBOUND_BROKEN)

    def test_dropped_restart_is_recorded_and_cooldown_blocks_the_next(self):
        FakeGateway.behaviour = {("POST", bgw320.PAGE_RESTART): "hangup"}
        with self.assertLogs(watchdog.LOG, "WARNING") as logs:
            sent = watchdog.reboot_gateway(self.cfg, self.state, "inbound_broken", self.path)
        self.assertTrue(sent)
        self.assertTrue(any("dropped the connection after the restart request was sent" in line
                            for line in logs.output), logs.output)
        saved = watchdog.State.load(self.path)
        self.assertGreater(saved.last_reboot_ts, 0)
        self.assertEqual(saved.reboot_count, 1)
        self.assertEqual(saved.consecutive_failures, 0)
        self.assertEqual(saved.history[-1]["reason"], "inbound_broken")

        with patch.object(watchdog.notifier, "queue") as queue, \
                patch.object(watchdog.notifier, "flush"):
            again = watchdog.reboot_gateway(self.cfg, self.state, "inbound_broken", self.path)
        self.assertFalse(again)
        self.assertEqual(len(FakeGateway.posts), 1)
        self.assertEqual(queue.call_args.args[3], "cooldown")


if __name__ == "__main__":
    unittest.main()
