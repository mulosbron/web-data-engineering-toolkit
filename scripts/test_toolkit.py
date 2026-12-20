#!/usr/bin/env python3
"""Offline tests. A loopback server stands in for websites and the Apify API. No request leaves this machine.

  python -m unittest scripts/test_toolkit.py -v
"""
from __future__ import annotations

import contextlib
import http.server
import importlib.util
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import apify_actor  # noqa: E402
import audit_scraper  # noqa: E402
import browser_check  # noqa: E402
import clean_records  # noqa: E402
import diff_datasets  # noqa: E402
import page_extract  # noqa: E402
import paper_search  # noqa: E402
import record_io  # noqa: E402
import robots_check  # noqa: E402
import validate_records  # noqa: E402
import video_transcript  # noqa: E402

PAGE = """<!doctype html><html lang="en"><head><title>Shop &amp; Co</title>
<meta property="og:title" content="Shop"><link rel="canonical" href="/shop">
<script type="application/ld+json">{"@graph":[{"@type":"Product","name":"Lamp","offers":{"price":"19.90"}},{"@type":"Organization"}]}</script>
<script type="application/ld+json">{broken</script></head><body><h1>Lamps</h1>
<table><caption>Stock</caption><tr><th>Name</th><th>Qty</th></tr><tr><td>Lamp <b>A</b></td><td>3</td></tr>
<tr><td>Nest<table><tr><td>inner</td></tr></table></td><td>1</td></tr></table>
<a href="/p/1">Lamp</a><a href="#top">top</a><a href="javascript:x()">no</a></body></html>"""
ROBOTS = "User-agent: *\nDisallow: /private\nAllow: /private/open\nDisallow: /*.pdf$\nCrawl-delay: 2\n\nSitemap: https://e.com/s.xml\n"


class Handler(http.server.BaseHTTPRequestHandler):
    seen: list = []
    status = "SUCCEEDED"

    def log_message(self, *args):
        pass

    def reply(self, body, kind="application/json", code=200):
        data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def handle_any(self):
        length = int(self.headers.get("Content-Length") or 0)
        Handler.seen.append((self.command, self.path, self.headers.get("Authorization"), self.rfile.read(length)))
        path = self.path.split("?")[0]
        run = {"id": "run1", "status": Handler.status, "defaultDatasetId": "ds1", "usageTotalUsd": 0.01}
        if path == "/robots.txt":
            self.reply(ROBOTS, "text/plain")
        elif path == "/page":
            self.reply(PAGE, "text/html; charset=utf-8")
        elif path == "/v2/acts/me~thing/runs":
            self.reply({"data": {**run, "status": "READY"}}, code=201)
        elif path == "/v2/actor-runs/run1/abort":
            self.reply({"data": {**run, "status": "ABORTING"}})
        elif path == "/v2/actor-runs/run1":
            self.reply({"data": run})
        elif path == "/v2/datasets/ds1/items":
            self.reply([{"a": 1}, {"a": 2, "b": "x, \"y\"\nz" + "w" * 300}])
        elif path == "/v2/datasets/ds1":
            self.reply({"data": {"itemCount": 2}})
        else:
            self.reply({"error": {"message": "nope"}}, code=404)

    do_GET = do_POST = handle_any


def run(module, *args) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = module.main([str(a) for a in args])
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class ServerCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        Handler.seen, Handler.status = [], "SUCCEEDED"
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def file(self, name, content):
        path = self.dir / name
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
        return path


class LayoutTest(unittest.TestCase):
    def test_toolkit_layout(self):
        import validate_toolkit
        self.assertEqual(validate_toolkit.check(ROOT, allow_temp=True), [])


class RobotsTest(ServerCase):
    def test_longest_match_and_wildcards(self):
        robots = robots_check.parse_robots(ROBOTS)
        for path, allowed in (("/", True), ("/private/x", False), ("/private/open/x", True), ("/a.pdf", False),
                              ("/a.pdf?x=1", True)):
            self.assertEqual(robots_check.is_allowed(robots, "bot", "https://e.com" + path)[0], allowed, path)
        self.assertEqual(robots["sitemaps"], ["https://e.com/s.xml"])

    def test_specific_group_replaces_the_general_one(self):
        robots = robots_check.parse_robots("User-agent: *\nDisallow: /\n\nUser-agent: Good\nUser-agent: Other\nDisallow: /no\n")
        self.assertTrue(robots_check.is_allowed(robots, "Good/1.0", "https://e.com/yes")[0])
        self.assertFalse(robots_check.is_allowed(robots, "other", "https://e.com/no")[0])
        self.assertFalse(robots_check.is_allowed(robots, "bad", "https://e.com/yes")[0])

    def test_cli(self):
        self.assertEqual(run(robots_check, self.base + "/page")[0], 0)
        self.assertEqual(run(robots_check, self.base + "/private/a")[0], 1)
        self.assertEqual(run(robots_check, "file:///etc/hosts")[0], 2)
        self.assertEqual(run(robots_check, "http://127.0.0.1:9/")[0], 1)


class ExtractTest(ServerCase):
    def test_page(self):
        code, out, _ = run(page_extract, self.base + "/page")
        data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(data["meta"]["title"], "Shop & Co")
        self.assertEqual(data["meta"]["canonical"], self.base + "/shop")
        self.assertEqual([i["@type"] for i in data["jsonld"]], ["Product", "Organization"])
        self.assertEqual(data["jsonld_unreadable_blocks"], 1)
        stock = next(t for t in data["tables"] if t["caption"] == "Stock")
        self.assertEqual(stock["headers"], ["Name", "Qty"])
        self.assertEqual(stock["rows"], [["Lamp A", "3"], ["Nest", "1"]])
        self.assertEqual(data["links"], [{"text": "Lamp", "url": self.base + "/p/1"}])

    def test_type_filter_and_robots(self):
        path = self.file("page.html", PAGE)
        data = json.loads(run(page_extract, path, "--only", "jsonld", "--type", "Product")[1])
        self.assertEqual([i["name"] for i in data["jsonld"]], ["Lamp"])
        self.assertEqual(run(page_extract, self.base + "/private/x")[0], 3)


class CleanTest(ServerCase):
    def test_numbers(self):
        for text, value in (("$1,234.56", 1234.56), ("1.234,56 EUR", 1234.56), ("1 299,00", 1299), ("12.5", 12.5),
                            ("1,234,567", 1234567), ("-3", -3), ("0.125", 0.125), ("1,00,000", 100000)):
            self.assertEqual(clean_records.to_number(text), value, text)
        for text in ("1,234", "1.234", "10 - 20", "free", "1,2,3"):
            with self.assertRaises(clean_records.Unclear, msg=text):
                clean_records.to_number(text)
        self.assertEqual(clean_records.to_number("1.234", ","), 1234)

    def test_dates(self):
        for text, value in (("Feb 25, 2026", "2026-02-25"), ("25 February 2026", "2026-02-25"), ("25/02/2026", "2026-02-25"),
                            ("02/25/2026", "2026-02-25"), ("2026-02-25T10:00:00Z", "2026-02-25")):
            self.assertEqual(clean_records.to_date(text, None), value, text)
        for text in ("03/04/2026", "3 days ago", "2026-02-31", "1740441600"):
            with self.assertRaises(clean_records.Unclear, msg=text):
                clean_records.to_date(text, None)
        self.assertEqual(clean_records.to_date("03/04/2026", "MDY"), "2026-03-04")

    def test_records(self):
        rules = {"fields": {"price": {"type": "price", "currency_field": "currency"}, "url": {"type": "url", "base": "https://e.com/a/"},
                            "rating": {"type": "rating"}, "stock": {"type": "boolean"}, "phone": {"type": "phone"}},
                 "dedupe_key": ["url"]}
        rows = [{"url": "x", "price": "\u20ac 5,00", "rating": "8/10", "name": " A&amp;B\u200b ", "stock": "Out of stock", "phone": "+90 (212) 555 12 34"},
                {"url": "x", "price": "5 EUR", "rating": None, "name": "N/A"}, {"url": "y", "price": "1,234"}, {"url": None}, {"url": None}]
        result, report = clean_records.clean(rows, rules)
        self.assertEqual(result[0], {"url": "https://e.com/a/x", "price": 5.0, "currency": "EUR", "rating": 4.0, "name": "A&B",
                                     "stock": False, "phone": "+902125551234"})
        self.assertEqual((len(result), report["duplicates_merged"], len(report["issues"])), (4, 1, 1))
        self.assertEqual((result[1]["price"], result[1]["price_raw"]), (None, "1,234"))

    def test_cli(self):
        rules, data = self.file("r.json", {"fields": {"p": {"type": "number"}}}), self.file("d.csv", "p,q\n1.5,=cmd()\nbad,2\n")
        out = self.dir / "o.csv"
        self.assertEqual(run(clean_records, data, "--rules", rules, "--out", out, "--spreadsheet-safe", "--strict")[0], 1)
        self.assertIn("1.5,'=cmd()", out.read_text(encoding="utf-8"))
        self.assertEqual(run(clean_records, data, "--rules", self.file("b.json", {"fields": {"p": {"type": "nope"}}}))[0], 2)

    def test_example_rules_are_valid(self):
        clean_records.check_rules(json.loads((ROOT / "tools/cleaning-rules-example.json").read_text(encoding="utf-8")))


class QualityTest(ServerCase):
    def test_validate(self):
        schema = json.loads((ROOT / "tools/record-schema-example.json").read_text(encoding="utf-8"))
        validate_records.check_schema(schema)
        good = {"name": "Lamp", "price": 5.0, "currency": "EUR", "url": "https://e.com/x", "scraped_at": "2026-12-20"}
        data = self.file("d.json", [good, {**good, "price": "5", "url": "x"}])
        path = ROOT / "tools/record-schema-example.json"
        code, out, _ = run(validate_records, data, "--schema", path, "--json")
        self.assertEqual((code, json.loads(out)["error_count"]), (1, 2))
        self.assertEqual(run(validate_records, self.file("g.json", [good]), "--schema", path, "--unique", "url")[0], 0)
        self.assertEqual(run(validate_records, self.file("e.json", []))[0], 1)
        self.assertEqual(run(validate_records, self.file("n.json", [{"a": None}, {"a": 1}]), "--max-null", "a=0.4")[0], 1)
        self.assertEqual(run(validate_records, data, "--schema", self.file("s.json", {"oneOf": []}))[0], 2)

    def test_diff(self):
        old = self.file("a.json", [{"id": 1, "p": 1, "t": 1}, {"id": 2, "p": 1}, {"id": 3}])
        new = self.file("b.json", [{"id": 1, "p": 2, "t": 9}, {"id": 4}, {"id": None}])
        code, out, _ = run(diff_datasets, old, new, "--key", "id", "--ignore", "t", "--max-drop", "0.5")
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(data["changed"], [{"key": [1], "fields": {"p": {"old": 1, "new": 2}}}])
        self.assertEqual((data["summary"]["added"], data["summary"]["removed"], data["skipped"]["new"]), (1, 2, [2]))

    def test_record_io_round_trip(self):
        rows = [{"a": "x"}, {"b": [1], "a": 'q"\n,'}]
        path = self.dir / "r.csv"
        record_io.write_text(str(path), record_io.dump_records(rows, "csv"))
        self.assertEqual(record_io.load_records(str(path)), [{"a": "x", "b": ""}, {"a": 'q"\n,', "b": "[1]"}])


class AuditTest(ServerCase):
    def test_findings(self):
        secret = "abcd1234" + "efgh5678"
        code = (f'api_key = "{secret}"\nr = requests.get(url,\n  headers=h)\nok = requests.get(url, timeout=5)\n'
                'page.wait_for_timeout(3000)\nsel = ".css-1a2b3c4"\nif r.status_code == 429: pass\n# verify=False\n')
        code_path = self.file("s.py", code)
        status, out, _ = run(audit_scraper, code_path, "--json")
        rules = {(f["rule"], f["line"]) for f in json.loads(out)["findings"]}
        self.assertEqual(status, 1)
        self.assertEqual(rules, {("hardcoded-secret", 1), ("missing-timeout", 2), ("fixed-wait", 5), ("generated-selector", 6),
                                 ("retry-after-ignored", 7)})
        self.assertNotIn(secret, out)
        self.assertEqual(run(audit_scraper, self.file("ok.py", "x = 1\n"))[0], 0)


class ApifyTest(ServerCase):
    def setUp(self):
        super().setUp()
        patch = mock.patch.dict(os.environ, {"APIFY_API_BASE": self.base, "APIFY_TOKEN": "tok"})
        patch.start()
        self.addCleanup(patch.stop)

    def test_plan_does_not_start_a_run(self):
        code, out, err = run(apify_actor, "run", "me/thing", "--input", '{"q": 1}', "--max-charge", "1")
        self.assertEqual((code, Handler.seen), (0, []))
        self.assertIn("Not started", err)
        self.assertEqual(json.loads(out)["max_charge_usd"], 1)
        self.assertEqual(run(apify_actor, "run", "me/thing", "--input", "{}")[0], 2)

    def test_run_keeps_every_field_and_hides_the_token(self):
        out = self.dir / "o.csv"
        code, _, err = run(apify_actor, "run", "me/thing", "--input", '{"q": 1}', "--max-charge", "1", "--max-items", "2",
                           "--yes", "--poll", "0", "--out", out)
        self.assertEqual(code, 0, err)
        rows = record_io.load_records(str(out))
        self.assertEqual((rows[0]["a"], len(rows[1]["b"])), ("1", 308))
        method, path, auth, body = Handler.seen[0]
        self.assertEqual((method, auth, json.loads(body)), ("POST", "Bearer tok", {"q": 1}))
        self.assertIn("maxTotalChargeUsd=1.0&maxItems=2", path)
        self.assertFalse(any("tok" in seen[1].split("?")[-1] for seen in Handler.seen))

    def test_timeout_aborts_the_run(self):
        Handler.status = "RUNNING"
        with mock.patch.object(apify_actor.time, "monotonic", side_effect=[0, 1, 10000, 10000]):
            code = run(apify_actor, "run", "me/thing", "--input", "{}", "--max-charge", "1", "--yes", "--poll", "0")[0]
        self.assertEqual(code, 1)
        self.assertEqual(Handler.seen[-1][:2], ("POST", "/v2/actor-runs/run1/abort"))

    def test_failure_and_foreign_base(self):
        Handler.status = "FAILED"
        self.assertEqual(run(apify_actor, "run", "me/thing", "--input", "{}", "--max-charge", "1", "--yes", "--poll", "0")[0], 1)
        with mock.patch.dict(os.environ, {"APIFY_API_BASE": "https://evil.example"}):
            self.assertEqual(run(apify_actor, "results", "run1")[0], 2)
        self.assertEqual(run(apify_actor, "results", "../x")[0], 2)


class PaperTest(unittest.TestCase):
    def test_ids(self):
        for text, ref in (("2310.06825", "ARXIV:2310.06825"), ("https://arxiv.org/pdf/2310.06825v2.pdf", "ARXIV:2310.06825"),
                          ("cs/0112017", "ARXIV:cs/0112017"), ("10.1000/x(1)", "DOI:10.1000/x(1)"),
                          ("https://doi.org/10.1000/a%2Fb", "DOI:10.1000/a/b"), ("pmid:123", "PMID:123"), ("a" * 40, "a" * 40)):
            self.assertEqual(paper_search.paper_ref(text), ref)
        with self.assertRaises(paper_search.LookupFailed):
            paper_search.paper_ref("some title")

    def test_arxiv_query(self):
        self.assertEqual(paper_search.arxiv_query("the graph of neural networks"), "all:graph AND all:neural AND all:networks")
        self.assertEqual(paper_search.arxiv_query('ti:"graph nets"'), 'ti:"graph nets"')

    def test_search_and_atom(self):
        payload = {"data": [{"paperId": "p", "title": "T", "authors": [{"name": "A"}], "externalIds": {"ArXiv": "1"}}]}
        with mock.patch.object(paper_search, "get", return_value=json.dumps(payload).encode()):
            code, out, _ = run(paper_search, "search", "x")
        self.assertEqual((code, json.loads(out)[0]["authors"]), (0, ["A"]))
        atom = (b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2310.06825v1</id><title>A\n B</title>'
                b"<summary>s</summary><published>2023-10-10T00:00:00Z</published><author><name>N</name></author></entry></feed>")
        self.assertEqual(paper_search.parse_atom(atom)[0]["title"], "A B")
        with mock.patch.object(paper_search, "get", side_effect=paper_search.LookupFailed("x")):
            self.assertEqual(run(paper_search, "search", "x")[0], 2)


class TranscriptTest(ServerCase):
    def test_urls(self):
        want = "https://www.youtube.com/watch?v=jNQXAC9IVRw"
        for text in ("jNQXAC9IVRw", "https://youtu.be/jNQXAC9IVRw?t=3", "https://www.youtube.com/shorts/jNQXAC9IVRw",
                     "https://m.youtube.com/watch?list=x&v=jNQXAC9IVRw"):
            self.assertEqual(video_transcript.video_url(text), want)
        for text in ("--exec=x", "https://evil.com/watch?v=jNQXAC9IVRw", "https://www.youtube.com/@chan"):
            with self.assertRaises(ValueError):
                video_transcript.video_url(text)

    def test_rolling_captions_lose_only_the_overlap(self):
        vtt = ("WEBVTT\nKind: captions\n\n00:00.000 --> 00:02.000\n \nhello<00:00:00.500><c> there</c>\n\n"
               "00:00:02.000 --> 00:00:02.010\nhello there\n \n\n00:00:02.010 --> 00:00:04.000\nhello there\nhello<00:00:03.000><c> there</c>\n\n"
               "00:00:04.000 --> 00:00:06.000\nhello there\n42\n")
        self.assertEqual([t for _, t in video_transcript.parse_vtt(vtt)], ["hello there", "hello there", "42"])

    def test_written_captions_keep_repeats_and_speakers(self):
        vtt = "WEBVTT\n\nNOTE skip me\n\n1\n00:01.000 --> 00:02.000\n<v Ann>No.\n\n2\n00:02.000 --> 00:03.000\nNo.\n\n3\n01:00:00.000 --> 01:00:01.000\nNo.\n"
        code, out, _ = run(video_transcript, "clean", self.file("c.vtt", vtt), "--timestamps")
        self.assertEqual((code, out), (0, "[0:01] Ann: No. No.\n\n[1:00:00] No.\n"))
        self.assertEqual(run(video_transcript, "clean", self.file("e.vtt", "WEBVTT\n"))[0], 4)

    def test_track_choice(self):
        info = {"subtitles": {"de": [], "en-GB": []}, "automatic_captions": {"en": [], "tr": []}}
        self.assertEqual(video_transcript.pick_track(info, ["en"], False), ("en-GB", "manual"))
        self.assertEqual(video_transcript.pick_track(info, ["tr"], False), ("tr", "auto"))
        with self.assertRaises(video_transcript.NoCaptions):
            video_transcript.pick_track(info, ["tr"], True)


class BrowserTest(ServerCase):
    def test_only_reject_buttons_match(self):
        for text in ("Reject all", "Only necessary", "Essential cookies only", "Decline"):
            self.assertTrue(browser_check.REJECT.match(text), text)
        for text in ("Accept all", "Accept", "Manage cookies", "Do not reject"):
            self.assertFalse(browser_check.REJECT.match(text), text)

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "Playwright is not installed")
    def test_page(self):
        code, out, err = run(browser_check, "page", self.base + "/page", "--wait-for", "h1", "--viewports", "desktop,mobile",
                             "--out-dir", self.dir / "shots")
        if "Executable doesn't exist" in err:
            self.skipTest("Chromium is not installed")
        self.assertIn(code, (0, 1), err)
        report = json.loads(out)
        self.assertEqual((report["status"], report["title"]), (200, "Shop & Co"))
        self.assertTrue((self.dir / "shots/mobile.png").stat().st_size > 1000)


if __name__ == "__main__":
    unittest.main()
