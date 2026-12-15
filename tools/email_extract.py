"""Extract email addresses and phone numbers from free text (job postings, posts).

CLI contract (portal-CLI style):
  python tools/email_extract.py [--file <path>]   # stdin when --file absent
  success -> {"emails": [...], "phones": [...]} on stdout, exit 0
  failure -> {"error": "...", "code": "..."} on stderr, exit 1
"""

import json
import re
import sys

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]{2,}", re.IGNORECASE)

# Three shapes seen in hiring posts: international (+92 300 1234567),
# local mobile/landline (0300-1234567), and NANP ((415) 555-1234).
# Lookbehind/lookahead keep numbers glued to words, URLs, and dates out.
PHONE_RE = re.compile(
    r"(?<![\w@./])("
    r"\+\d[\d\s().-]{7,14}\d"
    r"|0\d{2,4}[\s.-]?\d{6,8}"
    r"|\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}"
    r")(?![\w@./])"
)

JUNK_DOMAINS = {
    "example.com",
    "example.org",
    "example.net",
    "sentry.io",
    "w3.org",
    "schema.org",
}

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp")
IMAGE_LOCAL_PREFIXES = ("image", "img", "logo", "icon")


def extract_emails(text: str) -> list[str]:
    """Return unique email addresses found in text, in first-seen order.

    Filters placeholder domains, image/CDN false positives, and
    case-insensitive duplicates (keeping the first spelling seen).
    """
    seen: set[str] = set()
    results: list[str] = []
    for match in EMAIL_RE.findall(text):
        candidate = match.rstrip(".")
        if "@" not in candidate:
            continue
        local, domain = candidate.rsplit("@", 1)
        domain = domain.lower()
        if domain in JUNK_DOMAINS:
            continue
        if domain.endswith(IMAGE_EXTENSIONS):
            continue
        if local.lower().startswith(IMAGE_LOCAL_PREFIXES):
            continue
        key = candidate.lower()
        if key in seen:
            continue
        seen.add(key)
        results.append(candidate)
    return results


def extract_phones(text: str) -> list[str]:
    """Return unique phone numbers found in text, in first-seen order.

    Dedupes on the digit string, so the same number spelled "+92 300 1234567"
    and "+92-300-1234567" collapses to one entry. Filters digit runs that are
    all the same digit and out-of-range lengths.
    """
    seen: set[str] = set()
    results: list[str] = []
    for match in PHONE_RE.findall(text):
        raw = match.strip().rstrip(".,;:")
        digits = re.sub(r"\D", "", raw)
        if not 10 <= len(digits) <= 15:
            continue
        if len(set(digits)) == 1:
            continue
        if digits in seen:
            continue
        seen.add(digits)
        results.append(raw)
    return results


def main(argv: list[str] | None = None, stdin=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    stdin = sys.stdin if stdin is None else stdin

    text = None
    i = 0
    while i < len(argv):
        if argv[i] == "--file":
            if i + 1 >= len(argv):
                print(
                    json.dumps({"error": "--file requires a path", "code": "bad_args"}),
                    file=sys.stderr,
                )
                return 1
            try:
                with open(argv[i + 1], encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError as exc:
                print(
                    json.dumps({"error": f"cannot read file: {exc}", "code": "file_not_found"}),
                    file=sys.stderr,
                )
                return 1
            i += 2
        else:
            print(
                json.dumps({"error": f"unknown argument: {argv[i]}", "code": "bad_args"}),
                file=sys.stderr,
            )
            return 1

    if text is None:
        text = stdin.read()

    print(json.dumps({"emails": extract_emails(text), "phones": extract_phones(text)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
