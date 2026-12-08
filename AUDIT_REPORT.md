# BriefReady — Round 2 Final Engineering Audit

**Repository:** https://github.com/sureshsharu31-png/BriefReady
**Audit date:** 8 December 2026
**Auditor role:** senior architect / backend / frontend / QA / hackathon judge
**Reference documents:** `ClashAI_final.pdf` (Round 1 plan, 8 pp.) and
`BriefReady_Problem_Statement.docx` (Round 2 requirements and rubric)

Every claim below has a command, a test or a file behind it. Where something
could not be verified, it says so instead of assuming it works.

---

## 1. Executive verdict

**The code in this repository is submission-ready. The deployed product is not.**

The repository contains a working end-to-end BriefReady: 153 backend tests and
13 frontend tests pass, all six Round 1 test cases (TC-01 to TC-06) pass against
the real modules, and the three declared improvements are implemented and
testable. The bugs that made the live demo look weak were real, and they are
fixed in this tree.

The problem is that **both Render services are still serving the old build**,
frontend included. A health call proves it for the API: it returns
`{"service":"BriefReady API","status":"ok"}` with no `model` and no `schema`,
while this code returns both. The deployed frontend is the earlier single-file
build — `js/core.js` is a 404 and its question renderer only understands `tier`.
The deployed pair still confirms vague wording ("Deliver ASAP"), turns an
explicit deadline into an exclusion, sends an unmasked phone number to Gemini,
and returns eight missing items under one combined question. Judges who open
the live link are scoring the old product.

| Surface | Score | Meaning |
| --- | --- | --- |
| **Live deployment today** | **56 / 100** | What a judge sees at the submitted links right now |
| **This repository, once pushed and redeployed** | **91 / 100** | Verified locally; the URLs exist but serve the old build |

The gap is almost entirely deployment, not engineering. Nothing in this audit
claims 100/100: user testing is not recorded and both services still run the
old build. Every feature promised in Round 1 is now implemented.

---

## 2. Round 1 promise vs. implementation matrix

Legend: **Delivered** = implemented and covered by a test or a live check.
**Partial** = implemented with a documented gap. **Not built** = promised in
Round 1, absent from the code.

| # | Round 1 commitment (source) | State | Evidence |
| --- | --- | --- | --- |
| 1 | Four-state taxonomy: Confirmed / Confirmed (Excluded) / Unclear / Missing (p.3) | Delivered | `schemas.BriefResponse`, `verifier.verify_extraction`; `test_verifier.py`, `test_app.py` |
| 2 | Deterministic source-quote verification; a span proves wording, not intent (p.3) | Delivered | `verifier.find_quote_span`, `normalize_with_map`; fabricated-quote tests |
| 3 | Unicode NFC span map back to original offsets (p.3, p.5) | Delivered | `normalize_with_map`, `to_utf16_span`; TC-05, `test_emoji_offsets_are_utf16_code_units` |
| 4 | Repeated phrases disambiguated by surrounding context (p.3) | Delivered | `find_quote_span(text, quote, context)`; `test_repeated_phrase_uses_the_matching_context` |
| 5 | Clause-level negation, deferral and hedge checks downgrade claims (p.3) | Delivered | `clause_guard.analyze_clause`; TC-03, `test_hedged_wording_is_demoted`, `test_negation_wins_over_hedging` |
| 6 | Intra-request contradiction detection, both spans paired (TC-04) | Delivered | `verifier.detect_conflicts`; database/page-count/mobile-web/inside-one-sentence tests, TC-04 |
| 7 | Dependency-aware 4-tier blocker engine, Scope → Timeline → Content → Style (p.3) | Delivered | `dependencies.json` `risk_tiers` + `question_tiers`, `risk_engine.py`, `question_engine.py` |
| 8 | Non-web fallback blockers tagged Proposed (Needs Approval), never Confirmed (p.3) | Delivered | `schemas.ProposedBlocker` with a schema-fixed status, `verifier.verify_extraction` builds them from model suggestions, `app.js` and the draft brief label them "Proposed (Needs Approval)"; `test_verifier.py` proves they never enter confirmed scope and cannot be given another status. |
| 9 | Click-to-highlight the exact span (p.3) | Delivered | `app.js focusEvidence`, card click and Enter/Space activation |
| 10 | DoD split: Confirmed vs Proposed (Needs Approval) (p.3) | Delivered | `verifier` DoD split, `app.js displayDefinitionOfDone`, `test_definition_of_done_is_split_into_confirmed_and_proposed` |
| 11 | Copyable questions as WhatsApp/Slack bullets or polite email (p.3) | Delivered | `core.js buildQuestionsText`, format selector in `index.html` |
| 12 | Two-pane workspace (p.4) | Delivered | `index.html` workspace grid, stacks under 900 px |
| 13 | Local PII masking before POST, numbered placeholders (p.5, TC-01) | Delivered | `core.js maskSensitiveInfo`, `pii.mask_pii`; TC-01 checks both layers |
| 14 | Server-side backup masking for direct API calls | Delivered | `app.analyze` masks before `extract_requirements`; TC-01 |
| 15 | Stateless Flask API, no database, no auth (p.5) | Delivered | `app.py`, `render.yaml`; no DB or session code |
| 16 | Pydantic `extra="forbid"` on model output (p.5) | Delivered | `schemas.StrictModel`; malformed-field tests |
| 17 | ≤3,000-character input gate (p.5, TC-06) | Delivered | `app.MAX_INPUT_LENGTH`; TC-06 expects 400 `request_too_long` |
| 18 | XML-wrapped untrusted input, disclosed as not injection-proof (p.6) | Delivered | `gemini_service.build_prompt`, `_escape_for_prompt`; closing-tag test |
| 19 | Gemini, temperature 0.1, structured JSON only (p.5) | Delivered | `_call_model` (`temperature=0.1`, `response_json_schema`), configurable model |
| 20 | Zero Trust: model cannot assert Confirmed or promote blockers alone (p.5) | Delivered | Only `verifier` assigns status; TC-02, TC-03, `test_fabricated_exclusion_does_not_become_an_exclusion` |
| 21 | One retry and a 15 s timeout on model failure (TC-06) | Delivered | `extract_requirements` retry loop, `GEMINI_TIMEOUT_MS` (45 s in `render.yaml`), typed timeout errors |
| 22 | Editable brief with "Edited by you" indicator and reset (p.6) | Delivered | `app.js editedTag`, `handleCopyBrief`, reset listener |
| 23 | Checklist of what to confirm (p.3) | Delivered | `app.js renderChecklist` |
| 24 | WCAG 2.1 AA: contrast, text badges, no colour-only meaning (p.6) | Partial | Text badges on every state, keyboard activation, `aria-label`s, reduced-motion and print styles. No automated contrast audit was run, so this is a design claim, not a measured one. |
| 25 | Deployed working MVP URL (p.7 milestone) | Partial | Both URLs exist — frontend `briefready-frontend-yn39.onrender.com`, API `briefready-1-1xpt.onrender.com` — but both serve the earlier build. Hosted, not current. |
| 26 | TC-01 to TC-06 passing before UI polish (p.7) | Delivered locally | `python scripts/tc_suite.py` → 6/6; see §7 |
| 27 | Round 3 user testing with 3–5 practitioners (p.7) | **Not done** | README records it as "Not yet recorded" |

---

## 3. Rubric score with evidence

| Criterion | Max | Live | Repo | Why |
| --- | --- | --- | --- | --- |
| Core workflow runs end to end | 30 | 20 | 27 | Paste → mask → analyse → four states → questions → edit/copy/reset → checklist all work. Live loses 10 because the deployed analysis confirms vague wording, drops an explicit deadline and leaks an unmasked phone number, which are correctness and privacy failures in the core loop. Repo loses 3 only because the deployed origin has not yet been verified with the new build. |
| Technical depth and reliability | 25 | 13 | 23 | NFC span map with UTF-16 offsets, clause polarity guard, rule-based conflicts, per-item salvage, typed 400/413/429/502/503/504 errors, CORS allowlist, 64 KB body cap, security headers, CI, and a contract test that pins the fields and value ranges the browser reads. Live loses 12 because none of it is running: `schema`/`model` absent from health, `tier` not `priority`, `Access-Control-Allow-Origin: *`. Repo loses 2 for in-memory rate limiting and heuristic (not exhaustive) conflict rules. |
| Progress against the plan | 20 | 12 | 19 | Round 2 milestone was "working end-to-end MVP URL + TC-01..06 pass". Code, TCs, the promised fallback blockers and both URLs exist; the redeploy and the user testing do not. Repo loses 1 for the missing recorded user testing. |
| The three improvements named | 15 | 5 | 14 | Evidence Trace & Polarity Guard, Dependency-Aware 4-Tier Blocker Engine (including the non-web fallback blockers), and Click-to-Highlight / DoD Split / Presets are all present and tested. Live scores 5 because judges cannot see any of them on the old build. Repo loses 1 because the blocker map is model-suggested rather than a curated per-domain rule set. |
| Usability so far | 10 | 6 | 8 | Clear two-pane layout, sample requests, plain-language errors, masking notice, keyboard access, mobile stack, print styles. No user-testing evidence exists, so "so far" cannot score higher than 8. |
| **Total** | **100** | **56** | **91** | |

These are evidence-based estimates, not an official judge's score. The single
highest-value action is redeploying: it moves roughly 30 points with no code
change.

---

## 4. Critical bugs, ranked

### S1 — Blocker: both deployed services are an older program

`GET https://briefready-1-1xpt.onrender.com/api/health` returns
`{"service":"BriefReady API","status":"ok"}` — no `model`, no `schema`. This
tree returns `schema: 2` and the model name.

A live analysis of the bakery sample (phone number included) shows the old
behaviour end to end:

- `"phone": 0` and no `masking` object; the response echoes
  `9876543210` and confirms "Contact via phone number 9876543210" — **PII reached
  the model unmasked**, which contradicts the privacy promise.
- "Simple one-page site for a bakery" is confirmed despite the vague wording,
  and "ASAP" is not flagged.
- "Complete within 30 days" is returned as **excluded** (the word "no" is
  misread as a negation, so a real deadline disappears).
- Eight missing fields are returned (the current prompt caps at six), under one
  combined question instead of one question per gap.
- Questions use `tier`; there is no `priority` field.
- The character counter in the served HTML reads **"0 / 10000 characters"**
  while `maxlength` and the script both say 3,000, so a judge sees a different
  limit before typing. The script corrects it on load, but the source
  contradicts the API.
- CORS preflight advertises `DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT`
  instead of the current `GET, POST, OPTIONS`.

The deployed frontend is equally old: `js/core.js` returns 404, `index.html` is
7,274 bytes against 13,544 in this tree, and its renderer reads `item.tier` only.
That last point sets the **deployment order**: the old frontend cannot display a
new API's `priority` questions, so redeploy the frontend first, then the backend.

**Fix:** push this commit, redeploy the frontend static site, then the Render API
(`rootDir: backend`, start command `gunicorn --config gunicorn.conf.py app:app`).
No code change is needed. Verify with `python scripts/smoke_test.py` and a
health check showing `"schema": 2`.

### S1 — Blocker: the deployed pair is not the verified pair

Both URLs now exist, but neither serves this code, so no end-to-end evidence on
the judged origin exists yet. `ALLOWED_ORIGINS` is already accepting
`https://briefready-frontend-yn39.onrender.com` (the preflight reflects it), so
the origin wiring is correct and only the deploy is outstanding.

### S2 — High: duplicate applications at the repository root

The original repository carried a second copy of the backend at the root
(`app.py`, `verifier.py`, `clause_guard.py`, `gemini_service.py`, `schemas.py`,
`risk_engine.py`, `question_engine.py`, `requirements.txt`, six `test_*.py`)
plus `backend/pii_masker.py` and four zero-byte files. Render is configured with
`rootDir: backend`, so it runs `backend/app.py`; the root copies were dead code
that could be started by mistake and that contradicted the documented
structure. **They have been deleted in this tree.** Re-verify after pushing that
Render's root directory is still `backend`.

### S2 — High: the frontend/backend contract was implicit

The live API sends `tier`; the new API sends `priority`. There was no test
asserting the shape the UI consumes, so a redeploy could silently break the
question list. `app.js` now reads `priority` and falls back to `tier`, and
`scripts/smoke_test.py` fails loudly on a stale schema or a missing `priority`.

### S2 — High: no user-testing evidence

Round 2's usability criterion and Round 1's Round 3 milestone both ask for it.
The README is honest about the gap; the team must run 3–5 short sessions.

### S3 — Medium: missing-information suppression can drop a real gap

`verifier.field_is_answered` drops a missing field when the request shares a
content word, a date (for deadlines) or a number (for money). It is deliberately
conservative, but an unusual label ("Launch party venue") is kept while a
reworded real gap could be dropped. Tests cover the common cases and the
false-positive direction.

### S3 — Medium: rate limiting is per instance and in memory

It resets on restart and does not coordinate across workers. Acceptable for a
free-tier single instance; documented in README limitations.

### S3 — Medium: conflict detection is a fixed rule set

Only categories in `dependencies.json` are caught. Conflicts outside the rules
are missed rather than guessed, which is the right failure mode but limits
coverage.

### S4 — Low: accessibility is built in but never measured

The page has a skip link, labelled fields, text badges beside every colour,
`role="status"` plus `aria-live="polite"` on all three status lines, visible
focus outlines, reduced-motion and print styles. What it does not have is a
measured colour-contrast audit or a screen-reader run, so the WCAG 2.1 AA claim
rests on construction, not measurement.

### S4 — Low: the health check is the only deployment canary

There is no automated post-deploy check in CI. `scripts/smoke_test.py` is
manual.

---

## 5. Missing and incomplete requirements

1. **Current build on both Render services** — the frontend is hosted at
   `https://briefready-frontend-yn39.onrender.com/` and the API at
   `https://briefready-1-1xpt.onrender.com`, but both are the earlier build (S1).
2. **End-to-end proof on the judged origin** — no browser run has happened
   against the new build yet, because it is not deployed.
3. **User testing record** — empty table in README.
4. **Per-member contribution confirmation** — table is mapped to files, but the
   commit history has a single author identity; each member must be able to
   demonstrate their part.
5. **Contrast/a11y verification** — claimed, not measured.
6. **Post-deploy smoke check in CI** — manual only.

Implemented since the first audit pass: the non-web fallback blockers promised
in Round 1 p.3 now exist as schema-locked "Proposed (Needs Approval)" items.

Explicitly out of scope and correctly absent: authentication, database,
reconciliation, and integrations. The problem statement does not require them.

---

## 6. Exact files that need changes

| File | Change | Owner |
| --- | --- | --- |
| *(no code change)* | Push this tree; redeploy the frontend static site first, then the API; confirm `/api/health` returns `schema: 2` | Team lead |
| `README.md` | Fill the three user-testing rows | Testing lead |
| `frontend/js/api.js` | Point at the production API base if it differs (`BRIEFREADY_API_BASE`) | Frontend |
| `backend/dependencies.json` | Optional: add conflict rules for missed domains | Backend |
| `verifier.py` | Optional: extend `field_is_answered` heuristics | Backend |
| *(none)* | Optional: measure contrast and run one screen-reader pass to turn the WCAG claim into evidence | Frontend |
| `.github/workflows/ci.yml` | Optional: add a post-deploy smoke step (the TC suite already runs there) | Testing |
| `backend/gemini_service.py` | Optional: extend the prompt with curated per-domain blocker lists instead of model suggestions | Backend |

---

## 7. TC-01 to TC-06 results (actual run)

Command: `python scripts/tc_suite.py` (offline; no Gemini key required).

```
PASS TC-01  Raw PII (phone, email, UPI) masked before POST
     email, phone and UPI masked in both browser and server; the model received
     [EMAIL_1]/[PHONE_1]/[UPI_1] only
PASS TC-02  Fabricated LLM quote downgraded to Unclear
     invented blockchain quote downgraded to Unclear (unverified), not Confirmed
PASS TC-03  Hedged or negated clause blocked from Confirmed
     'might want' held out as hedged; 'do not include' excluded and never
     promoted to Confirmed
PASS TC-04  Intra-request contradiction paired and ranked #1
     MySQL/PostgreSQL contradiction paired in both spans, scored High, and asked
     as blocker #1 above the missing deadline
PASS TC-05  Unicode smart quotes and emoji highlight correctly
     NFC-insensitive matching against curly quotes; UTF-16 offsets keep the
     highlight aligned after a rocket emoji
PASS TC-06  Malformed JSON, >3k chars and timeouts handled
     malformed JSON retried once and recovered; 3,001 chars -> 400; timeout ->
     504; unusable response -> 502 with no internal detail
========================================================================
6/6 passed
```

Supporting suites, run in the same audit:

- `python -m pytest` → **153 passed** (including the contract tests).
- `node --test frontend/tests/core.test.js` → **13 passed**.
- `node --check frontend/js/app.js frontend/js/core.js` → no syntax errors.

The live deployment was checked separately with
`python scripts/smoke_test.py https://briefready-1-1xpt.onrender.com`. Result:
**6 of 12 checks fail** — no schema, no model, email not masked, no masking
summary, questions not on `priority`, and vague wording confirmed. That is the
intended behaviour of the script and the clearest single proof that the
redeploy has not happened.

---

## 8. Recommended implementation order

1. **Push, then redeploy the frontend, then the backend.** Frontend first is
   deliberate: the old frontend cannot render the new API's `priority`
   questions. Confirm `schema: 2` and the model name on `/api/health`.
   (Minutes; roughly 30 rubric points.)
2. **Confirm the hosted origin** works end to end: analyse a sample at
   `https://briefready-frontend-yn39.onrender.com/`. `ALLOWED_ORIGINS` already
   accepts that origin, so no backend setting change is needed.
3. **Run `scripts/smoke_test.py`** against the deployed URL; it must pass all
   checks, including the schema assertion.
4. **Run 3–5 user tests**, record them in README, and make one visible change
   from what you learn.
5. **Confirm contribution rows** with each member and rehearse a 60-second
   demo per person.
6. **Optional, only with time left:** extra conflict rules, curated per-domain
   blockers, a measured contrast audit, CI post-deploy smoke.

Do not add auth, a database or integrations. They are not in the rubric and
would add risk.

---

## 9. Judge-ready checklist

Submission integrity

- [x] Repository structure matches the README; duplicate root app deleted.
- [x] No secrets committed; `GEMINI_API_KEY` and `ALLOWED_ORIGINS` are `sync: false`.
- [x] MIT licence present and referenced.
- [x] AI-assistance disclosure present.
- [x] Limitations documented honestly (no fabricated test results).
- [x] Frontend hosted at `https://briefready-frontend-yn39.onrender.com/` and
      named in the README.
- [ ] **Both services redeployed from this tree; `/api/health` shows `schema: 2`.**

Core workflow

- [x] Paste → masked → analysed → four states → questions.
- [x] Editable brief, "Edited by you" indicator, reset, copy brief, copy questions.
- [x] Checklist and DoD split.
- [x] Proposed blockers shown separately and never counted as confirmed.
- [x] Errors are plain language; user text is preserved on failure.
- [x] Works on mobile width (CSS breakpoints at 900 px and 700 px).

Trust and privacy

- [x] Model output cannot mark anything Confirmed; only the verifier can.
- [x] Fabricated quotes become Unclear (TC-02).
- [x] Negated and hedged wording never becomes Confirmed (TC-03).
- [x] PII masked in browser and on the server, with counts reported (TC-01).
- [x] Input capped at 3,000 characters and 64 KB body (TC-06).
- [x] CORS allowlist, `no-store`, `nosniff`, `no-referrer`, `X-Frame-Options: DENY`.

Evidence to show a judge

- [x] `python -m pytest` → 153 passed.
- [x] `node --test frontend/tests/core.test.js` → 13 passed.
- [x] `python scripts/tc_suite.py` → 6/6.
- [ ] `python scripts/smoke_test.py` → passes against the deployed URL.
- [ ] Three user-testing rows filled.
- [ ] Each member can explain and reproduce their own area.

---

## 10. What was and was not verified

Verified by running code: backend tests, frontend tests, TC-01..TC-06, syntax
checks, both live URLs (frontend HTML/JS fetch, CORS preflight from the
frontend origin, API health and one full live analysis — recorded in §4).

Checked and working on the live pair: the frontend loads, `api.js` points at the
correct API, and `ALLOWED_ORIGINS` already accepts the frontend origin.

A real local server was also started on port 5055 (no API key needed for these
paths): `/api/health` returns `schema: 2` and the model name; whitespace input
returns 400 `empty_request`; 3,001 characters returns 400 `request_too_long`
with "3000 characters or fewer"; an unknown path returns 404; and `no-store`,
`nosniff`, `X-Frame-Options: DENY` are present on API responses.

The new Proposed Blockers card was rendered in a real browser against a canned
response (2 confirmed · 2 unclear · 2 missing · 2 proposed · 0 exclusions · 3
questions), with the section, badges and draft-brief entries visible and no
console errors. That verifies the UI shape, not the live model output.

Not verified: the deployed product after a redeploy (cannot be done without the
team's Render access), real Gemini output quality with a live key, screen-reader
behaviour, measured colour contrast, and user-testing outcomes. None of these is
claimed as passing anywhere in this report.
