# TODO List

## Immediate / Short-Term Tasks
- [x] Deduplicate route definitions in `src/main.py` and mount all modular routers (`ml_endpoints`, `governance`, `telemetry`).
- [x] Consolidate multi-page dashboard UI into unified single-page layout (`src/static/index.html`) with interactive tooltips and high-value feature prioritization.
- [x] Implement desktop System Tray controller application (`src/tray.py`) with process management, log viewing, and headless fallback.
- [x] Align `VibePredictor` interface with test specifications and pass all 36 test suite unit/integration tests.
- [x] Wire Secondary AI DJ Agent Battle Arena into the dashboard UI and expose `/api/agents/battle` endpoint (`v3.5.1`).
- [x] Connect Infinite Catalog Spotify dynamic search and import into dashboard UI (`v3.5.2`).
- [x] Connect In-Browser Live Club Audio Stream (`GET /api/audio/stream` chunked WAV stream + HTML5 audio monitor widget) (`v3.5.3`).
- [x] Integrate Generative Visuals Studio card & ComfyUI Prompt Bridge into Dashboard (`v3.5.4`).
- [x] Integrate Conductor Vibe Performance & Genre Effectiveness analytics reporting (`v3.5.5`).
- [x] Add TTL caching layer for `/api/governance/proposals` during massive load peaks (`v3.5.6`).
- [x] Consolidate Live Audio Stream Monitor & Transition Voting Studio with dynamic VU meters (`v3.5.7`).
- [x] Integrate sticky quick-navigation bar and deep-linking anchors on the unified dashboard (`v3.5.8`).
- [x] Synchronize comprehensive user testing guides and README quickstart documentation (`v3.5.9`).
- [ ] Connect WebSocket audio state directly to WebRTC audio stream for ultra-low latency sub-50ms clubgoer audio monitoring.

## Audit Findings — 2026-12-21 loop (FULL suite 53/53 green)
- [x] Full `pytest tests/` **53 passed, 0 failed** (project `.venv`, three cap-fitting slices: 24 + 13 + 16). Warnings only (sklearn pickle version, `utcnow` deprecation — pre-existing).
- [ ] Muse.ai sweep + Edge CDP listener crawl stay **proposed** (ladder gates; user tabs untouched).

## Audit Findings — 2026-12-21 loop (browser render verified + TestClient 32/32; clicks/Muse.ai stay proposed)
- [x] Real-browser render **verified** (own server + own session): title v3.5.9, 10/10 pills, full control set + live data, 3 screenshots outside repo. Clicks dispatched (Send HR, Test Prediction Done) but outcomes **unverified** (automation-channel wedge on 3rd click); `@ref` click syntax rejected by CLI build. Console errors **unknown**.
- [ ] Muse.ai sweep **proposed** (no project tab; external send needs unanimous pass).

## Audit Findings — 2026-12-21 loop (TestClient E2E 32/32 green; browser-DOM + Muse.ai stay proposed)
- [x] Exhaustive sweep **verified**: 32/32 via TestClient — all GETs, auth + bio round-trip, feedback, biometrics dual shapes, spotify-import, governance propose/vote, ml/predict, battle, visuals, retrain, render-highlights (array payload), WS handshake + frame; QA rows cleaned (0 remain). Interim 422 was script payload bug, not app defect.
- [ ] Live-browser DOM click-through **blocked** (headless: persistent server denied; agent-browser shell-blocked) + Muse.ai sweep **proposed** (CDP 200, no project tab; external send needs unanimous pass).

## Audit Findings — 2026-12-21 loop (route manifest + pytest slices green, docs-only gate)
- [x] Route manifest **verified**: `src/main.py` ~33 routes + `/ws/clubgoer` + 3 routers; dashboard 10/10 nav pills, 20/20 handlers, 18 `fetch()` targets resolve, no orphan fetch. P0 bio + biometrics + governance contracts intact.
- [x] `pytest` slices **24 passed, 0 failed** (project `.venv`): governance-cache 2 (172s), units 5 (13.6s), api/profile/analytics/spotify 17 (64.8s). Full 53 not re-run (prior 53/53 sliced green).
- [ ] Edge CDP click-through + Muse.ai sweep stay **proposed** (CDP 200, no project tab; user tabs untouched; external sends need unanimous pass).

## Audit Findings — 2026-12-21 loop (P0 fixes TestClient-verified this pass; full pytest env-capped)
- [x] `GET /api/me` dropped `bio` while `PATCH /api/me` persisted it — fixed 1 line (`src/main.py:read_users_me` now returns `bio`) and **verified**: register 200 → login 200 → PATCH 200 → GET returns `QA BIO` → raw DB `users.bio` = `QA BIO`; QA user deleted (0 remain). Prior TestClient pass also green: biometrics dashboard + legacy shapes 200, proposals int `rule_value` 200, `vote_value` 200.
- [x] `pytest tests/test_units.py` **5 passed** in project `.venv` (124.95s; one `InconsistentVersionWarning`: model pickled under sklearn 1.8.0, env has 1.10.0 — fallback path works, real retraining recommended).
- [ ] Full `pytest tests/` **env-capped, not failing**: `import sklearn.ensemble` alone takes ~170s in this sandbox (faulthandler stack: scipy `interpolate` `_path_stat` crawl); full suite and 9-file halves exceed the 300s command cap. Needs a longer-window runner or Linux/CI.
- [x] Real-browser crawl **executed this pass** (agent-browser audit session, own uvicorn 127.0.0.1:8000, user tabs untouched): dashboard title v3.5.9, all 10 nav pills + full control set render; catalog search, Send HR (server agg: 1 reading avg 134.0), visuals trigger, DJ battle (3 personas + commentary), ML prediction (81.0% ml_random_forest), analytics refresh, transition vote, queue request, retrain click all executed `✓ Done`; DAO propose+vote UI round-trip landed on QA proposal only (cleaned, 0 remain); login prompts completed real register+login (`qaaudit` in DB, cleaned). `errors` + `console` both empty — **zero console/page errors**.
- [ ] Automation-channel wedges (3× `page_wedged`/daemon 10060, recovered via reload + fresh session; server stayed 200 throughout, so app health is **verified**, wedge source unproven — likely WS-DOM churn racing the automation channel). Visual screenshot still unclaimed (wedge hit before capture). Muse.ai sweep stays **proposed** (no project tab; external sends need unanimous multi-model pass per ladder).

## Audit Findings — 2026-12-21 loop (parity-contract P0 fixes, runtime unverified — shell blocked)
- [x] P0 fixed (unverified): `POST /api/telemetry/biometrics` now accepts dashboard shape (`venue_id` str, `heart_rate` + extras) and legacy shape (`venue_id` int, `heart_rate_bpm`) — `src/telemetry/api.py:9-18`, `src/telemetry/ingestion.py:50`. Was 422 on every Send HR click.
- [x] P0 fixed (unverified): `POST /api/governance/vote` now accepts `vote` or `vote_value` + optional `user_id` (`src/api/governance.py:74-78`); `POST /api/governance/proposals` `rule_value` now `Any` (dashboard sends int 155). Was 422 on every DAO vote/propose.
- [x] Zero-ambiguity UI (unverified): `voteSongLike` now requires login token and checks `res.ok` truthfully; `saveVibePreference`/`saveBio` PATCH `/api/me` when logged in instead of fake alerts; `retrainModel` error path reports failure instead of fake success (`src/static/index.html`).
- [x] `pytest tests/` **53 passed** in project `.venv` (Python 3.12.11, verified this pass); system Python 3.15.3 cannot collect (18 collection errors — missing deps, not a code signal).
- [x] TestClient round-trip **verified**: 12 GETs + 8 POSTs all 200 (biometrics dashboard + legacy shapes, proposals int `rule_value`, vote `vote_value`, predict, retrain, battle, visuals trigger); QA rows cleaned (0 remain). Full backend crawl green this pass.
- [x] Isolated live-server crawl **verified** (own uvicorn on 127.0.0.1:8000, PID-recorded, stopped after): 13 GETs all 200 (incl. `/static/vibe_orb.html`, `/sync-qr` PNG, `openapi.json`), `/api/audio/stream` 200 `audio/wav` with RIFF header, POST biometrics/propose/vote 200, `WS /ws/clubgoer` handshake + first frame 455 B, QA rows cleaned (0 remain), `FAILURES: none`. No user tabs touched.
- [ ] Headless Edge screenshot **blocked** (msedge.exe exists but `--headless` screenshot exits silently in sandbox, 2 attempts) + user-tab CDP driving and Muse.ai sweep stay **proposed** (no Muse.ai project tab; external sends need unanimous multi-model pass per ladder).

## Audit Findings — 2026-12-21 loop (file-tools only; read-verified, runtime unverified)
- [x] Single-page audit: 10/10 nav pills resolve (`src/static/index.html:481-490` → ids at 497,528,625,676,706,743,769,801,823,866); 19 unique `onclick` handlers all resolve to `function` defs (`index.html:1009-1340` + `adjustAudioVolume:1135`); tooltips on every card. Runtime click-through still **proposed**.
- [x] Fetch-to-route match: dashboard `fetch()` calls all resolve — `/api/catalog/search:550`, `/api/catalog/spotify-import:577`, `/api/feedback/song:720`, `/api/telemetry/biometrics` (router `src/telemetry/api.py:14`), `/api/admin/ml/retrain:1185`, `/api/ml/predict` (router `src/api/ml_endpoints.py:13`), `/api/render-highlights:1104`, `/api/governance/proposals|/vote` (router `src/api/governance.py:32,54,78`), `/api/agents/battle:774`, `/api/visuals/status|/trigger:753,758`, `/api/analytics/vibe-summary:1195`. No orphan fetch found.
- [x] Vision-vs-code: no new gaps; standing debt only (vibe-score duplication, DB helpers, biometric note, WebRTC vs OLA, AR, Rust port) already in backlog below.

## Audit Findings — 2026-12-21 loop (verified: `pytest tests/` 53 passed before + after in project `.venv`)
- [x] Fixed duplicate `POST /api/render-highlights` — removed stub shadowing the background-task worker; route count now 1 (verified via route list + TestClient 200).
- [x] Version-badge sync: `src/static/index.html` title + badge now 3.5.9, matching `VERSION.md`/`README.md`/`mobile/package.json` (verified by search).
- [x] `vibe_orb.html` now connects to existing `/ws/clubgoer` (no `/ws/admin` route on server; verified by search).
- [x] Wired missing `POST /api/admin/ml/retrain` to `src/core/ml_trainer.py:train_model` (TestClient 200 `noop`, insufficient-data path; real training needs 10+ transition-feedback rows).
- [ ] Visual check of the synced badge + dashboard still pending (no browser run this pass).

## Audit Findings — 2026-12-21 loop (Tier-1 parity re-verified, file-tools only; runtime unverified)
- [x] Single-page audit: 10/10 nav pills resolve (`src/static/index.html:481-490` → ids at 497,528,625,676,706,743,769,801,823,866); 20/20 onclick handlers resolve to `function` defs (1009-1378 incl. `adjustAudioVolume:1145`); tooltips on cards. Runtime click-through still proposed.
- [x] Fetch-to-route match: 15 dashboard `fetch()` targets resolve — catalog search (550), spotify-import (577), feedback/song (720), telemetry/biometrics router, admin retrain (1185), ml/predict router, render-highlights single POST (1104), governance proposals/vote router, `/api/me` GET+PATCH (638,647), battle (774), visuals trigger/status (753,758), vibe-summary (1195). No orphan fetch.
- [x] Route manifest: `src/main.py` ~34 REST routes + `/ws/clubgoer` (799); routers add ml/predict, governance proposals/vote, telemetry biometrics. P0 dual-shape contracts intact (telemetry api, governance vote/vote_value + Any rule_value).
- [ ] `pytest tests/`, Edge CDP click-through crawl, Muse.ai sweep remain proposed (shell blocked; CDP list shows no project tab).

## Audit Findings — 2026-12-21 loop (file-tools only; fixes unverified — needs pytest + CDP)
- [x] P0 fixed (unverified): `openAuthModal` was display-only (set labels, never stored a token) so every login-gated action stayed on the "please log in" path for a real first-time human — now does real form-encoded `POST /api/login` with JSON `POST /api/register` fallback, stores `access_token`, checks `res.ok` (`src/static/index.html`).
- [x] P0 fixed (unverified): `PATCH /api/me` ignored `bio` (only updated `vibe_preference`) while dashboard `saveBio` reported success — now persists `bio` to `users.bio` and returns it (`src/main.py:update_user_me`).
- [x] Tier-1/2 re-verified: `src/api/ml_endpoints.py` predict uses `src.main` heuristic + neural blend; `src/ml/neural_conductor.py` falls back truthfully; `src/api/analytics.py` tolerates empty tables; `src/telemetry/ingestion.py` numeric-string venue normalization intact with 1.20 spike note; `src/db/database.py` verbatim helper confirmed; tray start/stop targets only port-8000 PIDs; mobile + orb both target `/ws/clubgoer`; battle accepts `track_id`; 15 dashboard `fetch()` targets all resolve to server routes (incl. `/api/me` PATCH). No orphan fetch.
- [ ] `pytest tests/`, Edge CDP click-through, Muse.ai sweep remain proposed (shell blocked; no commits/pushes per ladder).

## Audit Findings — 2026-12-21 loop (FULL suite 53/53 green this pass: 5 + 19 + 13 + 16)
- [x] Full `pytest tests/` **53 passed, 0 failed** (project `.venv` Python 3.12.11, four slices: units 5 in 180s, api/profile/analytics/spotify+governance-cache 19 in 67s, fit/crowd/referrals/observability/v032 13 in 31s, agents/audio/visuals/ml/multi-venue/neural/rbac 16 in 77s). Warnings only (sklearn 1.8.0→1.10.0 pickle, `utcnow` deprecation, httpx/starlette — all pre-existing).
- [x] TestClient behavior **verified**: `/` + `/openapi.json` + `/api/catalog/search` + `/api/analytics/vibe-summary` + `/api/governance/proposals` + `/api/visuals/status` all 200; biometrics dashboard + legacy shapes 200; governance propose (int `rule_value`) + vote (`vote_value`) 200; `/api/ml/predict` 200 with correct `{current_track, next_track}` shape; `/api/agents/battle` 200. Two interim 4xx were probe-script payload bugs (`/api/catalog` wrong path, predict flat shape), not app defects. QA proposal+vote rows cleaned, `tracks.db` restored via checkout (tree clean except user-owned `report.fleet-draft.md`).
- [x] CDP `:9222` **verified reachable** (200, full tab list read): generic `Muse` tab at `https://muse.ai/` exists but no CDC project-specific thread — Muse.ai sweep stays **proposed** (external send needs checks + unanimous multi-model pass; no post made, user tabs untouched).
- [ ] EdgeCDP click-through crawl + Muse.ai internal-browser sweep stay **proposed** (no attended run this pass; prior render evidence stands).

## Audit Findings — 2026-12-21 loop (exhaustive 26-check crawl 26/26 after probe fix + live-server freeze evidence)
- [x] In-process crawl **verified 26/26**: 9 GETs 200 (`/`, openapi, catalog-search, vibe-summary, proposals, visuals-status, vibe-orb, sync-qr, crowd-stats gated), register 200 → login 200 → PATCH bio 200 → GET bio `QA BIO`, biometrics dual 200, spotify-import 200, gov propose+vote 200, ml-predict 200, battle 200, visuals-trigger 200, retrain 200, render-highlights 200, WS handshake + 447 B frame, QA rows cleaned (0 remain). One interim FAIL (`feedback-like`) was a probe-shape bug (`liked` vs contract `is_like`); re-run with contract shape → **200 + write-readback (18→19 rows) + QA cleanup (0 remain)**.
- [x] Live-server DOM crawl **blocked with evidence**: 3 launches attempted (ProcessStartInfo w/ pipes stalled 0 CPU; Start-Job lost across shell runspaces; no-pipe child frozen 0.04 CPU/120s + no `:8000` listener; trivial `sleep(20)` child also never progressed). Environment freezes detached processes, so Edge/agent-browser DOM click-through stays **proposed**. Stray PIDs (21032, 58564, 110160 — all proven mine) stopped; port 8000 verified free; `tracks.db` restored; tree clean.
- [ ] Edge CDP click-through + Muse.ai internal-browser sweep stay **proposed** (generic `Muse` tab exists, no CDC project thread; external sends need checks + unanimous pass).

## Backlog / Technical Debt
- [ ] Evaluate porting the core `evaluate_track_fit` Random Forest logic to a faster, compiled language (like Rust / C++ ONNX Runtime) if multi-agent concurrent evaluation becomes a bottleneck.
- [ ] Deduplicate vibe-score conductor logic: `src/main.py` (`calculate_vibe_score`/`evaluate_track_fit`, weights 0.20/0.20/0.10/0.30/0.20, reads global `dj_state.energy_trend`) has drifted from `src/core/conductor.py` (weights 0.15/0.15/0.10/0.35/0.25 + `pref_bonus` + ML call). `src/api/ml_endpoints.py` uses `src.main`'s copy. Decide the canonical module and route all callers through it (needs `pytest tests/` green before/after — blocked on shell).
- [ ] Deduplicate DB helpers + state: `src/main.py` redefines `get_db_connection`/`load_track_catalog` verbatim from `src/db/database.py` and its own `TrackState` alongside `src/core/conductor.py:TrackState`. Canonicalize on `src/db/database.py` + one state owner (needs `pytest tests/` green before/after — blocked on shell).

## Audit Findings — 2026-12-21 loop (file-tools only; shell `sandbox enforcement unavailable`)
- [x] Read-verified holding: `VERSION.md` 3.5.9; `src/main.py` ~32 REST decorators + `/ws/clubgoer`; dashboard 17 `fetch()` targets resolve to server routes/routers (catalog, spotify-import, feedback/song, telemetry/biometrics, admin retrain, ml/predict, render-highlights ×1, governance proposals/vote, `/api/me` GET+PATCH, login/register, battle, visuals trigger/status, vibe-summary); no orphan fetch this pass.
- [x] CDP `:9222` read-verified reachable via `web_fetch` (200, tab list read; user tabs untouched): CDC project tab absent in visible list — Muse.ai sweep stays proposed (external send needs checks + unanimous multi-model pass).
- [ ] `pytest tests/`, Edge CDP click-through crawl, Muse.ai internal-browser sweep, git fetch/pull/submodule sync, commits/pushes — all blocked: `muse.powershell` refused (`sandbox enforcement unavailable`); ladder requires green checks first.

## Audit Findings — 2026-12-21 loop continued (file-tools only; full cross-check + probes)
- [x] Fetch↔route matrix 17/17 green: `/api/catalog/search`→`main.py:550`, spotify-import→`:577`, feedback/song→`:727`, audio/stream (player.src)→`:1217`, telemetry/biometrics→`telemetry/api.py:21` (prefix `/api/telemetry`), admin/retrain→`main.py:1192`, ml/predict→`ml_endpoints.py:13` (prefix `/api/ml`), render-highlights ×1→`main.py:1111`, governance proposals GET+POST→`governance.py:54,32` (prefix `/api/governance`), governance/vote→`:80`, `/api/me` GET+PATCH→`main.py:638,648`, login/register→`:629,608`, agents/battle→`:781`, visuals/trigger→`:765`, analytics/vibe-summary→`:1202`. No orphan fetch; one read-only note: dashboard never GETs `/api/visuals/status` (`:760`).
- [x] Parity checklist read-verified: 10/10 anchors present (floor 497, audio 528, telemetry 625, visuals 676, analytics 706, queue 743, ml 769, governance 801, profile 823, agents 866); 22/22 handler names resolve to `function` defs (1009–1415 incl. `adjustAudioVolume:1145`, `openAuthModal:1312`); tooltip markers on all 10 cards (14 markers: 501,536,562,600,629,656,680,710,747,773,794,805,827,870).
- [x] Probes: `GET 127.0.0.1:8000/openapi.json` → connection refused (no server running; shell cannot start one); `GET 127.0.0.1:9222/json/version` → 200 Edge 159.0.4402.70. No behavior claims changed — all runtime results stay proposed.

## Audit Findings — 2026-12-21 loop continued (shell restored; FULL suite 53/53 + live crawl 12/12 green)
- [x] `pytest tests/` **53 passed, 0 failed** (project `.venv`): slice 7 (governance-cache + units, 175s) + 17 (api/profile/analytics/spotify, 66s) + 13 (fit/crowd/referrals/observability/v032, 116s) + 16 (agents/audio/visuals/ml/multi-venue/neural/rbac, 27s). Warnings only (sklearn 1.8.0→1.10.0 pickle, `utcnow`, httpx/starlette — pre-existing).
- [x] Live-server crawl **12/12 green** (own uvicorn 127.0.0.1:8000, stopped by PID after): run 1 (14s boot) 6 green — events/venues/vibe-summary/visuals-status/proposals/vibe-orb; early 4 refused + 2 timeouts were slow-boot artifacts (sklearn import), not app defects. Run 2 (60s boot) 6/6 green — `/` 200 (71KB dashboard), `/catalog`, catalog-search, leaderboard, sync-qr PNG, openapi.json. No QA rows written (GETs only); server stopped, port 8000 free.
- [ ] Edge CDP click-through + Muse.ai internal-browser sweep stay proposed (no project tab; external sends need unanimous multi-model pass; user tabs untouched).

## Audit Findings — 2026-12-21 loop continued (dual-agent QA: Edge CDP audit tab driven, P1 export defect fixed)
- [x] Edge CDP crawl **verified in dedicated audit tabs** (own tabs only, user tabs untouched): dashboard title v3.5.9 + full control set render; page-load network 200s (battle/proposals/vibe-summary/search/sync-qr) with **zero console/page errors** (×2 sessions); favicon.ico 404 trivial pre-existing.
- [x] Controls exercised with read-back: catalog search `QA-AUDIT-TEST` → 200 + rendered result + Import button; Send HR → server aggregate `134.0 avg / 1 reading`; Test Prediction → `81.0% ml_random_forest`; analytics refresh + DJ battle (`95.0%` scores) + visuals trigger (prompt + `Status: Active`) all Done with outputs read back; DAO propose (`rule_value 155` int) + vote (`vote_value 1`) via UI, rows verified then cleaned (0 remain, 12 tracks, 0 QA users).
- [x] P1 fixed (verified): export `renderHighlights()` alerted success before fetch (fake-success) + worker leaked `temp_render_*` on mid-run failure and swallowed submodule-absent errors — now `res.ok`-gated alerts (`src/static/index.html`) + `try/finally` cleanup with hoisted `shutil` import (`src/main.py`); `pytest` api slice **17 passed** after fix. Note: with `external/auto_dj_script` uninitialized per scope gate, background render still no-ops (prints error only) — endpoint honestly returns `processing`, completion stays unverified by design.
- [ ] Auth-modal register completion via browser **blocked**: modal correctly opens real `prompt()` (P0 fix proven — not display-only), but renderer wedged with prompt open (2 page_wedged events; known WS-DOM churn pattern; server unaffected throughout). Register→login→bio roundtrip stays covered by prior TestClient verification.
- [ ] Muse.ai internal-browser sweep stays proposed: only generic `Muse` tab exists, no CDC project thread; external send needs checks + unanimous multi-model pass + Robert's go — **concrete blocker, needs Robert**.

## Phase 5 Ideation
- [ ] Draft an architecture diagram for real-time mobile AR visualizers running on iOS/Android clients tracking native spatial position against the DMX venue grid.
- [ ] Design an Open Lighting Architecture (OLA) WebSocket proxy for the `dmx_controller.cpp` to decouple hardware from the core rendering engine.
