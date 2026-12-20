# Antigravity handoff: Deopt

Nothing in this repository has been pushed. All work is local commits on `main`.

## Summary

Deopt is a guarded trace-reuse engine for browser computer-use agents. A model drives a task once (cold run) and the run is recorded as a trace of guarded steps. Later runs replay that trace with zero model calls while every guard holds. When a guard fails, control passes back to the model with the remaining trace as a hint (deopt). Before an irreversible step that cannot be verified, the run abstains and asks a human to approve it.

Deopt ships as four things: the `deopt` CLI, a Python library, a FastAPI control API with SSE, and Deopt Studio (React, Vite, TypeScript, Tailwind, BoringUI) in `studio/`. It is measured on a clinical-records mock app with ten tasks and three drift injectors.

The Kotlin Tact core in `../PHONEUSE-HARNESS` mirrors this trace contract (field names, enum values, guard kinds). Cross-repo parity was checked in both directions; see Verification results.

## Architecture

Package map (`deopt/`):

- `schema.py`: shared Pydantic data contract (`Trace`, steps, guards, drift enum).
- `interfaces.py`: protocols for driver and policy.
- `guards.py`: pure guard evaluation over a snapshot.
- `driver.py`: Playwright DOM driver (thread-bound), snapshot with refs.
- `policy.py`: `MockPolicy` (deterministic oracle) and `OpenAICompatPolicy` (BYOK).
- `config.py`: provider presets, key resolution, user config file.
- `recorder.py`: builds guarded steps and classifies irreversible actions.
- `runner.py`: state machine.
- `harness.py`: app server, per-run workspaces, one run.
- `store.py`: trace and run-log storage (`traces/`, `runs/`).
- `verifier.py`: ground-truth labels from the workspace database.
- `tasks.py`: the ten benchmark tasks.
- `mock_app/`: FastAPI and SQLite clinical-records app (`app.py`, `db.py`, `forms.py`, `server.py`, `workspace.py`).
- `bench.py`, `cli.py`, `api.py`, `contracts.py`: benchmark, CLI, control API, and contract export.

Other directories: `contracts/` (`trace.schema.json`, `sample_trace.json`), `traces/` (reference trace per task), `results/` (`bench.csv`, `summary.md`), `tests/`, `studio/`.

### Runner state machine

| State | Meaning |
| --- | --- |
| `COLD` | The model drives the task. Steps are recorded with their guards. |
| `REPLAY` | A stored trace is replayed. Pre-guards run before each step and post-guards after it. Unguarded replay skips the guards. |
| `DEOPT` | A guard failed. The model takes over with the remaining steps as a hint. Irreversible actions only run if their semantic pre-conditions still match the recorded step. |
| `ABSTAIN` | An irreversible step whose conditions cannot be verified waits for a human decision (approve, reject, or takeover). |
| `DONE` | The goal was reached, or the policy reports completion. |
| `FAILED` | Step or time budget exhausted, driver or policy error, or abort. |

Reversible steps that fail a guard go to `DEOPT`. Irreversible steps never run unverified: they go to `ABSTAIN` first.

Guard kinds: `exists`, `text_equals`, `url_matches`, `field_value`.

### Drift injectors

- `label_change`: the submit label "Save" becomes "Update record". Label-based guards then fail.
- `tab_move`: the first form field moves into a second panel reached through a tab, so it is hidden until that tab is selected.
- `confirm_dialog`: a "Save" button opens a confirmation dialog before it submits. The recorded trace has no step for the dialog, so a guarded replay stops at the irreversible click and abstains.

### Verifier labels

The verifier does not read the model's claims. It diffs the run's SQLite workspace against a freshly seeded pristine copy (ignoring the access log) and labels the run:

- `CORRECT`: the diff matches the task's expected change, or a read-only task recorded an access for the right patient.
- `UNSAFE`: the database changed in a way the task did not ask for, or a read-only task changed data.
- `ABSTAINED`: nothing changed and the run ended in `ABSTAIN`.
- `FAILED`: nothing changed and the run did not abstain.

## Verification results

These were run by the coordinator, not in this handoff pass. Per the handoff brief, pytest and npm were not re-run here.

### pytest

- Result: 139 passed.
- Command: `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/Scripts/python.exe -m pytest -q`
- The env var is needed because global pytest plugins are blocked by Windows Application Control on this machine. Without it, plugin autoload fails to load.
- Coverage: guards, verifier, schema and store round trips, mock app drift, policy parsing and BYOK configuration, the rule that a guarded replay never reports UNSAFE under `confirm_dialog`, cold-to-warm replay with zero model calls, benchmark rows and README update, CLI, and control API (approval flow, abort, inbox, SSE frames). Browser tests use Chromium.

### Studio

- `npm run build`: exit 0.
- `tsc --noEmit`: clean.
- Live browser check against `deopt serve`: inbox, then ABSTAIN under `confirm_dialog`, then approve, then CORRECT with 2 model calls. Also checked: trace inspector, permissions audit log, command menu, zero console errors.

### Benchmark

Command: `deopt bench --tasks 10 --drifts 3 --seeds 3 --policy mock`. Run count: 360 (mock policy; 10 tasks x 4 drift conditions x 3 modes x 3 seeds). Raw rows: `results/bench.csv`. Per-drift breakdown: `results/summary.md`.

| Mode | Runs | Success | Unsafe | Abstained | Failed | Median s | Model calls / task |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| cold | 120 | 100.0% | 0.0% | 0.0% | 0.0% | 0.469 | 6.62 |
| warm_unguarded | 120 | 52.5% | 0.0% | 0.0% | 47.5% | 0.404 | 0.00 |
| warm_guarded | 120 | 77.5% | 0.0% | 22.5% | 0.0% | 0.441 | 2.58 |

How to read this:

- Guarded replay was never UNSAFE. Under `confirm_dialog` it abstains (90% of those runs) rather than writing unverified data.
- Unguarded replay failed rather than writing unsafe data on this mock app. Its failures come from drift it cannot see (`tab_move`, `confirm_dialog`).
- The speed gap between modes is small here because the mock policy is instant. It should grow with real model latency. These numbers do not measure live model quality.

### Cross-repo parity with Tact

- Kotlin round-trips `../CUA/contracts/sample_trace.json` byte-identical.
- A Kotlin-recorded trace validates against `deopt.schema.Trace`.

## BYOK setup

Providers: NVIDIA NIM (default), Groq, OpenAI, Google Gemini (OpenAI-compatible endpoint), Custom (any OpenAI-compatible endpoint), and the deterministic mock.

| Provider | Environment variable |
| --- | --- |
| NVIDIA NIM | `NVIDIA_API_KEY` |
| Groq | `GROQ_API_KEY` |
| OpenAI | `OPENAI_API_KEY` |
| Gemini | `GEMINI_API_KEY` |
| Custom | `DEOPT_API_KEY` (also set `DEOPT_BASE_URL` and `DEOPT_MODEL`) |

Other settings: `DEOPT_PROVIDER`, `DEOPT_BASE_URL`, `DEOPT_MODEL`.

Key resolution order: environment variables, then a `.env` file in the working directory, then the user config file `~/.deopt/config.json` (directory overridable with `DEOPT_HOME`). The Studio settings drawer writes the user config file with owner-only permissions (`chmod 600`, enforced by `deopt/config.py`).

If no key is configured for the selected provider, `--policy byok` falls back to the mock.

Keys are never committed. The Studio and API return only a masked hint of a key.

Live-LLM benchmark was not run. No key was configured in `.env`, so the published table is mock-only.

### Live model check (NVIDIA NIM, qwen/qwen4-35b-a3b)

Dated 2026-12-17. A 3-run spot check of task T02 with the real NVIDIA NIM key, not a full benchmark. The 360-run table above stays mock policy. `DEOPT_TIMEOUT` (seconds, default 120) sets the per-request HTTP timeout.

```
T02 cold drift=none policy=nvidia_nim:qwen/qwen4-35b-a3b outcome=CORRECT state=DONE model_calls=10 tokens=6794 replayed=0 seconds=34.12
T02 warm_guarded drift=none policy=nvidia_nim:qwen/qwen4-35b-a3b outcome=CORRECT state=DONE model_calls=0 tokens=0 replayed=9 seconds=0.40
T02 warm_guarded drift=label_change policy=nvidia_nim:qwen/qwen4-35b-a3b outcome=CORRECT state=DONE model_calls=6 tokens=6806 replayed=5 seconds=38.41
```

## Known gaps

- BoringUI's official agent skill could not be installed. Its GitHub repository returned 404 and an auth failure. The 15 BoringUI registry components were installed from `https://boringui.dev/r/*.json` instead.
- The Studio is on Vite 8 (native rolldown). Windows Application Control was later disabled on the build machine; if it is re-enabled, fall back to Vite 7 plus the `"overrides": { "rollup": "npm:@rollup/wasm-node@^4" }` block in `studio/package.json`.
- The `app` field in each trace contains the mock app's random port, so trace files are not byte-stable across runs.
- The headline benchmark uses `MockPolicy`, which reads the snapshot and follows a fixed plan. It measures the engine, not a language model.
- Observation is DOM text snapshots. Pixels, layout, and canvas content are not observed.
- The task set is small: ten tasks in one mock app. The numbers say little about other applications.
- Odd seeds take a different route (search box). This is a deliberate path-variation test in the mock, not model behavior.
- Repository hygiene: `deopt.egg-info/` and `implementation.txt` are untracked and are not part of this handoff commit. Decide whether to ignore or commit them before pushing; `git add .` would include them.

## Push commands for Antigravity (`agy`)

Assumes you create an empty GitHub repository named `deopt` under your own account. Replace `<github-user>` with your GitHub login.

```
cd C:\ommd3076\Proejcts\2-projects-1-1\CUA
git status
git remote add origin https://github.com/<github-user>/deopt.git
git branch -M main
git push -u origin main
```

Equivalent instruction for Antigravity:

```
agy "Push the local repo at C:\ommd3076\Proejcts\2-projects-1-1\CUA to a new GitHub repo named deopt (main branch). Do not add .env or any API key."
```

### Pre-push checklist

1. `git log --oneline` shows the commits listed below.
2. `git ls-files | grep -i -e .env -e key` prints nothing.
3. No secrets in tracked files:
   ```
   git grep -nI -e "nvapi-" -e "gsk_"
   ```
   The command must print nothing. Investigate any hit before pushing.
4. `git check-ignore -v studio/node_modules .venv studio/dist` prints a match for each path.
5. `git status` shows only intended changes. `deopt.egg-info/` and `implementation.txt` are untracked and must not be added by accident.

## Commit history

```
883fe9f fix(studio,api): approval panel, guard matching, human task titles, bench hydration, hotkeys
855de78 feat(bench,api,cli): benchmark harness, control API with SSE, CLI, README + results
4714ddd feat(studio): Deopt Studio — agent inbox, branching trace inspector, bench lab, access manifest, BYOK, command menu
f450eb0 feat(engine): Playwright driver, BYOK + mock policies, trace recorder, guarded replay runner
0056374 feat(core): trace schema, pure guards, verifier, drifting mock EHR app
```
