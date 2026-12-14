"""Tests for tools/email_extract.py — extract_emails and the CLI."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tools.email_extract import extract_emails, main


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
        self.assertEqual(json.loads(out.getvalue()), {"emails": ["hr@bigco.com"]})
        self.assertEqual(err.getvalue(), "")
        Path(path).unlink()

    def test_cli_reads_stdin_when_no_file(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main([], stdin=io.StringIO("mail apply@site.org thanks"))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue()), {"emails": ["apply@site.org"]})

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
