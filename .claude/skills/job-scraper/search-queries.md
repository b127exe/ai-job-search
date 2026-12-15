# Search Queries for Job Scraper

<!-- Populated by /setup. Target market: remote international + Pakistan (Karachi). -->

## Installed portal CLIs (primary for `/scrape`)

`/scrape` discovers every portal skill under `.agents/skills/*/SKILL.md` and runs its CLI first. For this profile the primary CLI is `freehire-search` (country-agnostic, remote-friendly); `linkedin-search` is **disabled 2026-12-14 at the user's request** (so `/scrape` skips it) and `/indeed` is the primary source overall. The Danish demos (jobindex, jobbank, jobdanmark, jobnet) are installed but not relevant to this market - skip them unless explicitly asked.

The `site:` query templates below are the **WebSearch fallback** - for portals without a CLI, company career pages, or when a CLI fails.

## Search Sites

Primary:
- **pk.indeed.com / indeed.com (via `/indeed`, real-browser)** - Indeed is script-walled (403 + CAPTCHA), so `/indeed` drives your browser; this is the primary source now (LinkedIn CLI disabled 2026-12-14). WebSearch fallback: `site:indeed.com "full stack developer" Karachi`
- **LinkedIn content search (via `/linkedin-posts`, real-browser)** - hiring *posts* from recruiters (often with email/phone in the post text), separate from the disabled LinkedIn jobs CLI; wired into `/pipeline` as the `linkedin-posts` platform
- **freehire.me** - country-agnostic aggregator, good remote coverage; covered by `freehire-search` CLI
- **rozee.pk** - Pakistan's general job board (WebSearch fallback)

Secondary (company career pages via Google):
- Direct Google searches with `site:` filters for known target companies

## Query Categories

Queries are grouped by priority. Each query should be combined with your location terms (Karachi, Pakistan, Remote) where the site supports it.

### Priority 1: Full-Stack Developer (AI-leaning)

These match your strongest and most desired career direction.

```
site:indeed.com/jobs "Full Stack Developer" Karachi
site:indeed.com "Full Stack Developer" remote
site:indeed.com "Full Stack Engineer" Pakistan
"Full Stack Developer" "Next.js" remote jobs
site:indeed.com "full stack developer" AI remote
```

### Priority 2: AI / LLM Application Engineer

Your stated objective - AI-powered agentic solutions - plus the CV's Python/ML exposure.

```
site:indeed.com "AI Engineer" remote
"LLM application developer" OR "AI applications engineer" remote Pakistan
site:indeed.com "Python Developer" AI
```

### Priority 3: Adjacent roles

Backend and Laravel/PHP roles where your depth is largest.

```
site:indeed.com "Backend Developer" Laravel remote
site:indeed.com "backend engineer" Python Pakistan
"Node.js developer" OR "React developer" remote Pakistan
```

### Priority 4: Broader Technical

Wider net for general technical roles.

```
site:indeed.com "software engineer" Pakistan
site:rozee.pk developer Karachi
"software engineer" "React" "Python" Pakistan
```

## Location Filter

When evaluating results, verify the job location is within your constraints. Define acceptable areas:
- **Ideal:** Remote (any country, async-friendly with PK timezone overlap)
- **Acceptable:** Karachi on-site/hybrid; anywhere in Pakistan
- **Borderline:** Remote roles requiring frequent overlap with US/EU daytime hours (flag for discussion)
- **Too far:** Any role requiring relocation outside Pakistan

## Date Filter

Only include jobs posted within the last 14 days, or with an application deadline that has not yet passed. If a posting date cannot be determined, include it but flag as "date unknown".

## Adapting Queries

If the user specifies a focus area, select queries from the matching category and also generate 2-3 custom queries for that focus. For example:
- "/scrape ai" -> Priority 2 queries + custom AI-focus queries
