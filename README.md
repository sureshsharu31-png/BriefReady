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
| Frontend | **To be confirmed** – add the deployed frontend URL here before submitting |

The frontend talks to the backend URL in
[`frontend/js/api.js`](frontend/js/api.js). To point it at a different backend
without editing code, set `window.BRIEFREADY_API_BASE` before `api.js` loads.

> The backend runs on Render's free tier, so the first request after a period
> of inactivity waits for the instance to wake up. The UI says so while it
> waits instead of failing instantly.

---

## What the app actually does

**Input**

- One pasted project request (up to 3,000 characters).
- One-click sample requests, so a reviewer sees a full result in seconds.
- PII is masked in the browser with numbered placeholders
  (`[EMAIL_1]`, `[PHONE_1]`, `[UPI_1]`) and masked again on the server as a
  backup. The response reports how many items were hidden.

**Verification (the part that matters)**

Every AI claim is checked against the client's own words before it can appear
as confirmed:

- The quote must exist in the request. Case and quote style are ignored; a
  repeated phrase uses its first occurrence. If the quote is not there, the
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
- A **"Draft – human review required"** banner, and exclusions labelled
  "Client-stated exclusions (confirm)".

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
| First match wins for repeated phrases | Rejecting every repeated phrase as "unverified" made normal requests (a second mention of "login page") look fabricated. |
| Guard vs model disagreement goes to Unclear | Silently reclassifying hid exactly the cases a human needs to see. |
| Exclusions are never compared for conflicts | A rejected option and a chosen option are agreement; comparing them produced false conflicts. |
| Rule-driven conflicts beyond databases | The old check only knew six database names. Page count, framework, provider and theme are now rules in `dependencies.json`. |
| Numbered PII placeholders | Numbered placeholders keep sentences readable and let the reply report how many items were masked. |
| 10-digit amounts are not masked as phones | A rupee or budget figure was being replaced, which corrupted the brief it was meant to protect. |
| Typed upstream errors → 502/503/504 | The API used to return the raw exception string with 503 for everything, leaking internals and misreporting timeouts. |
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

---

## Local setup

### 1. Clone

```bash
git clone https://github.com/shambenadictruban-hub/BriefReady.git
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

## Tests

```bash
pip install -r backend/requirements-dev.txt
python -m pytest
```

Tests need no API key: the Gemini client is created lazily and the model call
is patched in tests. Coverage:

- `test_clause_guard.py` – negation, "cannot"/"can’t", curly apostrophes,
  "no later than", "X, not Y", hedging.
- `test_verifier.py` – fabricated quotes and exclusions, vague demotion,
  emoji/UTF‑16 offsets, repeated phrases, case and quote-style differences,
  database and page-count conflicts, exclusions not compared, guard
  disagreement, DoD split, question coverage.
- `test_pii.py` – numbered placeholders, counts, and the 10-digit amount
  exception.
- `test_question_engine.py` – one question per item, conflicts first, whole-word
  keyword matching ("shipping" is not "ip"), fields without keywords kept.
- `test_risk_engine.py` – tiers come from `dependencies.json`.
- `test_app.py` – 400/413/429/502/503/504 paths, no raw exception text, server
  backup masking, CORS allowlist, `no-store`.
- `test_gemini_service.py` – lazy client, configurable model, XML prompt
  hardening, one retry on malformed JSON, per-item salvage.

All 99 tests pass locally.

### Smoke test a deployment

```bash
python scripts/smoke_test.py                                   # deployed
python scripts/smoke_test.py http://localhost:5000              # local
```

Checks health, input validation, a real analysis, PII masking in the response,
and that no traceback text leaks.

---

## Deployment

The backend is described in [`render.yaml`](render.yaml):

- Build: `pip install -r requirements.txt` in `backend/`
- Start: `gunicorn --config gunicorn.conf.py app:app`
- Health check: `/api/health`

Set `GEMINI_API_KEY` and `ALLOWED_ORIGINS` in the Render dashboard. They are
marked `sync: false`, so Render prompts for them instead of reading the
repository.

Abuse protection in the API:

- Rate limit: 20 analyses per client IP per 5 minutes (`RATE_LIMIT_MAX`).
- CORS restricted to `ALLOWED_ORIGINS`; localhost origins are the local
  defaults.
- Request body capped at 64 KB, request text at 3,000 characters.
- Per-request Gemini timeout (`GEMINI_TIMEOUT_MS`), surfaced as HTTP 504.

---

## Current limitations

- **AI analysis depends on Gemini.** If the model is unavailable, the request
  fails with a clear 502/503/504 message; there is no offline analysis.
- **Draft briefs require human review.** Proposed Definition of Done criteria
  and all client questions are generated and must be checked before sending.
- **Conflict detection is rule-based.** It catches the categories listed in
  `dependencies.json`; a conflict outside those rules is missed rather than
  guessed.
- **PII masking is best-effort.** Phone and UPI patterns are heuristics; the UI
  tells users not to paste sensitive data.
- **Frontend is a single page** with no saved history, accounts or exports
  beyond copying text.
- **Rate limiting is in-memory.** It resets when the instance restarts and is
  per instance, not shared.

---

## User testing and contribution record

### User testing sessions

**Not yet recorded.** Run 3–5 sessions with people who are not on the team and
log the following per session before submitting:

| # | Date | Participant (role, no PII) | Task given | What worked | What confused them | Change made |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | To be confirmed | | | | | |
| 2 | To be confirmed | | | | | |
| 3 | To be confirmed | | | | | |

### Contributions

Below is what the repository history shows, plus what the team must fill in.
Every member should commit under their own name and email from now on; the
history was not rewritten.

| Member | Repository identity | Contributions in this repository |
| --- | --- | --- |
| Sham | `Sham <shambenadictruban@gmail.com>` | Initial project, frontend/backend wiring, README. All commits in the current history are from this identity. |
| To be confirmed | To be confirmed | Backend verification work (verifier, clause guard, question engine, tests), frontend brief work, documentation. The team must record which member did which. |

### Three improvements we declared

**To be confirmed by the team** – the three improvements committed to in the
previous round were not recorded in the repository, so they are not restated
here rather than guessed. Fill in the three items and how each was addressed:

| Declared improvement | Status | Evidence |
| --- | --- | --- |
| To be confirmed | To be confirmed | To be confirmed |
| To be confirmed | To be confirmed | To be confirmed |
| To be confirmed | To be confirmed | To be confirmed |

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
│       ├── api.js
│       └── app.js
├── scripts/smoke_test.py
├── render.yaml
└── README.md
```

---

## Team

**Project:** BriefReady – Project Brief Review
**Hackathon:** CodeAstra India

## License

Developed as part of CodeAstra India.
