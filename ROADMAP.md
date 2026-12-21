# Project Roadmap

## Phase 1: The Cybernetic DJ (Complete)
- AI-driven track selection based on BPM, Key, and Energy.
- Real-time audience feedback loop via WebSockets.
- Gamified user experience (Vibe Points & Streaks).

## Phase 2: Production & Global Expansion (Complete)
- **Milestone 4: Cybernetic Intelligence:** ML-driven vibe analysis, predictive queuing, and persistent profiles.
- **Milestone 5: Global Network:** Multi-venue support (SQLite WAL), geographic discovery, and DMX hardware lighting control.
- **Milestone 6: Professional Audio Refinement:** Stabilized SoundTouch C++ implementation and master bus compressor.

## Phase 3: The Sentient Venue (Complete)
- **Milestone 8: Infinite Catalog:** Spotify API integration and on-the-fly BPM/Key analysis via Librosa.
- **Milestone 9: The Virtual MC:** Generative TTS (Text-to-Speech) for automated crowd hype.
- **Milestone 10: Stem-Level Mixing:** Real-time 4-stem separation (Demucs) for algorithmic mashups.

## Phase 4: Decentralized Collective & Extreme Interactivity (Active)
- **Milestone 11: Biometric Sync (Completed in v3.4.0/v3.5.0)**
  - Implement a high-frequency telemetry ingestion microservice (`src/telemetry/`).
  - Integrate with WearOS/Apple Watch to read aggregate crowd heart rates.
  - Trigger "Peak Mode" automatically based on biometric delta spikes.
- **Milestone 12: Generative Immersion (Completed in v3.4.0/v3.5.0)**
  - Connect audio feature extraction to a local ComfyUI/Stable Diffusion node.
  - Generate and project real-time, audio-reactive video synthesis (synced to specific stem isolation).
  - Implement the "Vibe Orb" WebXR visualization (`src/static/vibe_orb.html`) for remote attendees.
- **Milestone 13: Unified Experience & Multi-Agent Autonomy (Active)**
  - Consolidate all venue controls into a single-page command dashboard UI (`src/static/index.html`).
  - Desktop System Tray Icon controller (`src/tray.py`) with process management and server logs.
  - Introduce the CDC DAO governance structure for macro-venue rules (`src/api/governance.py`).
  - Deploy secondary AI DJ agents with distinct stylistic archetypes for live "DJ Battles."

## Portfolio Tiers (this repo; single-project workspace)
- **Tier 1 (Core):** `src/main.py` FastAPI brain + `src/static/index.html` command dashboard + vibe-score/conductor path (`src/core/conductor.py`, `src/ml/neural_conductor.py`, `src/api/ml_endpoints.py`).
- **Tier 2 (Supporting):** telemetry/biometrics (`src/telemetry/`), DAO governance (`src/api/governance.py`), analytics (`src/api/analytics.py`), generative visuals, Spotify import, agent battles, tray controller (`src/tray.py`), mobile app (`mobile/`), Vibe Orb (`src/static/vibe_orb.html`).
- **Tier 3 (Long-horizon, keep warm):** WebRTC sub-50ms audio (`TODO.md`), OLA WebSocket proxy for `dmx_controller.cpp`, mobile AR visualizers, Rust/C++ ONNX conductor port.
- **Scope gate:** `external/auto_dj_script` is reference-staging only (pinned submodule reference; no build cycles) until Robert lifts the hold.
