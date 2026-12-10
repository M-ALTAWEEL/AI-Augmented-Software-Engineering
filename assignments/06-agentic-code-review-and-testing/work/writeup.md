# Week 6 Write-up: AI Code Review & Testing (Habit Tracker)

- **Implementation agent:** Claude (Cowork). Each feature started from a one-shot prompt,
  which is quoted in the first commit of that branch.
- **AI reviewer:** CodeRabbit.

## Pull requests

<!-- PR_LINKS -->

## Part I: Guardrails

| Command | What it checks | Fails when |
|---|---|---|
| `black --check --diff .` | formatting (line length 100) | any file isn't black-formatted |
| `ruff check .` | lint rules E, W, F, I, B, UP, SIM (pyflakes, isort, bugbear…) | unused imports, unsorted imports, call in a default argument, … |
| `pytest` | behaviour | any test fails |
| `make check` | all three, run in order (`lint` then `test`) | any of the above |

The same three steps run in CI on every push and PR (`.github/workflows/ci.yml`). Locally
I used `make fmt` to auto-fix formatting and lint problems.

**Proof that a failing test fails the build.** I appended
`def test_deliberately_failing(): assert 1 + 1 == 3` and ran `make check`:

```
1 failed, 3 passed, 1 warning in 0.18s
make: *** [Makefile:12: test] Error 1
make check exit code: 2
```

After removing the test, `make check` exited 0. An unused `import os` was also caught:
`ruff check .` reported `Found 2 errors` (F401 and the import-order rule).

**What the guardrails actually caught during this assignment:** on the streak branch the
agent wrote `as_of: date = Depends(today)`. ruff's **B008** rule (function call in an
argument default) failed on it before any human or AI review.

## Part II: The two features

### PR 1: `GET /habits/{id}/streak` (branch `feature/streak`)

**Agent's one-shot version** (`8e7124b`):

- a pure `current_streak(days, as_of)` that walks back day by day from today
- a `today()` dependency that tests can pin
- `SELECT DISTINCT day`
- 404 for an unknown habit
- 6 tests

**My manual review (line by line):**

| # | Where | Issue | Type | Fixed in `7c02b1e` |
|---|---|---|---|---|
| 1 | `main.py`, `get_streak` signature | `Depends(today)` used as a default argument (ruff B008). Works, but goes against FastAPI's recommended `Annotated` style | API style / guardrail | `Annotated[date, Depends(today)]` |
| 2 | `test_main.py` | the agent added `import pytest` / `from main import …` **in the middle of the file** and silenced them with `# noqa: E402` | readability | moved the imports to the top |
| 3 | tests | nothing shows that **future-dated** check-ins don't count (the spec says "up to and including today") | test gap | `test_streak_ignores_future_checkins` |
| 4 | tests | every endpoint test overrides `today`, so the real `date.today()` path never runs | test gap | `test_streak_uses_real_clock_by_default` |
| 5 | `today()` | uses the server's local date: a user in UTC+4 can lose a streak around midnight UTC | design tradeoff | documented in the docstring; a `tz`/`as_of` query param is left for later |
| 6 | the row-parsing loop | malformed legacy `day` rows are skipped silently | correctness note | kept on purpose (the validation PR stops new bad rows), with a comment |

**Tradeoffs written in the PR:** all of a habit's check-ins are loaded into Python.
That's fine at this size, and a `WHERE day <= ?` clause would be the next step.

**Tests:** 11 passed.

### PR 2: Validation (branch `feature/validation`)

**Agent's one-shot version** (`fe95c67`):

- pydantic `field_validator`s
- `name` is stripped and must not be empty
- `day` must pass `date.fromisoformat`
- 4 tests

**My manual review:**

| # | Where | Issue | Type | Fixed in `97060e9` |
|---|---|---|---|---|
| 1 | `day_is_iso_date` | **Bug:** on Python ≥ 3.11, `date.fromisoformat` also accepts `"20260922"` and `"2026-W39-2"`. I checked: both parse to 2026-09-22. They would be **stored as typed**, which breaks `ORDER BY day` and the streak parsing | correctness | require `^\d{4}-\d{2}-\d{2}$` first, then `fromisoformat` (still rejects `2026-02-30`) |
| 2 | `name_not_blank` | no length limit, so a multi-megabyte name is accepted | robustness | max 100 characters, with a test |
| 3 | tests | nothing checks that the **trimmed** name is what's stored and returned | test gap | `test_habit_name_is_trimmed` |
| 4 | tests | no tests for non-canonical date formats | test gap | parametrized test: `20260922`, `2026-W39-2`, `2026-9-22`, `" 2026-09-22"` |
| 5 | error message | "day must be an ISO date" doesn't say which format | clarity | "day must be a real date in YYYY-MM-DD format, e.g. 2026-09-22" |

Status codes: pydantic validation returns **422** with the message in `detail[].msg`,
which matches the task's "422/400 and a clear message".

**Tests:** 13 passed.

## Human vs. AI review

<!-- AI_REVIEW_COMPARISON -->

## What I learned

<!-- Draft: rewrite in your own words before submitting. -->
Guardrails are the cheapest reviewer. ruff caught the `Depends` default before anyone
read the diff, and a failing test stops `make check` with no judgment involved. Manual
review found what no tool flagged: the agent's validator accepted `20260922` and
`2026-W39-2`, because Python's `fromisoformat` is more permissive than "ISO date" sounds,
and I only noticed it by asking "what will actually be stored?" <!-- add 1–2 sentences
about how CodeRabbit compared once its review is in -->. I would trust an AI review as a
second pair of eyes that is good at breadth. I would not trust it as the only gate: its
comments need the same verification as the agent's code.
