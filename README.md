# BriefReady – Project Brief Review

BriefReady turns a vague project request into a **draft brief** that a person
can review: what the client confirmed, what is unclear or conflicting, what is
missing, what they said is out of scope, and the questions to ask next.

Everything it produces is labelled a draft. It never presents a generated
brief as approved.

---

## Live links

| What | URL |
| --- | --- |
| Backend API | https://briefready-1-1xpt.onrender.com |
| API health check | https://briefready-1-1xpt.onrender.com/api/health |
| Frontend | https://briefready-frontend-yn39.onrender.com/ |

> **Both Render services are still running the earlier build.** The API health
> check does not report a schema version, and the frontend has no `js/core.js`.
> Redeploy the frontend first, then the backend — see
> [Redeploying the current build](#redeploying-the-current-build). Until then the
> live demo does not reflect the code in this repository.

The frontend talks to the backend URL in
[`frontend/js/api.js`](frontend/js/api.js). To point it at a different backend
without editing code, set `window.BRIEFREADY_API_BASE` before `api.js` loads.

> The backend runs on Render's free tier, so the first request after a period
> of inactivity waits for the instance to wake up. The UI says so while it
> waits instead of failing instantly.

---

## What the app actually does

**Input**

- One pasted project request, capped at 3,000 characters in the field, the
  counter and the API. The limit is set once in `app.js` (`MAX_CHARS`) and
  mirrored by `backend/app.py`; the HTML `maxlength` is only the no-JavaScript
  fallback.
- One-click sample requests, so a reviewer sees a full result in seconds.
- PII is masked in the browser with numbered placeholders
  (`[EMAIL_1]`, `[PHONE_1]`, `[UPI_1]`) and masked again on the server as a
  backup. The response reports how many items were hidden.

**Verification (the part that matters)**

Every AI claim is checked against the client's own words before it can appear
as confirmed:

- The quote must exist in the request. Case and quote style are ignored; a
  repeated phrase is matched to the mention nearest the item's own wording,
  falling back to the first. If the quote is not there, the
  item becomes **Unclear – unverified**. This also blocks fabricated
  exclusions, which used to slip through.
- An exclusion must read as an exclusion. "No later than 30 days" is a
  deadline, not a scope exclusion. Where the AI and the clause guard disagree,
  the item goes to **Unclear** instead of being moved silently.
- Hedged wording ("maybe", "if possible") and vague wording ("modern",
  "simple", "ASAP", "user-friendly", …) is never confirmed.
- "X, not Y" keeps X and treats Y as rejected, instead of negating the whole
  sentence.
- Conflicting choices are detected by rule, not just for databases: two
  different engines, one page versus several, React versus Angular, Stripe
  versus Razorpay, and similar. Exclusions are never compared against
  requirements, so "do not use MySQL" plus "use PostgreSQL" is agreement.

**Output**

- **Two-pane workspace:** the client request on the left with evidence
  highlighted, an editable draft brief on the right. Confirmed text is
  highlighted in green, unclear text in amber, with a legend underneath.
- **Draft brief** built only from confirmed items; anything unresolved is
  written as `To be confirmed`. It is a text area, so you can edit it. An
  "Edited by you" tag appears as soon as you type, and one button resets it to
  the generated version.
- **Copy brief** one click.
- **Checklist** of confirmed items to tick off with the client, plus
  "To be confirmed" rows for the gaps.
- **Client questions:** one specific question per conflict, unclear item or
  missing field, with conflicts ranked first. Copyable as **WhatsApp**,
  **Slack** or **email** text.
- **Definition of Done** split into **Confirmed** (derived from confirmed
  requirements) and **Proposed (needs approval)**.
- **Proposed blockers** for non-web projects (for example compliance, hardware
  or logistics a specialist would ask about). They are always labelled
  *Proposed (needs approval)*; the status is fixed by the schema, so the model
  cannot promote one into confirmed scope.
- A **"Draft – human review required"** banner, and exclusions labelled
  "Client-stated exclusions (confirm)".
- A collapsible **status key** explaining every label: conflict, unverified,
  hedged, vague, needs confirmation and rejected wording.
- A **print stylesheet**, so the brief and checklist can be printed without the
  controls around them.

Evidence offsets are returned as UTF‑16 code units, so a request containing
emoji still highlights the correct characters in the browser.

---

## Architecture

```text
Browser (frontend/index.html + js/app.js)
  │  1. user pastes a request
  │  2. app.js masks PII locally -> [EMAIL_1], [PHONE_1], [UPI_1]
  │  3. POST /api/analyze  (JSON, 90 s timeout, no pre-flight health call)
  ▼
Flask API (backend/app.py)
  │  4. rate limit per client IP, body size cap, CORS allowlist
  │  5. pii.py masks again (server-side backup)
  │  6. gemini_service.py: hardened prompt -> Gemini -> JSON extraction
  │        (one retry on malformed JSON, then per-item salvage)
  ▼
Verifier (backend/verifier.py)
  │  7. find_quote_span(): case- and quote-insensitive match, UTF-16 offsets
  │  8. clause_guard.py: negated / hedged / partial / clear
  │  9. detect_conflicts(): rules from dependencies.json
  │ 10. demote anything vague, unverified or disputed to Unclear
  │ 11. lock model-suggested blockers as Proposed (Needs Approval)
  ▼
risk_engine.py -> question_engine.py -> BriefResponse (schemas.py)
  ▼
Browser renders: highlighted original, editable draft, checklist, questions
```

`backend/dependencies.json` is the single source of truth for risk tiers,
question tiers, vague terms, conflict rules and item limits, so behaviour can
be tuned without code changes.

---

## Key decisions and why

| Decision | Reason |
| --- | --- |
| The verifier, not the model, decides what is "confirmed" | A model can label anything as a requirement. Only a quote that exists in the request can be confirmed, and the check is independent of the model. |
| UTF‑16 offsets for evidence | JavaScript strings are UTF‑16. Python code-point offsets shifted highlights by one unit per emoji. |
| Repeated phrases use the nearest context | Rejecting every repeat made normal requests look fabricated, but always choosing the first mention highlighted the wrong sentence. The item's own words now decide which occurrence is meant. |
| Guard vs model disagreement goes to Unclear | Silently reclassifying hid exactly the cases a human needs to see. |
| Exclusions are never compared for conflicts | A rejected option and a chosen option are agreement; comparing them produced false conflicts. |
| Rule-driven conflicts beyond databases | The old check only knew six database names. Page count, framework, provider and theme are now rules in `dependencies.json`. |
| Numbered PII placeholders | Numbered placeholders keep sentences readable and let the reply report how many items were masked. |
| 10-digit amounts are not masked as phones | A rupee or budget figure was being replaced, which corrupted the brief it was meant to protect. |
| Typed upstream errors → 429/502/503/504 | The API used to return the raw exception string with 503 for everything, leaking internals and misreporting timeouts. Provider quota errors now say "busy, wait a minute" (429) and provider outages say "unavailable" (503), instead of one generic failure. |
| Single timed request, no pre-flight health check | A cold start made the health check fail before the real request, which would then have succeeded. |
| One question per open item | The old engine reused four templates and skipped fields it did not recognise, so questions were vague and some gaps produced none. |
| DoD split into Confirmed and Proposed | A generated completion criterion is a proposal; presenting both as one list implied agreement. |

---

## Technology and versions

**AI**

- Model: `gemini-3.5-flash-lite` (default; configurable with `GEMINI_MODEL`).
  The project was planned around `gemini-2.5-flash`, and the switch is
  documented in [`backend/.env.example`](backend/.env.example). Every caller
  reads the model name from configuration, so changing it is a config edit.
- SDK: `google-genai` 3.7.0, client created lazily on first use.

**Backend** (`backend/requirements.txt`)

| Package | Version |
| --- | --- |
| Flask | 3.1.3 |
| flask-cors | 6.0.5 |
| google-genai | 3.7.0 |
| pydantic | 2.14.4 |
| python-dotenv | 1.2.4 |
| gunicorn | 23.0.0 (pinned; used by the Render start command) |

**Tests** (`backend/requirements-dev.txt`)

| Package | Version |
| --- | --- |
| pytest | 8.3.4 |

**Frontend:** plain HTML, CSS and JavaScript. No framework, no build step.

**Hosting:** Render (backend, `render.yaml`) and GitHub.

**External services:**

| Service | What it is used for | Where |
| --- | --- | --- |
| Google Gemini API | Structured extraction of candidate requirements | `backend/gemini_service.py` |
| Render | Hosts the Flask API | `render.yaml` |
| Google Fonts | DM Sans / Manrope web fonts in the UI | `frontend/index.html` |
| GitHub | Source repository | linked in the submission form |

No analytics, advertising or tracking scripts are loaded, and there is no
database: the only data that leaves the browser is the masked request text sent
to the API.

---

## Local setup

### 1. Clone

```bash
git clone https://github.com/sureshsharu31-png/BriefReady.git
cd BriefReady
```

### 2. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then add your GEMINI_API_KEY
python app.py
```

The API listens on `http://localhost:5000`.

### 3. Frontend

Serve the folder, then open `http://localhost:5500`:

```bash
python -m http.server 5500 --directory frontend
```

Add `http://localhost:5500` to `ALLOWED_ORIGINS` in `backend/.env` if you
change the port.

### Environment variables

See [`backend/.env.example`](backend/.env.example). Only `GEMINI_API_KEY` is
required; everything else has a working default. Never commit `.env`.

---

## API reference

Base URL: `https://briefready-1-1xpt.onrender.com`. Both routes return JSON.

### `GET /api/health`

Used as a deploy canary. `schema` changes whenever the response contract does,
so a stale deployment is visible from one call.

```json
{"status": "ok", "service": "BriefReady API", "model": "gemini-3.5-flash-lite", "schema": 2}
```

### `POST /api/analyze`

```bash
curl -s -X POST https://briefready-1-1xpt.onrender.com/api/analyze \
  -H "Content-Type: application/json" \
  -d '{"request": "Build a bakery site. One page only. Maybe add ordering. Launch by 15 March."}'
```

Request body: one field, `request`, a string of 1 to 3,000 characters. Bodies
over 64 KB are rejected before parsing.

Successful response (`200`):

```json
{
  "success": true,
  "original_request": "the request after server-side masking",
  "masking": {"email": 0, "phone": 0, "upi": 0, "total": 0},
  "analysis": {
    "confirmed":          [{"item": "...", "source_quote": "...", "span": [0, 0]}],
    "unclear":            [{"item": "...", "source_quote": "...", "span": [0, 0],
                            "status": "conflict | unverified | downgraded_hedged |
                                       downgraded_vague | guard_disagreement | negated_fragment",
                            "risk": "high | med | low", "note": "...", "vague_terms": []}],
    "missing":            [{"field": "...", "status": "To be confirmed", "risk": "high | med | low"}],
    "excluded":           [{"item": "...", "source_quote": "...", "reason": "..."}],
    "definition_of_done": [{"criterion": "...", "status": "Confirmed | Proposed (Needs Approval)"}],
    "proposed_blockers":  [{"item": "...", "reason": "...", "risk": "...",
                            "status": "Proposed (Needs Approval)"}],
    "questions":          [{"priority": 1, "category": "...", "question": "...", "reason": "..."}],
    "masking":            {"email": 0, "phone": 0, "upi": 0, "total": 0}
  }
}
```

`span` is a pair of **UTF-16 code-unit** offsets, so `String.slice` in the
browser highlights the right characters even after an emoji. `questions` use
`priority` 1–3 (conflict, unclear, missing); there is no `tier` field.

### Error responses

Every error has the same shape: `{"success": false, "error": "human message", "code": "machine_code"}`.

| Status | `code` | When |
| --- | --- | --- |
| 400 | `invalid_json` | Body is not valid JSON |
| 400 | `invalid_request` | `request` is not a string |
| 400 | `empty_request` | Blank or whitespace-only text |
| 400 | `request_too_long` | More than 3,000 characters |
| 405 | `method_not_allowed` | Wrong HTTP method |
| 413 | `payload_too_large` | Body over 64 KB |
| 429 | `rate_limited` | More than 20 analyses per IP per 5 minutes; includes `Retry-After` |
| 429 | `upstream_rate_limited` | Gemini quota or per-minute limit; includes `Retry-After` |
| 502 | `upstream_error` | Gemini returned something unusable |
| 503 | `not_configured` | Missing API key or SDK |
| 503 | `upstream_unavailable` | Gemini is overloaded or down |
| 504 | `upstream_timeout` | Gemini exceeded `GEMINI_TIMEOUT_MS` |

Responses carry `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`,
`Referrer-Policy: no-referrer` and `X-Frame-Options: DENY`. CORS is restricted to
`ALLOWED_ORIGINS`. Raw exception text is never returned.

---

## Tests

```bash
pip install -r backend/requirements-dev.txt
python -m pytest
```

Tests need no API key: the Gemini client is created lazily and the model call
is patched in tests. Coverage:

- `test_clause_guard.py` – negation, "cannot"/"can’t", curly apostrophes,
  "no later than", "X, not Y", hedging, and deferral ("later", "phase 2",
  "after launch", "future release").
- `test_verifier.py` – fabricated quotes and exclusions, vague demotion,
  emoji/UTF‑16 offsets, repeated phrases, case and quote-style differences,
  database and page-count conflicts, exclusions not compared, guard
  disagreement, DoD split, question coverage.
- `test_pii.py` – numbered placeholders, counts, addresses and UPI IDs at the
  end of a sentence, and the 10-digit amount exception.
- `test_question_engine.py` – one question per item, conflicts first, whole-word
  keyword matching ("shipping" is not "ip"), fields without keywords kept.
- `test_risk_engine.py` – tiers come from `dependencies.json`.
- `test_app.py` – character-limit boundaries (1, 2,999, 3,000, 3,001),
  400/413/429/502/503/504 paths, no raw exception text, server
  backup masking, CORS allowlist, `no-store`, security headers, health schema.
- `test_gemini_service.py` – lazy client, configurable model, XML prompt
  hardening, one retry on malformed JSON, per-item salvage.
- `test_contract.py` – the exact response fields the browser reads, `priority`
  as 1–3 with no `tier`, UTF‑16 span pairs, the six unclear statuses, and
  proposed blockers that can never be confirmed.

All 158 backend tests pass locally (`python -m pytest`).

### Frontend tests

The browser logic that can be tested without a DOM lives in
[`frontend/js/core.js`](frontend/js/core.js): PII masking, question wording and
the draft brief. It runs in the page and in Node.

```bash
node --test frontend/tests/core.test.js
```

13 tests cover sentence-final email/UPI masking, unique phone placeholders,
the amount exception, question grouping and copy formats, and the draft brief
(confirmed only, gaps marked, DoD split, proposed blockers kept unconfirmed).

### Round 1 test cases (TC-01 to TC-06)

The six test cases promised in the Round 1 plan run as one offline suite. It
drives the real routing, masking and verification code; no Gemini key is
needed.

```bash
python scripts/tc_suite.py
```

It covers PII masking in both the browser and the server, a fabricated quote, a
hedged and a negated clause, an intra-request contradiction, smart quotes and
emoji offsets, and malformed/oversize/timeout handling. Output is one PASS/FAIL
line per case with the evidence; the exit code is non-zero if any case fails.

### Accessibility check

The palette is checked against WCAG 2.1 AA in code, not by eye. The script
reads the colours from `style.css` and fails if any text pair drops below 4.5:1.

```bash
python scripts/check_contrast.py
```

All 13 pairs currently pass; the lowest is the amber badge at 5.11:1.

All suites (pytest, Node, TC-01–06, contrast) run in GitHub Actions
([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) on every push, plus a
deployment smoke test when the repository variable `SMOKE_URL` is set.

### Smoke test a deployment

```bash
python scripts/smoke_test.py                                   # deployed
python scripts/smoke_test.py http://localhost:5000              # local
```

Checks health, input validation, a real analysis, PII masking in the response,
and that no traceback text leaks.

---

## Deployment

### Backend (Render)

The backend is described in [`render.yaml`](render.yaml):

- Build: `pip install -r requirements.txt` in `backend/`
- Start: `gunicorn --config gunicorn.conf.py app:app`
- Health check: `/api/health`

Set `GEMINI_API_KEY` and `ALLOWED_ORIGINS` in the Render dashboard. They are
marked `sync: false`, so Render prompts for them instead of reading the
repository.

**After every backend change, confirm the live service is running the new
build.** A repository can be correct while the deployed service still serves an
older one. One health call is enough:

```bash
curl -s https://briefready-1-1xpt.onrender.com/api/health
# {"status":"ok","service":"BriefReady API","model":"...","schema":2}
```

`schema` is bumped whenever the response contract changes, and
`scripts/smoke_test.py` fails if it is missing. Run it against the deployment
before submitting:

```bash
python scripts/smoke_test.py https://briefready-1-1xpt.onrender.com
```

Abuse protection in the API:

- Rate limit: 20 analyses per client IP per 5 minutes (`RATE_LIMIT_MAX`).
- CORS restricted to `ALLOWED_ORIGINS`; localhost origins are the local
  defaults. **The deployed frontend origin must be in this list** or the
  browser will block the request.
- Request body capped at 64 KB, request text at 3,000 characters.
- Per-request Gemini timeout (`GEMINI_TIMEOUT_MS`), surfaced as HTTP 504.

### Deploying the frontend

The frontend is static: no build step and no server. Publish the `frontend/`
folder as a static site (Vercel, Netlify or a Render static site all work) and
set the API origin if it is not the default:

```html
<script>window.BRIEFREADY_API_BASE = "https://briefready-1-1xpt.onrender.com";</script>
```

Place that line before `js/api.js` if you host the API somewhere else. Then add
the site's origin to `ALLOWED_ORIGINS` on the backend and reload the page.

Final check on the deployed pair: paste a sample, confirm the question list,
the highlighted evidence and the editable brief all render, then run the smoke
test above.

### Redeploying the current build

This repository changes the API contract: questions now carry `priority`
(previously `tier`) and responses include a `masking` summary. The frontend
handles both, but the **old deployed frontend only understands `tier`**. So the
order matters:

1. Redeploy the **frontend** static site from `frontend/`. It works against the
   old API (it falls back to `tier`), so nothing breaks.
2. Redeploy the **backend** service from `backend/`. Confirm the health check
   now returns `"schema": 2`:

   ```bash
   curl -s https://briefready-1-1xpt.onrender.com/api/health
   ```

3. Run `python scripts/smoke_test.py https://briefready-1-1xpt.onrender.com`.
   It fails if the deployment is stale, if `priority` is missing, or if PII is
   not masked.
4. Reload the frontend and analyse a sample. If the health check still shows no
   schema, Render is serving an old deploy: check the service's latest deploy
   log and that its root directory is `backend/`.

---

## Current limitations

- **AI analysis depends on Gemini.** If the model is unavailable, the request
  fails with a clear 429/502/503/504 message; there is no offline analysis.
- **Draft briefs require human review.** Proposed Definition of Done criteria
  and all client questions are generated and must be checked before sending.
- **Conflict detection is rule-based.** It catches the categories listed in
  `dependencies.json`; a conflict outside those rules is missed rather than
  guessed. Two options named in one sentence are flagged only when a rule
  matches both.
- **Missing-information checks are heuristic.** The model proposes the gaps;
  the verifier drops one the request already answers: a shared content word,
  a date for deadline fields, or a number for money fields. An unusual label
  can still be dropped or kept incorrectly.
- **PII masking is best-effort.** Phone and UPI patterns are heuristics; the UI
  tells users not to paste sensitive data.
- **Frontend is a single page** with no saved history, accounts or exports
  beyond copying text.
- **Rate limiting is in-memory.** It resets when the instance restarts and is
  per instance, not shared.
- **Proposed blockers are suggestions.** The model names them; there is no
  curated per-domain rule list behind them. They are always labelled
  *Proposed (needs approval)* and can never enter confirmed scope, but a
  specialist may think of one the model missed.
- **Deferral detection is a phrase list.** "Later", "phase 2", "after launch"
  and similar are held out of confirmed scope. An unusual way of deferring
  work ("once the shop takes off") is not in the list and could still read as
  a requirement.

---

## User testing and contribution record

### User testing sessions

**Not yet recorded.** The Round 2 submission asks for evidence of user testing
where reasonably available, so run three to five short sessions with people who
are not on the team before submitting. Ten minutes per session is enough: give
the person one vague request (use a sample button), ask them to find what is
confirmed, what is unclear and what to ask the client, then note what they
missed. Record each session below and add the change you made as a result.

| # | Date | Participant (role, no PII) | Task given | What worked | What confused them | Change made |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | To be confirmed | | | | | |
| 2 | To be confirmed | | | | | |
| 3 | To be confirmed | | | | | |

### Contributions

The roles and responsibilities below are quoted from the Round 1 submission
(Team clashAI — Roles & Responsibilities, p.7). The final column maps each
declared responsibility to where it lives in this repository, so a judge can
check it. **Each member should confirm the mapping reflects their own Round 2
work and be ready to demonstrate it**, because judges may ask any member to
explain or reproduce their part (General Rules 14 and 16). The commit history
currently carries one author identity, so the table and your demonstration are
the evidence of individual contribution.

| Member | Role (Round 1) | Responsibilities declared in Round 1 | Where it is delivered |
| --- | --- | --- | --- |
| Sham Benadict Ruban S | Team Lead & Product Planner | User research synthesis, `dependencies.json` blocker rules, integration, Render/Vercel deployment, submission coordination | `backend/dependencies.json` (risk tiers, question tiers, vague terms, conflict rules), `render.yaml`, README, submission record |
| Sarvesh Vijay K | Backend Developer | Flask REST API (`/api/analyze`, `/api/health`), Pydantic schema validation, Unicode NFC and enclosing-clause verifier | `backend/app.py`, `schemas.py`, `verifier.py`, `clause_guard.py`, `backend/tests/` |
| Sharulatha S | Frontend & UI Designer | Two-pane workspace, click-to-highlight spans, local PII scanner, DoD and clarifier presets, WCAG 2.1 AA | `frontend/index.html`, `css/style.css`, `js/app.js`, `js/core.js` |
| Shobanaa G D | Testing & Documentation Lead | Constructed sample design, TC-01–TC-06 verification suite, edge-case QA, privacy notices and disclosures | `backend/tests/` (incl. `test_contract.py`), `scripts/tc_suite.py`, `scripts/smoke_test.py`, README testing/privacy/limitations sections, `backend/.env.example` |

### Three improvements we declared

Source: the Round 1 submission PDF, Section 3 "Planned Innovations &
Differentiation" (p.3), which names these three. The Round 2 rubric's "the three
improvements you named" refers to them. If your submission form named different
items, replace the list and say how each was delivered.

| Declared improvement (Round 1) | What the plan promised | Status | Where it is delivered |
| --- | --- | --- | --- |
| Two-Tier Evidence Trace & Polarity Guard | Gemini returns only `source_quote`; NFC normalisation with an offset map back to the original; repeated phrases disambiguated by context; clause-level negation, deferral and hedge checks downgrade claims; human review stays mandatory | Delivered | `verifier.normalize_with_map` / `find_quote_span` (context-weighted repeats), `clause_guard.analyze_clause`, `test_verifier.py`, `test_clause_guard.py` |
| Dependency-Aware 4-Tier Blocker Engine | `dependencies.json` elevates High/Medium/Low risk and ranks questions Scope → Timeline → Content → Style; non-web fallback stays "Proposed (Needs Approval)" and is never promoted to Confirmed | Delivered | `dependencies.json` (`risk_tiers`, `question_tiers`), `risk_engine.py`, `question_engine.py`, `test_risk_engine.py`; split DoD in `verifier.py` |
| Click-to-Highlight, DoD Split & Clarifier Presets | Clicking a brief card scrolls to and highlights its exact span; DoD separates Confirmed from Proposed; questions copy as WhatsApp/Slack/email text | Delivered | `app.js` (`focusEvidence`, `displayDefinitionOfDone`), `core.js` (`buildQuestionsText`), `index.html` question format selector |

---

## AI-assistance disclosure

Parts of this project were written with the help of AI coding assistants, which
was used for implementation, refactoring and test scaffolding. All AI-produced
code was reviewed, run and corrected by the team, and the verification logic,
test suite and documented limitations reflect what the code actually does.
The AI-analysis feature of the product itself uses the Google Gemini API, as
described above. Declare this in the submission form where asked.

---

## Project structure

```text
BriefReady/
├── backend/
│   ├── app.py                  # API, validation, error mapping, rate limit
│   ├── gemini_service.py       # lazy client, prompt hardening, retry, salvage
│   ├── verifier.py             # evidence matching, UTF-16 spans, conflicts
│   ├── clause_guard.py         # negation / hedging / partial negation
│   ├── question_engine.py      # one question per open item
│   ├── risk_engine.py          # risk tiers
│   ├── rules.py                # loads dependencies.json
│   ├── pii.py                  # numbered placeholder masking
│   ├── schemas.py              # pydantic models (untrusted + verified)
│   ├── dependencies.json       # tiers, vague terms, conflict rules, limits
│   ├── gunicorn.conf.py
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── .env.example
│   └── tests/                  # pytest suite
├── frontend/
│   ├── index.html
│   ├── css/style.css
│   └── js/
│       ├── core.js             # masking, question text, draft brief (testable)
│       ├── api.js
│       └── app.js
├── frontend/tests/             # Node tests for core.js
├── .github/workflows/ci.yml    # pytest + node tests + TC suite on every push
├── scripts/
│   ├── smoke_test.py           # checks a deployed or local API
│   ├── tc_suite.py             # Round 1 TC-01 to TC-06, offline
│   └── check_contrast.py       # WCAG AA contrast from the stylesheet
├── render.yaml
└── README.md
```

---

## Team

**Project:** BriefReady – Project Brief Review
**Hackathon:** CodeAstra India

## License

Released under the MIT License – see [LICENSE](LICENSE).
