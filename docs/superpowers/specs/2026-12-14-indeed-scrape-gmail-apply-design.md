# Design: Indeed Browser Scraping, Email Extraction, and Gmail Application Sending

**Date:** 2026-12-14
**Status:** Approved approaches (A1 + email extraction + B1), pending builder check

## Intent and why

The job-application loop in this repo today: `/scrape` finds postings (LinkedIn, freehire, Danish demos), `/apply` drafts CV + cover letter, everything is submitted by hand through portal forms. The user wants to **scale the loop**: search Indeed instead of LinkedIn, find postings that accept a **direct email application** (many smaller employers publish `apply@...` in the posting text), and submit the compiled PDFs **by email quickly** through a configured Gmail account — then keep the existing tracking (`job_search_tracker.csv`, `/gmail-sync`, `/outcome`) working unchanged.

"I think" the underlying goal is: more applications submitted per day with less clicking, with email as the fast path around portal forms.

## Goals

1. **`/indeed` command** — search Indeed from the user's real browser (the browse extension), extract job cards (title, company, location, date, url, description), write them into `job_scraper/seen_jobs.json` using the existing schema plus an additive `emails` field.
2. **Email extraction** — every posting text we fetch (Indeed detail pages, and freehire/other detail fetches during `/scrape`) is scanned for email addresses; results are surfaced in the results table so the user can see at a glance which postings accept email applications.
3. **`/apply-email` command** — compose an application email (subject, body grounded in the profile, CV + cover letter PDFs attached), **show the full draft, wait for explicit approval, then send** via Gmail SMTP; log the send to the tracker and `outcome.md` append-only, same conventions as `/gmail-sync`.
4. **Gmail configuration** — a one-time setup that writes `gmail_config.json` (sender address + Gmail app password), documented and gitignored, with a `--test` send-to-self verification.
5. **Turn off LinkedIn search** — set `enabled: false` in `.agents/skills/linkedin-search/SKILL.md` frontmatter (user: "avoid linkedin jobs"). The toggle exists for exactly this and keeps the skill installed.

## Non-goals

- No automated form-filling on any portal (email only, plus the existing manual `/apply` flow).
- No bulk/mass sending. One approved email per approval, ever. No mailing loops, no follow-up automation.
- No Gmail API / OAuth / GCP project (option B2 rejected — app-password SMTP covers the need with zero new dependencies).
- No changes to `/gmail-sync` (read path stays as-is).
- No solving CAPTCHAs programmatically. If Indeed shows one, the flow hands the browser tab to the user.

## Constraints

- **Indeed is walled to scripts** (verified 2026-12-14: HTTP 403 + CAPTCHA with plain fetch and with full browser headers; robots.txt disallows `/jobs` paths). Only a real browser session works, hence A1.
- **Personal-use-only, low volume:** 2–3 search pages (~20–30 postings) per run, matching the `linkedin-search` ToS posture. Prominent warning in the command doc.
- **Credentials never committed:** `gmail_config.json` is gitignored (added to `.gitignore`); only `gmail_config.example.json` is tracked. The app password is never echoed to output, logs, or chat.
- **Zero new runtime dependencies:** sending uses Python stdlib `smtplib`/`email` (Python 3.14 already present, `salary_lookup.py` precedent). The Indeed command drives the existing browse MCP — no npm packages.
- **Approval-before-write philosophy** (`/gmail-sync` precedent): nothing is sent or logged before the user explicitly approves the rendered draft.
- **Output conventions:** the Indeed extraction and `gmail_send.py` errors follow the portal-CLI contract — machine-readable JSON on stdout, `{ "error": ..., "code": ... }` on stderr, exit 1 on failure.

## Approaches considered

### A. Getting Indeed jobs

| Option | Description | Verdict |
|---|---|---|
| **A1. Real-browser scrape** | New `/indeed` command drives the user's Chrome via the browse extension: navigate to Indeed search, extract cards from the live DOM, open detail pages, extract description + emails | **Picked.** Only option that passes the verified CAPTCHA wall; reuses infrastructure the user already has |
| **A2. WebSearch `site:indeed.com`** | Zero-code fallback queries | Rejected as primary (thin, no detail pages) — remains the fallback line in `search-queries.md` |
| **A3. Skip Indeed, email-rich sources only** | Target boards/forums that publish emails | Rejected as primary (user explicitly asked for Indeed) — but the **email-extraction half of A3 ships anyway** as goal 2, applied to all sources |

### B. Sending via Gmail

| Option | Description | Verdict |
|---|---|---|
| **B1. App password + SMTP** | `tools/gmail_send.py` (stdlib smtplib, STARTTLS on smtp.gmail.com:587), config in gitignored `gmail_config.json` | **Picked.** ~10-minute setup, zero dependencies, works in any agent runtime that can run Python |
| **B2. Gmail API (OAuth)** | Official API, GCP project + OAuth client | Rejected: heavier setup for no needed capability (send + attach is all we need) |
| **B3. MCP connector** | Reuse claude.ai Gmail connector | Rejected: read-only and not available in this runtime |

## Decided (as approved)

- **A1 + B1 + email extraction**, as stated to the user and approved with "your recommendation".
- **Sending is always approval-gated:** the command renders the exact recipient(s), subject, body, and attachment list, and stops. Send happens only on an explicit yes.
- **LinkedIn disabled via the existing `enabled: false` toggle** — the only file the scraper is permitted to edit for opt-outs, and the user has confirmed it.
- **`seen_jobs.json` gains an additive `emails` field** (`[]` when none found). Existing entries without the field are untouched; `/rank`'s additive fields are not disturbed.
- **Email extraction regex** over decoded posting text: `[\w.+-]+@[\w-]+\.[\w.]{2,}`, filtered against a small junk list (`example.com`, `sentry.io`, `w3.org`, `schema.org`, image/CDN hosts) and deduped case-insensitively. Extracted emails are **surfaced, never auto-used** — the user picks which address to apply to.
- **`/apply-email` flow:** resolve target (tracker row or `company role` args) → require the compiled PDFs (`cv/main_<company>_<role>.pdf`, `cover_letters/cover_<company>_<role>.pdf`; if missing, tell the user to run `/apply` + compile first) → build draft (subject per `03-writing-style.md` headline formula, body forward-looking and grounded in `01-candidate-profile.md`, salutation "Dear Hiring Manager" unless a named contact is in the posting) → render draft for approval → on yes, send → append to tracker `notes` and `outcome.md` Notes (`YYYY-MM-DD (via /apply-email): sent to <address>, subject "<subject>"`) → report.
- **Config setup:** `/apply-email` Step 0 detects a missing `gmail_config.json`, offers to create it (asks for sender address + app password, writes the file with 600-ish discipline: never printed back), then runs `python tools/gmail_send.py --test` (sends a self-test email) before any real send. Setup instructions also added to `SETUP.md`.
- **`gmail_send.py` interface:** `--test` | `--to <addr>` (repeatable) `--subject <s>` `--body-file <path>` `--attach <pdf>` (repeatable). Reads `gmail_config.json` relative to repo root. JSON success payload on stdout.

## Builder-check round (2026-12-14) — decisions

The reviewer's six questions resolved as follows (user picked Option 1 on Q1; the remaining five are builder-check calls, confirmed unopposed):

1. **Pipeline survival for Indeed postings (user decision: Option 1).** `/indeed` persists the full posting text in two places: an additive `description` field in `seen_jobs.json`, and a per-posting file `documents/postings/<company>_<role>.md` (folder exists and is gitignored, matching `documents/README.md` conventions). `rank.md` and `apply.md` each gain one fallback rule: *if fetching the posting URL fails, use the stored description (`seen_jobs.json` → `documents/postings/` → ask the user to paste the text, in that order)*. Indeed jobs therefore flow through scrape → rank → apply as first-class entries. `rank.md` and `apply.md` are added to the builder's file list for exactly these fallback edits and nothing else.
2. **Tracker row creation in `/apply-email`.** If no tracker row exists for the target, create one at send time in the live 5-column schema: `company, role, date (today), status=applied, notes="via /apply-email to <addr>"`. This keeps the primary new-user path (Indeed → send, never having run `/outcome`) unblocked; the schema matches what `/outcome` and `/scrape` Step 6 already write, so `/setup` calibration is unaffected.
3. **Gmail account identity.** The sending account should be the same account the Gmail MCP connector reads for `/gmail-sync`; setup warns loudly when they differ (replies would land in an unsynced inbox) but does not block the send.
4. **Email-extraction code home:** new `tools/email_extract.py` with `tests/test_email_extract.py` (repo uses `unittest`). Invoked by instructions in `job-scraper/SKILL.md` (for `/scrape` detail fetches) and by the `/indeed` flow; not embedded in `gmail_send.py`.
5. **Runtime gate for `/indeed`:** Step 0 checks browse-tool availability first (mirrors `/gmail-sync`'s MCP prerequisite gate) and stops with setup instructions if missing; `SETUP.md` gains the extension-pairing note.
6. **Indeed tag:** `portal: "indeed-browser"` on `/indeed` entries. `job-scraper/SKILL.md` notes that command-sourced entries are exempt from the health check's yield-history probe (there is no CLI to probe), so the heuristic never misattributes them.

## What's left to the builder

- Discover Indeed's live DOM anchors during implementation (card selectors, pagination `&start=` param, detail description container) and record them in the command file the way `url-reference.md` records them for portal skills.
- The two fallback-rule edits in `rank.md` and `apply.md` (builder-check decision 1) — minimal, additive, nothing else in those files changes.
- The CAPTCHA/blocked handoff wording (hand the tab to the user via `handoff`, never solve it).
- Exact email body wording (must obey `03-writing-style.md`: no em-dashes, no clichés, forward-looking, ~200 words).
- Tests: `gmail_send.py` unit tests with a mocked SMTP connection (happy path, missing config, bad credentials → JSON error, attachment missing); email-extraction unit tests (junk filter, dedupe, plain-text posting).
- The `.gitignore` entries (`gmail_config.json`) and `SETUP.md` section.

## Risks

- **Indeed markup/CAPTCHA policy changes** → the command degrades to a clear "browser blocked, solve the CAPTCHA in the opened tab or try later" message; extraction anchors are isolated in one place for quick fixes.
- **App password requires 2-Step Verification** on the Google account; if the user can't enable it, B1 is blocked and B2 (OAuth) becomes the fallback — revisit only if that happens.
- **Attachment size:** Gmail caps ~25 MB per message; compiled PDFs are ~50 KB. No action needed.
- **Sender reputation:** low volume + approval gate keeps this well clear of spam territory; the design explicitly forbids bulk behavior.
