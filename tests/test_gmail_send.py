"""Tests for tools/gmail_send.py — CLI validation, SMTP flow, password hygiene."""

import io
import json
import smtplib
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from tools.gmail_send import main

PASSWORD = "hunter2"


def write_config(directory: Path, email: str = "me@gmail.com") -> Path:
    path = directory / "gmail_config.json"
    path.write_text(
        json.dumps({"email": email, "app_password": PASSWORD}), encoding="utf-8"
    )
    return path


def write_body(directory: Path, text: str = "Hello") -> Path:
    path = directory / "body.txt"
    path.write_text(text, encoding="utf-8")
    return path


class GmailSendTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def run_main(self, argv, config_path):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv, config_path=config_path)
        return code, out.getvalue(), err.getvalue()

    def test_missing_config_returns_config_missing(self):
        code, out, err = self.run_main(
            ["--to", "a@b.com", "--subject", "s", "--body-file", str(write_body(self.dir))],
            config_path=self.dir / "nope.json",
        )
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(err)["code"], "config_missing")
        self.assertEqual(out, "")

    def test_missing_body_file_returns_body_missing(self):
        config = write_config(self.dir)
        code, _, err = self.run_main(
            ["--to", "a@b.com", "--subject", "s", "--body-file", str(self.dir / "nope.txt")],
            config_path=config,
        )
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(err)["code"], "body_missing")

    def test_missing_attachment_returns_attach_missing(self):
        config = write_config(self.dir)
        with mock.patch("tools.gmail_send.smtplib.SMTP") as smtp_cls:
            code, _, err = self.run_main(
                [
                    "--to", "a@b.com",
                    "--subject", "s",
                    "--body-file", str(write_body(self.dir)),
                    "--attach", str(self.dir / "nope.pdf"),
                ],
                config_path=config,
            )
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(err)["code"], "attach_missing")
        smtp_cls.assert_not_called()

    def test_no_recipient_returns_no_recipient(self):
        config = write_config(self.dir)
        code, _, err = self.run_main(
            ["--subject", "s", "--body-file", str(write_body(self.dir))],
            config_path=config,
        )
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(err)["code"], "no_recipient")

    @mock.patch("tools.gmail_send.smtplib.SMTP")
    def test_send_success_uses_smtp_and_prints_json(self, smtp_cls):
        config = write_config(self.dir)
        code, out, err = self.run_main(
            [
                "--to", "hiring@co.com",
                "--to", "hr@co.com",
                "--subject", "Application",
                "--body-file", str(write_body(self.dir)),
            ],
            config_path=config,
        )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        payload = json.loads(out)
        self.assertEqual(payload["status"], "sent")
        self.assertEqual(payload["to"], ["hiring@co.com", "hr@co.com"])
        self.assertEqual(payload["subject"], "Application")
        server = smtp_cls.return_value
        server.starttls.assert_called_once()
        server.login.assert_called_once_with("me@gmail.com", PASSWORD)
        server.send_message.assert_called_once()
        server.quit.assert_called_once()

    def test_auth_failure_never_leaks_password(self):
        config = write_config(self.dir)
        with mock.patch("tools.gmail_send.smtplib.SMTP") as smtp_cls:
            smtp_cls.return_value.login.side_effect = smtplib.SMTPAuthenticationError(
                535, b"bad credentials"
            )
            code, out, err = self.run_main(
                [
                    "--to", "a@b.com",
                    "--subject", "s",
                    "--body-file", str(write_body(self.dir)),
                ],
                config_path=config,
            )
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(err)["code"], "smtp_auth")
        self.assertNotIn(PASSWORD, out + err)

    def test_login_disconnect_is_auth_error_not_send_error(self):
        # Gmail drops the connection during login on some invalid-credential
        # attempts (verified live 2026-12-14) instead of replying 535.
        config = write_config(self.dir)
        with mock.patch("tools.gmail_send.smtplib.SMTP") as smtp_cls:
            smtp_cls.return_value.login.side_effect = smtplib.SMTPServerDisconnected(
                "Connection unexpectedly closed"
            )
            code, out, err = self.run_main(
                [
                    "--to", "a@b.com",
                    "--subject", "s",
                    "--body-file", str(write_body(self.dir)),
                ],
                config_path=config,
            )
        self.assertEqual(code, 1)
        payload = json.loads(err)
        self.assertEqual(payload["code"], "smtp_auth")
        self.assertNotIn(PASSWORD, out + err)
        smtp_cls.return_value.send_message.assert_not_called()

    @mock.patch("tools.gmail_send.smtplib.SMTP")
    def test_test_flag_sends_to_config_address(self, smtp_cls):
        config = write_config(self.dir, email="self@gmail.com")
        code, out, _ = self.run_main(["--test"], config_path=config)
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["status"], "sent")
        self.assertEqual(payload["to"], ["self@gmail.com"])
        sent_msg = smtp_cls.return_value.send_message.call_args.args[0]
        self.assertEqual(sent_msg["To"], "self@gmail.com")


if __name__ == "__main__":
    unittest.main()
