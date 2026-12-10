import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "visitor_counter"))
os.environ.setdefault("TABLE_NAME", "test")
os.environ.setdefault("HASH_SALT", "test-salt")

import handler as h  # noqa: E402


class ConditionalCheckFailedException(Exception):
    pass


class FakeTable:
    """Just enough of a DynamoDB Table for the handler."""

    def __init__(self):
        self.items = {}

    def put_item(self, Item, ConditionExpression=None):
        if ConditionExpression and Item["pk"] in self.items:
            raise ConditionalCheckFailedException()
        self.items[Item["pk"]] = dict(Item)

    def update_item(self, Key, **_):
        item = self.items.setdefault(Key["pk"], {"pk": Key["pk"], "visits": 0})
        item["visits"] += 1
        return {"Attributes": {"visits": item["visits"]}}

    def get_item(self, Key):
        item = self.items.get(Key["pk"])
        return {"Item": item} if item else {}


def event(ip="203.0.113.7:51234", ua="Mozilla/5.0 (Macintosh) Firefox/140.0", method="GET"):
    headers = {"User-Agent": ua}
    if ip:
        headers["CloudFront-Viewer-Address"] = ip
    return {"headers": headers, "requestContext": {"http": {"method": method}}}


class HandlerTest(unittest.TestCase):
    def setUp(self):
        self.table = FakeTable()
        h._table = self.table

    def visits(self, ev):
        res = h.handler(ev, None)
        self.assertEqual(res["statusCode"], 200)
        self.assertEqual(res["headers"]["cache-control"], "no-store")
        return json.loads(res["body"])["visits"]

    def test_first_visit_counts(self):
        self.assertEqual(self.visits(event()), 1)

    def test_same_visitor_same_day_counts_once(self):
        self.visits(event())
        self.assertEqual(self.visits(event()), 1)
        # the source port changes between connections and must not matter
        self.assertEqual(self.visits(event(ip="203.0.113.7:40000")), 1)

    def test_different_visitors_count_separately(self):
        self.visits(event())
        self.assertEqual(self.visits(event(ip="203.0.113.8:51234")), 2)
        self.assertEqual(self.visits(event(ua="Mozilla/5.0 Safari/605")), 3)

    def test_bots_and_blank_agents_read_without_counting(self):
        self.visits(event())
        self.assertEqual(self.visits(event(ip="198.51.100.1:1", ua="Googlebot/2.1")), 1)
        self.assertEqual(self.visits(event(ip="198.51.100.2:1", ua="")), 1)
        self.assertEqual(self.visits(event(ip="", ua="Mozilla/5.0")), 1)

    def test_empty_table_reads_zero(self):
        self.assertEqual(self.visits(event(ua="curl/8.7")), 0)

    def test_no_ip_address_is_stored(self):
        self.visits(event())
        stored = json.dumps(self.table.items)
        self.assertNotIn("203.0.113.7", stored)
        marker = next(k for k in self.table.items if k.startswith("v#"))
        self.assertEqual(len(marker), 2 + 64)
        self.assertIn("expires_at", self.table.items[marker])

    def test_ipv6_viewer_address(self):
        self.assertEqual(h.client_ip({"cloudfront-viewer-address": "2001:db8::1:443"}), "2001:db8::1")

    def test_forwarded_for_fallback(self):
        self.assertEqual(h.client_ip({"x-forwarded-for": "203.0.113.9, 10.0.0.1"}), "203.0.113.9")

    def test_digest_changes_with_day_and_salt(self):
        a = h.visitor_digest("1.2.3.4", "ua", "2026-12-10", "s")
        self.assertNotEqual(a, h.visitor_digest("1.2.3.4", "ua", "2026-12-11", "s"))
        self.assertNotEqual(a, h.visitor_digest("1.2.3.4", "ua", "2026-12-10", "t"))

    def test_other_methods_rejected(self):
        res = h.handler(event(method="POST"), None)
        self.assertEqual(res["statusCode"], 405)
        self.assertEqual(self.table.items, {})

    def test_unexpected_errors_propagate(self):
        class Broken(FakeTable):
            def put_item(self, **_):
                raise RuntimeError("throttled")

        h._table = Broken()
        with self.assertRaises(RuntimeError):
            h.handler(event(), None)


if __name__ == "__main__":
    unittest.main()
