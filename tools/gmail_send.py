"""Send an application email via Gmail SMTP (app password auth).

CLI contract (portal-CLI style):
  python tools/gmail_send.py --test
  python tools/gmail_send.py --to <addr> [--to <addr>...] --subject <s>
      --body-file <path> [--attach <file>...]
  success -> {"status": "sent", "to": [...], "subject": "..."} on stdout, exit 0
  failure -> {"error": "...", "code": "..."} on stderr, exit 1

Config: gmail_config.json at the repo root: {"email": "...", "app_password": "..."}
The app password is never written to stdout, stderr, or any log.
"""

import json
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "gmail_config.json"
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587


def _fail(code: str, message: str) -> int:
    print(json.dumps({"error": message, "code": code}), file=sys.stderr)
    return 1


def load_config(config_path: Path) -> dict | None:
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not data.get("email") or not data.get("app_password"):
        return None
    return data


def _attachment_subtype(path: Path) -> str:
    suffix = path.suffix.lstrip(".").lower()
    return suffix or "octet-stream"


def main(argv: list[str] | None = None, config_path: Path | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    config_path = DEFAULT_CONFIG_PATH if config_path is None else Path(config_path)

    recipients: list[str] = []
    subject: str | None = None
    body_file: str | None = None
    attachments: list[str] = []
    is_test = False

    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--test":
            is_test = True
            i += 1
        elif arg == "--to":
            if i + 1 >= len(argv):
                return _fail("bad_args", "--to requires an address")
            recipients.append(argv[i + 1])
            i += 2
        elif arg == "--subject":
            if i + 1 >= len(argv):
                return _fail("bad_args", "--subject requires a value")
            subject = argv[i + 1]
            i += 2
        elif arg == "--body-file":
            if i + 1 >= len(argv):
                return _fail("bad_args", "--body-file requires a path")
            body_file = argv[i + 1]
            i += 2
        elif arg == "--attach":
            if i + 1 >= len(argv):
                return _fail("bad_args", "--attach requires a path")
            attachments.append(argv[i + 1])
            i += 2
        else:
            return _fail("bad_args", f"unknown argument: {arg}")

    config = load_config(config_path)
    if config is None:
        return _fail(
            "config_missing",
            f"missing or invalid config at {config_path.name} (see SETUP.md: Gmail application sending)",
        )

    if is_test:
        recipients = [config["email"]]
        subject = subject or "Gmail send test"
        body_file = body_file or None
        if body_file is None:
            body = "Test email from ai-job-search gmail_send.py. Safe to ignore."
        else:
            try:
                body = Path(body_file).read_text(encoding="utf-8")
            except OSError:
                return _fail("body_missing", f"cannot read body file: {body_file}")
    else:
        if not recipients:
            return _fail("no_recipient", "at least one --to address is required (or use --test)")
        if body_file is None:
            return _fail("body_missing", "--body-file is required")
        try:
            body = Path(body_file).read_text(encoding="utf-8")
        except OSError:
            return _fail("body_missing", f"cannot read body file: {body_file}")

    for path in attachments:
        if not Path(path).is_file():
            return _fail("attach_missing", f"attachment not found: {path}")

    msg = EmailMessage()
    msg["From"] = config["email"]
    msg["To"] = ", ".join(recipients)
    msg["Subject"] = subject or ""
    msg.set_content(body)
    for path in attachments:
        file_path = Path(path)
        msg.add_attachment(
            file_path.read_bytes(),
            maintype="application",
            subtype=_attachment_subtype(file_path),
            filename=file_path.name,
        )

    try:
        server = smtplib.SMTP(SMTP_HOST, SMTP_PORT)
    except OSError as exc:
        return _fail("smtp_send", f"cannot connect to {SMTP_HOST}: {exc}")
    try:
        server.starttls()
    except (smtplib.SMTPException, OSError) as exc:
        return _fail("smtp_send", f"STARTTLS failed: {exc}")
    try:
        server.login(config["email"], config["app_password"])
    except smtplib.SMTPAuthenticationError:
        return _fail("smtp_auth", "Gmail rejected the credentials (check the app password)")
    except smtplib.SMTPServerDisconnected:
        # Live-verified 2026-12-14: Gmail drops the connection during login on
        # some invalid-credential attempts instead of replying 535.
        return _fail("smtp_auth", "Gmail dropped the connection during login (check the app password)")
    except (smtplib.SMTPException, OSError) as exc:
        return _fail("smtp_send", f"login failed: {exc}")
    try:
        server.send_message(msg)
    except (smtplib.SMTPException, OSError) as exc:
        return _fail("smtp_send", f"send failed: {exc}")
    finally:
        try:
            server.quit()
        except Exception:
            pass

    print(json.dumps({"status": "sent", "to": recipients, "subject": subject or ""}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
