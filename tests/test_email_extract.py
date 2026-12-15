"""Tests for tools/email_extract.py — extract_emails and the CLI."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tools.email_extract import extract_emails, extract_phones, main


class ExtractEmailsTests(unittest.TestCase):
    def test_extracts_plain_address(self):
        self.assertEqual(
            extract_emails("Apply at jobs@acme.pk or HR@ACME.PK"),
            ["jobs@acme.pk", "HR@ACME.PK"],
        )

    def test_filters_junk_domains(self):
        text = "a@example.com b@sentry.io c@w3.org d@schema.org real@company.com"
        self.assertEqual(extract_emails(text), ["real@company.com"])

    def test_filters_image_urls(self):
        text = "logo@2x.png icon.png@cdn mail img@photo.jpg real@company.io"
        self.assertEqual(extract_emails(text), ["real@company.io"])

    def test_dedupes_case_insensitive_preserving_first_order(self):
        text = "Contact HR@Acme.com then hr@acme.com then other@b.io"
        self.assertEqual(extract_emails(text), ["HR@Acme.com", "other@b.io"])

    def test_returns_empty_list_for_no_match(self):
        self.assertEqual(extract_emails("no addresses here"), [])

    def test_strips_trailing_period_from_sentence(self):
        # "Write to jobs@acme.pk." must yield the address, not a trailing dot.
        self.assertEqual(extract_emails("Write to jobs@acme.pk."), ["jobs@acme.pk"])


class ExtractPhonesTests(unittest.TestCase):
    def test_extracts_pakistani_mobile(self):
        self.assertEqual(
            extract_phones("WhatsApp 0300-1234567 or +92 321 9876543"),
            ["0300-1234567", "+92 321 9876543"],
        )

    def test_extracts_nanp_format(self):
        self.assertEqual(extract_phones("Call (415) 555-1234 today"), ["(415) 555-1234"])

    def test_ignores_dates_and_short_runs(self):
        text = "posted 2026-12-14 deadline 1500000 call 12345"
        self.assertEqual(extract_phones(text), [])

    def test_ignores_all_same_digit_runs(self):
        self.assertEqual(extract_phones("dial 000000000000"), [])

    def test_dedupes_by_digits(self):
        self.assertEqual(
            extract_phones("reach +92 300 1234567 then +92-300-1234567"),
            ["+92 300 1234567"],
        )

    def test_returns_empty_list_for_no_match(self):
        self.assertEqual(extract_phones("no numbers here"), [])

    def test_ignores_numbers_inside_urls_and_words(self):
        self.assertEqual(
            extract_phones("see https://x.com/1234567890 and id1234567890x"),
            [],
        )


class CliTests(unittest.TestCase):
    def test_cli_reads_file_and_prints_json(self):
        with tempfile.NamedTemporaryFile(
            "w", suffix=".txt", delete=False, encoding="utf-8"
        ) as f:
            f.write("Reach us at hr@bigco.com")
            path = f.name
        out, err, code = io.StringIO(), io.StringIO(), None
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["--file", path])
        self.assertEqual(code, 0)
        self.assertEqual(
            json.loads(out.getvalue()),
            {"emails": ["hr@bigco.com"], "phones": []},
        )
        self.assertEqual(err.getvalue(), "")
        Path(path).unlink()

    def test_cli_reads_stdin_when_no_file(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main([], stdin=io.StringIO("mail apply@site.org thanks"))
        self.assertEqual(code, 0)
        self.assertEqual(
            json.loads(out.getvalue()),
            {"emails": ["apply@site.org"], "phones": []},
        )

    def test_cli_unreadable_file_errors_json(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = main(["--file", "/nonexistent/nope.txt"])
        self.assertEqual(code, 1)
        payload = json.loads(err.getvalue())
        self.assertEqual(payload["code"], "file_not_found")
        self.assertIn("error", payload)


if __name__ == "__main__":
    unittest.main()
