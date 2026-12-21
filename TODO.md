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

## Backlog / Technical Debt
- [ ] Evaluate porting the core `evaluate_track_fit` Random Forest logic to a faster, compiled language (like Rust / C++ ONNX Runtime) if multi-agent concurrent evaluation becomes a bottleneck.
- [ ] Deduplicate vibe-score conductor logic: `src/main.py` (`calculate_vibe_score`/`evaluate_track_fit`, weights 0.20/0.20/0.10/0.30/0.20, reads global `dj_state.energy_trend`) has drifted from `src/core/conductor.py` (weights 0.15/0.15/0.10/0.35/0.25 + `pref_bonus` + ML call). `src/api/ml_endpoints.py` uses `src.main`'s copy. Decide the canonical module and route all callers through it (needs `pytest tests/` green before/after — blocked on shell).
- [ ] Deduplicate DB helpers + state: `src/main.py` redefines `get_db_connection`/`load_track_catalog` verbatim from `src/db/database.py` and its own `TrackState` alongside `src/core/conductor.py:TrackState`. Canonicalize on `src/db/database.py` + one state owner (needs `pytest tests/` green before/after — blocked on shell).

## Phase 5 Ideation
- [ ] Draft an architecture diagram for real-time mobile AR visualizers running on iOS/Android clients tracking native spatial position against the DMX venue grid.
- [ ] Design an Open Lighting Architecture (OLA) WebSocket proxy for the `dmx_controller.cpp` to decouple hardware from the core rendering engine.
