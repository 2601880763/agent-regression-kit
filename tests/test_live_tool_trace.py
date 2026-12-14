import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from agent_regression_kit.live import run_case


class LiveToolTraceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.config_path = Path(directory.name) / "case.json"
        self.config_path.write_text(
            json.dumps({
                "schema_version": 1,
                "case_id": "followup_without_context",
                "endpoint": "http://127.0.0.1:8085/ai/chat/stream",
                "input": "查一下刚才第一家的详情",
                "expected_tools": [],
            }),
            encoding="utf-8",
        )

    def run_with_trace(self, trace):
        events = [("token", {"content": "请提供店名或编号。"})]
        if trace is not None:
            events.append(("tool_trace", trace))
        events.append(("done", {}))

        lines = []
        for event_name, data in events:
            lines.extend([
                f"event: {event_name}".encode("utf-8"),
                f"data: {json.dumps(data)}".encode("utf-8"),
                b"",
            ])

        response = Mock()
        response.headers = {"Content-Type": "text/event-stream"}
        response.iter_lines.return_value = iter(lines)

        with patch("agent_regression_kit.adapters.requests.post") as post:
            post.return_value.__enter__.return_value = response
            report = run_case(self.config_path, token="offline-test")
            post.assert_called_once()
        return report

    def test_complete_empty_trace_passes(self):
        report = self.run_with_trace({"calls": [], "truncated": False})

        self.assertEqual("PASS", report["status"])
        self.assertEqual(1.0, report["metric"]["score"])
        self.assertTrue(report["observation"]["trace_received"])
        self.assertEqual([], report["observation"]["calls"])

    def test_missing_trace_is_inconclusive(self):
        report = self.run_with_trace(None)

        self.assertEqual("INCONCLUSIVE", report["status"])
        self.assertIsNone(report["metric"])
        self.assertFalse(report["observation"]["trace_received"])
        self.assertIsNone(report["observation"]["calls"])

    def test_truncated_trace_is_inconclusive_even_if_empty(self):
        report = self.run_with_trace({"calls": [], "truncated": True})

        self.assertEqual("INCONCLUSIVE", report["status"])
        self.assertIsNone(report["metric"])
        self.assertTrue(report["observation"]["trace_received"])
        self.assertTrue(report["observation"]["truncated"])

    def test_unexpected_tool_fails(self):
        report = self.run_with_trace({
            "calls": [{
                "toolName": "get_shop_detail",
                "arguments": {"shopId": "5"},
                "argumentsTruncated": False,
                "outcome": "SUCCEEDED",
            }],
            "truncated": False,
        })

        self.assertEqual("FAIL", report["status"])
        self.assertEqual(0.0, report["metric"]["score"])


if __name__ == "__main__":
    unittest.main()