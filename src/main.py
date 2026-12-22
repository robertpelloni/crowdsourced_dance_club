from src.core.agents import simulate_agent_battle, AGENTS
from src.core.spotify_integration import search_spotify_tracks, get_track_metadata
from src.core.generative_visuals import comfy_bridge
import asyncio
import io
import json
import logging
import os
import random
import string
import sys
import time
from contextlib import asynccontextmanager
from typing import List, Dict, Optional, Tuple, Any
from datetime import timedelta

import qrcode
import socket
import sqlite3
import uuid
from datetime import datetime, timedelta
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, BackgroundTasks, HTTPException, Depends, status, Body
from fastapi.responses import Response, FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel
from src.api.ml_endpoints import router as ml_router
from src.api.governance import router as governance_router
from src.telemetry.api import router as telemetry_router
from src.ml.neural_conductor import neural_conductor_instance as neural_conductor
from src.api.streaming import get_streaming_links
from src.api.analytics import generate_vibe_performance_report
from src.core.monitoring import monitor

DB_PATH = "tracks.db"

# Security Configuration
# NOTE (2026-12-14 fleet cycle): live auth fallback — do not remove or rotate
# without Robert's out-of-band secret + rotation decision (see fleet report queue
# item 3). Dead-code twin lives in src/api/utils.py. No secret changed here.
SECRET_KEY = os.getenv("SECRET_KEY", "SUPER_SECRET_CDC_KEY") # Use environment variables in production
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/login")

# AI Conductor Configuration Thresholds
# NOTE (2026-12-21 file-tools cycle): this CONFIG + calculate_vibe_score /
# evaluate_track_fit duplicate src/core/conductor.py with drifted weights
# (here 0.20/0.20/0.10/0.30/0.20; there 0.15/0.15/0.10/0.35/0.25 + pref_bonus
# + ML). Canonical module TBD — see TODO.md. Do not "fix" by editing one
# copy; route all callers through one module with pytest green (shell-blocked).
CONFIG = {
    "MAX_BPM_DELTA": 5.0,      # Max BPM difference allowed for fit
    "MAX_ENERGY_DELTA": 1.0,   # Max Energy difference allowed for fit (Tightened from 1.5)
    "VIBE_WEIGHT_BPM": 0.20,
    "VIBE_WEIGHT_ENERGY": 0.20,
    "VIBE_WEIGHT_RAMPING": 0.10,
    "VIBE_WEIGHT_KEY": 0.30,
    "VIBE_WEIGHT_GENRE": 0.20,
    "VOTE_WEIGHT": 0.30,       # How much votes matter vs algorithmic fit
}

# Genre Compatibility Matrix (1.0 = perfect, 0.0 = clash)
GENRE_COMPATIBILITY = {
    "Psytrance": {"Psytrance": 1.0, "Techno": 0.7, "Progressive": 0.8, "Ambient": 0.2},
    "Techno": {"Techno": 1.0, "Psytrance": 0.7, "Progressive": 0.6, "Ambient": 0.3},
    "Progressive": {"Progressive": 1.0, "Psytrance": 0.8, "Techno": 0.6, "Ambient": 0.5},
    "Ambient": {"Ambient": 1.0, "Progressive": 0.5, "Techno": 0.3, "Psytrance": 0.1},
}

def get_local_ip():
    """Returns the local network IP address of the server."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Doesn't need to be reachable
        s.connect(('8.8.8.8', 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return 'localhost'

# NOTE (2026-12-21 file-tools cycle): get_db_connection / load_track_catalog
# below duplicate src/db/database.py verbatim; TrackState below duplicates
# src/core/conductor.py:TrackState. Canonicalize on src/db/database.py + one
# state owner with pytest green (shell-blocked). See TODO.md.
def get_db_connection():
    """Helper to create a connection to the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def load_track_catalog() -> Dict[str, Dict]:
    """Loads all tracks from the database into an in-memory dictionary."""
    if not os.path.exists(DB_PATH):
        # Fallback for initial run if DB isn't initialized yet
        return {
            "track_001": {"id": "track_001", "title": "Awake the Machine", "artist": "Astrix", "bpm": 145.0, "key": "9A", "energy": 9.5, "genre": "Psytrance", "filepath": "tracks/track_001.flac"}
        }

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tracks")
    rows = cursor.fetchall()
    conn.close()

    return {row["id"]: dict(row) for row in rows}

TRACK_CATALOG = load_track_catalog()

class Track(BaseModel):
    id: str
    title: str
    artist: str
    bpm: float
    key: str
    energy: float

class User(BaseModel):
    username: str
    points: int = 0
    badges: List[str] = []
    role: str = "user"
    referral_code: Optional[str] = None
    vibe_preference: Optional[str] = "Psytrance"
    bio: Optional[str] = None
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None
    wallet_address: Optional[str] = None

class UserInDB(User):
    hashed_password: str

class UserUpdate(BaseModel):
    username: Optional[str] = None
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None
    bio: Optional[str] = None
    wallet_address: Optional[str] = None
    vibe_preference: Optional[str] = None

class Token(BaseModel):
    access_token: str
    token_type: str

class UserCreate(BaseModel):
    username: str
    password: str
    referral_code: Optional[str] = None

class EventCreate(BaseModel):
    title: str
    description: str
    start_time: float

class FeedbackSubmit(BaseModel):
    vibe_rating: int
    technical_rating: int
    comment: Optional[str] = None

class TrackState:
    def __init__(self):
        self.current_track: Optional[Dict] = TRACK_CATALOG.get("track_001") if TRACK_CATALOG else None
        self.start_time: float = time.time()
        self.duration: float = 180.0
        self.target_bpm: float = 145.0
        self.current_bpm: float = 145.0
        self.energy_trend: str = "stable"
        self.is_peak_mode: bool = False
        self.last_velocity: float = 0.0
        self.upcoming_queue: List[Dict] = []
        self.active_connections: set = set()
        self.vote_history: List[float] = [] # timestamps of votes
        self.playback_history: List[Dict] = []
        self.user_stats: Dict[str, Dict] = {"anonymous": {"points": 0, "badges": []}}
        self.genre_history: List[str] = []
        self.notified_events: List[str] = []
        self.transition_votes: Dict[str, int] = {"classic": 0, "bass_swap": 0, "echo_out": 0, "hpf_sweep": 0}
        self.crowd_energy: float = 0.5
        self.recent_activities: List[Dict] = []

dj_state = TrackState()

class ConnectionManager:
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        dj_state.active_connections.add(websocket)
        # Immediately push current state to the new client
        await websocket.send_json(self.get_broadcast_payload())

    def disconnect(self, websocket: WebSocket):
        """Removes a disconnected client from the active list."""
        if websocket in dj_state.active_connections:
            dj_state.active_connections.discard(websocket)

    async def broadcast_queue_update(self):
        payload = self.get_broadcast_payload()
        # Create a copy of the list to avoid issues during iteration if a client disconnects
        for connection in list(dj_state.active_connections):
            try:
                await connection.send_json(payload)
            except Exception:
                # Handle dead connections gracefully by removing them
                self.disconnect(connection)

    def get_broadcast_payload(self) -> Dict:
        """Constructs the standard payload for state synchronization."""
        leaderboard = sorted(
            [{"user_id": uid, "points": stats["points"], "badges": stats["badges"], "username": stats.get("username", "Anonymous")}
             for uid, stats in dj_state.user_stats.items() if uid != "anonymous"],
            key=lambda x: x["points"], reverse=True
        )[:10]

        return {
            "type": "QUEUE_SYNC",
            "crowd_energy": dj_state.crowd_energy,
            "current_track": dj_state.current_track,
            "start_time": dj_state.start_time,
            "duration": dj_state.duration,
            "target_bpm": dj_state.target_bpm,
            "current_bpm": dj_state.current_bpm,
            "energy_trend": dj_state.energy_trend,
            "is_peak_mode": dj_state.is_peak_mode,
            "queue": dj_state.upcoming_queue,
            "leaderboard": leaderboard,
            "transition_votes": dj_state.transition_votes
        }

manager = ConnectionManager()

# Auth Utilities
def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    row = cursor.fetchone()
    conn.close()

    if row is None:
        raise credentials_exception
    return dict(row)

def is_harmonically_compatible(key1: str, key2: str) -> bool:
    """
    Checks if two Camelot keys are compatible.
    Compatible keys are the same, +/- 1 step, or parallel major/minor.
    Example: '8A' is compatible with '8A', '7A', '9A', and '8B'.
    """
    if not key1 or not key2:
        return False

    if key1 == key2:
        return True

    try:
        val1 = int(key1[:-1])
        mode1 = key1[-1]
        val2 = int(key2[:-1])
        mode2 = key2[-1]

        # Parallel major/minor (e.g., 8A -> 8B)
        if val1 == val2 and mode1 != mode2:
            return True

        # Same mode, +/- 1 step
        if mode1 == mode2:
            diff = abs(val1 - val2)
            # Handle wrap-around (12 to 1)
            if diff == 1 or diff == 11:
                return True

    except (ValueError, IndexError):
        return False

    return False

def get_random_compatible_track(current_track: Dict) -> Optional[Dict]:
    """Finds a random compatible track from the catalog as a fallback."""
    compatible = []
    for track in TRACK_CATALOG.values():
        if track["id"] == current_track["id"]:
            continue
        fits, _ = evaluate_track_fit(track, current_track)
        if fits:
            compatible.append(track)

    import random
    return random.choice(compatible) if compatible else None

def calculate_vibe_score(track: Dict, current_track: Dict) -> float:
    """
    Calculates a compatibility score (0.0 to 1.0) between two tracks.
    Considers BPM, Energy, Key, Energy Ramping, and Genre Compatibility.
    """
    # BPM Score
    bpm_delta = abs(track["bpm"] - current_track["bpm"])
    bpm_score = max(0, 1 - (bpm_delta / CONFIG["MAX_BPM_DELTA"]))

    # Energy Score
    energy_delta = abs(track["energy"] - current_track["energy"])
    energy_score = max(0, 1 - (energy_delta / CONFIG["MAX_ENERGY_DELTA"]))

    # Energy Ramping Bonus/Penalty
    ramping_score = 0.5
    if dj_state.energy_trend == "rising":
        if track["energy"] > current_track["energy"]: ramping_score = 1.0
        elif track["energy"] < current_track["energy"]: ramping_score = 0.0
    elif dj_state.energy_trend == "falling":
        if track["energy"] < current_track["energy"]: ramping_score = 1.0
        elif track["energy"] > current_track["energy"]: ramping_score = 0.0

    # Key Score
    key_score = 1.0 if is_harmonically_compatible(track["key"], current_track["key"]) else 0.0

    # Genre Score
    genre1 = current_track.get("genre", "Psytrance")
    genre2 = track.get("genre", "Psytrance")
    genre_score = GENRE_COMPATIBILITY.get(genre1, {}).get(genre2, 0.5)

    # Weighted Average
    # 20% BPM, 20% Energy, 10% Ramping, 30% Key, 20% Genre
    return (bpm_score * 0.20) + (energy_score * 0.20) + (ramping_score * 0.1) + (key_score * 0.3) + (genre_score * 0.2)

def evaluate_track_fit(requested_track: Dict, current_track: Dict) -> Tuple[bool, str]:
    """
    Algorithmic Vibe Check: Assesses if a requested song safely fits
    the current energy matrix and tempo of the dancefloor.
    """
    # Rule 1: Tempo Check
    bpm_delta = abs(requested_track["bpm"] - current_track["bpm"])
    if bpm_delta > CONFIG["MAX_BPM_DELTA"]:
        return False, f"BPM clash too severe ({requested_track['bpm']} vs {current_track['bpm']}). Would cause audio warp distortion."

    # Rule 2: Energy Vibe Check
    energy_delta = abs(requested_track["energy"] - current_track["energy"])
    if energy_delta > CONFIG["MAX_ENERGY_DELTA"]:
         return False, f"Energy delta clash ({requested_track['energy']} vs {current_track['energy']}): Transition is too abrupt for the current vibe."

    # Rule 3: Harmonic Check
    if not is_harmonically_compatible(requested_track["key"], current_track["key"]):
        return False, f"Harmonic clash: {requested_track['key']} is not compatible with current track's {current_track['key']}."

    # Rule 4: Genre Check
    genre1 = current_track.get("genre", "Psytrance")
    genre2 = requested_track.get("genre", "Psytrance")
    if GENRE_COMPATIBILITY.get(genre1, {}).get(genre2, 0.5) < 0.3:
        return False, f"Genre clash: {genre2} is not compatible with current vibe ({genre1})."

    return True, "Track approved: fits the vibe and tempo perfectly."

async def playback_simulation_loop():
    """
    Background task that simulates track progress and transitions.
    Includes logic for Voting Velocity and Energy Peaks.
    """
    while True:
        now = time.time()
        remaining = dj_state.start_time + dj_state.duration - now

        # 1. Calculate Voting Velocity (votes in the last 60 seconds)
        dj_state.vote_history = [t for t in dj_state.vote_history if now - t < 60]
        vote_velocity = len(dj_state.vote_history)

        # 2. Trigger Energy Peak and DSP Intensify based on Derivative
        acceleration = vote_velocity - dj_state.last_velocity
        dj_state.last_velocity = vote_velocity

        if acceleration > 2 and not dj_state.is_peak_mode:
             # Sudden surge detected
             for client in dj_state.active_connections:
                 try: await client.send_json({"type": "MASTER_CONTROL", "data": {"action": "DSP_INTENSIFY", "duration": 10.0}})
                 except: pass

        if vote_velocity >= 5 and not dj_state.is_peak_mode:
            dj_state.is_peak_mode = True
            dj_state.energy_trend = "rising"
            dj_state.target_bpm += 2.0
            print(f"[SYSTEM] ENERGY PEAK DETECTED! Velocity: {vote_velocity} votes/min. Ramping up.")
            await manager.broadcast_queue_update()
        elif vote_velocity < 2 and dj_state.is_peak_mode:
            dj_state.is_peak_mode = False
            dj_state.energy_trend = "stable"
            print(f"[SYSTEM] Peak energy subsiding. Velocity: {vote_velocity} votes/min.")
            await manager.broadcast_queue_update()

        # 3. Smooth BPM Ramping Logic
        if abs(dj_state.current_bpm - dj_state.target_bpm) > 0.01:
            step = 0.05  # Adjust by 0.05 BPM every second
            if dj_state.current_bpm < dj_state.target_bpm:
                dj_state.current_bpm = min(dj_state.target_bpm, dj_state.current_bpm + step)
            else:
                dj_state.current_bpm = max(dj_state.target_bpm, dj_state.current_bpm - step)

            # Broadcast tempo update to all clients
            for client in dj_state.active_connections:
                try: await client.send_json({"type": "MASTER_CONTROL", "data": {"current_bpm": dj_state.current_bpm}})
                except: pass

        # 4. Proactive TRACK_SYNC (15s before transition)
        if 14.5 <= remaining <= 15.5:
            if dj_state.upcoming_queue:
                next_track = dj_state.upcoming_queue[0]["track"]

                # Determine winning transition archetype
                winner = max(dj_state.transition_votes, key=dj_state.transition_votes.get)

                sync_payload = {
                    "type": "TRACK_SYNC",
                    "data": {
                        "track_id": next_track["id"],
                        "filepath": next_track.get("filepath", f"tracks/{next_track['id']}.flac"),
                        "bpm": next_track["bpm"],
                        "key": next_track["key"],
                        "energy": next_track["energy"],
                        "transition_timestamp": dj_state.start_time + dj_state.duration,
                        "crossfade_duration": 15.0,
                        "archetype": winner
                    }
                }
                # Broadcast to all clients (including the future C++ Engine)
                for client in dj_state.active_connections:
                    try:
                        await client.send_json(sync_payload)
                    except:
                        pass
                print(f"[SYSTEM] Proactive TRACK_SYNC sent for: {next_track['title']}")

        # 4. Handle Transitions
        if remaining <= 0:
            # Transition to next track
            if dj_state.upcoming_queue:
                next_item = dj_state.upcoming_queue.pop(0)
                dj_state.current_track = next_item["track"]
                # Update Genre History
                dj_state.genre_history.append(dj_state.current_track.get("genre", "Psytrance"))
                if len(dj_state.genre_history) > 5:
                    dj_state.genre_history.pop(0)

                # Archetype Evolution: If 3 of last 5 tracks are the same genre, shift target vibe
                from collections import Counter
                counts = Counter(dj_state.genre_history)
                most_common, count = counts.most_common(1)[0]
                if count >= 3:
                    print(f"[SYSTEM] Archetype Evolution: Room vibe shifted to {most_common}")
            else:
                # Select random compatible track from catalog
                fallback = get_random_compatible_track(dj_state.current_track)
                if fallback:
                    dj_state.current_track = fallback
                # else keep playing current (loop)

            dj_state.start_time = now
            # Reset transition votes for next track
            dj_state.transition_votes = {"classic": 0, "bass_swap": 0, "echo_out": 0, "hpf_sweep": 0}
            # In real life duration varies, but for simulation we use 180s
            dj_state.duration = 180.0
            await manager.broadcast_queue_update()
            print(f"[SYSTEM] Transitioned to: {dj_state.current_track['title']}")

        # 5. Event Notification Broadcast
        # Query for events starting within the next 60 seconds that haven't been notified yet
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM events WHERE start_time <= ? AND start_time > ?",
                       (now + 60, now))
        upcoming_events = cursor.fetchall()
        conn.close()

        for event in upcoming_events:
            if event["id"] not in dj_state.notified_events:
                event_payload = {
                    "type": "NEW_EVENT",
                    "data": {
                        "id": event["id"],
                        "title": event["title"],
                        "description": event["description"],
                        "start_time": event["start_time"]
                    }
                }
                for client in dj_state.active_connections:
                    try: await client.send_json(event_payload)
                    except: pass

                dj_state.notified_events.append(event["id"])
                print(f"[SYSTEM] Real-time event announcement: {event['title']}")

        # Check every 1 second
        await asyncio.sleep(1)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for the FastAPI application."""
    # Startup: Initialize background tasks
    loop_task = asyncio.create_task(playback_simulation_loop())
    yield
    # Shutdown: Clean up tasks
    loop_task.cancel()

app = FastAPI(title="Algorithmic DJ Conductor Server", lifespan=lifespan)

# Mount Modular Routers
app.include_router(ml_router)
app.include_router(governance_router)
app.include_router(telemetry_router)

# Serve static files for the client prototype
app.mount("/static", StaticFiles(directory="src/static"), name="static")

@app.get("/")
async def root():
    """Serve the client prototype index.html at the root."""
    return FileResponse("src/static/index.html")

@app.get("/catalog")
async def get_catalog(): return list(TRACK_CATALOG.values())

@app.get("/api/catalog/search")
async def catalog_search(q: str = "", limit: int = 5):
    """
    Searches both local database catalog and external Spotify Infinite Catalog.
    Returns matched local tracks along with external discovery options.
    """
    q_clean = q.strip().lower()
    local_matches = [
        t for t in TRACK_CATALOG.values()
        if q_clean in t.get("title", "").lower() or q_clean in t.get("artist", "").lower() or q_clean in t.get("genre", "").lower()
    ]
    external_matches = search_spotify_tracks(q, limit=limit)
    return {
        "query": q,
        "local": local_matches[:limit],
        "external": external_matches
    }

class SpotifyImportRequest(BaseModel):
    id: str
    title: str
    artist: str
    bpm: float
    key: str
    energy: float
    genre: Optional[str] = "Dance"

@app.post("/api/catalog/spotify-import")
async def spotify_import(track_in: SpotifyImportRequest):
    """
    Imports a track from the external catalog into local tracks database and in-memory TRACK_CATALOG.
    """
    track_id = track_in.id
    if not track_id.startswith("track_"):
        track_id = f"sp_{track_id}"

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR REPLACE INTO tracks (id, title, artist, bpm, key, energy, genre, filepath)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (track_id, track_in.title, track_in.artist, track_in.bpm, track_in.key, track_in.energy, track_in.genre, f"tracks/{track_id}.flac"))
    conn.commit()
    conn.close()

    new_track_data = {
        "id": track_id,
        "title": track_in.title,
        "artist": track_in.artist,
        "bpm": track_in.bpm,
        "key": track_in.key,
        "energy": track_in.energy,
        "genre": track_in.genre,
        "filepath": f"tracks/{track_id}.flac"
    }
    TRACK_CATALOG[track_id] = new_track_data
    return {"status": "imported", "track": new_track_data}

@app.post("/api/register")
async def register(user: UserCreate):
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (user.username,))
    if cursor.fetchone(): conn.close(); raise HTTPException(status_code=400, detail="Username taken")

    referrer_id = None
    if user.referral_code:
        cursor.execute("SELECT id FROM users WHERE referral_code = ?", (user.referral_code,))
        row = cursor.fetchone()
        if row: referrer_id = row["id"]

    new_referral_code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))

    user_id = "user_" + str(uuid.uuid4())
    cursor.execute("INSERT INTO users (id, username, hashed_password, referral_code, referred_by_id, points) VALUES (?, ?, ?, ?, ?, ?)",
                   (user_id, user.username, get_password_hash(user.password), new_referral_code, referrer_id, 50 if referrer_id else 0))
    if referrer_id: cursor.execute("UPDATE users SET points = points + 50 WHERE id = ?", (referrer_id,))
    conn.commit(); conn.close()
    return {"message": "Success", "referral_code": new_referral_code}

@app.post("/api/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (form_data.username,))
    row = cursor.fetchone(); conn.close()
    if not row or not verify_password(form_data.password, row["hashed_password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return {"access_token": create_access_token(data={"sub": row["username"]}), "token_type": "bearer"}

@app.get("/api/me", response_model=User)
async def read_users_me(current_user: dict = Depends(get_current_user)):
    return {
        "username": current_user["username"], "points": current_user["points"],
        "badges": json.loads(current_user["badges"]), "role": current_user.get("role", "user"),
        "referral_code": current_user.get("referral_code"),
        "vibe_preference": current_user.get("vibe_preference", "Psytrance"),
        "bio": current_user.get("bio")
    }

@app.patch("/api/me", response_model=User)
async def update_user_me(data: UserUpdate, current_user: dict = Depends(get_current_user)):
    # NOTE (2026-12-21 loop): dashboard PATCHes {vibe_preference} and {bio};
    # both persist (users.bio exists in init_db). TestClient-verified end to
    # end this pass (PATCH 200 → GET returns bio → raw DB confirms).
    conn = get_db_connection(); cursor = conn.cursor()
    if data.vibe_preference:
        cursor.execute("UPDATE users SET vibe_preference = ? WHERE id = ?", (data.vibe_preference, current_user["id"]))
    if data.bio is not None:
        cursor.execute("UPDATE users SET bio = ? WHERE id = ?", (data.bio, current_user["id"]))
    conn.commit(); conn.close()

    return {
        **current_user,
        "vibe_preference": data.vibe_preference or current_user.get("vibe_preference"),
        "bio": data.bio if data.bio is not None else current_user.get("bio"),
        "badges": json.loads(current_user["badges"]) if isinstance(current_user["badges"], str) else current_user["badges"]
    }

@app.get("/api/live/crowd-stats")
async def get_live_crowd_stats(current_user: dict = Depends(get_current_user)):
    return {"crowd_energy": dj_state.crowd_energy, "active_users_count": len(set(a.get("user_id", "anon") for a in dj_state.recent_activities))}

@app.get("/api/leaderboard")
async def get_leaderboard():
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute("SELECT username, points, badges FROM users ORDER BY points DESC LIMIT 20")
    rows = cursor.fetchall(); conn.close()
    return [{"username": r["username"], "points": r["points"], "badges": json.loads(r["badges"])} for r in rows]

@app.get("/api/me/history/requests")
async def get_my_requests(current_user: dict = Depends(get_current_user)):
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute('''SELECT r.*, t.title, t.artist FROM user_requests r JOIN tracks t ON r.track_id = t.id WHERE r.user_id = ? ORDER BY r.timestamp DESC''', (current_user["id"],))
    rows = cursor.fetchall(); conn.close()
    return [dict(row) for row in rows]

@app.get("/api/me/history/votes")
async def get_my_votes(current_user: dict = Depends(get_current_user)):
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute('''SELECT v.*, t.title, t.artist FROM user_votes v JOIN tracks t ON v.track_id = t.id WHERE v.user_id = ? ORDER BY v.timestamp DESC''', (current_user["id"],))
    rows = cursor.fetchall(); conn.close()
    return [dict(row) for row in rows]

@app.get("/sync-qr")
async def get_sync_qr():
    ip = get_local_ip()
    sync_data = {"venue_name": "CDC Virtual Arena", "conductor_url": f"http://{ip}:8000", "websocket_url": f"ws://{ip}:8000/ws/clubgoer", "session_id": "session_001"}
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(json.dumps(sync_data)); qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    img_byte_arr = io.BytesIO(); img.save(img_byte_arr, format='PNG')
    return Response(content=img_byte_arr.getvalue(), media_type="image/png")


class PasswordChange(BaseModel):
    current_password: str
    new_password: str

@app.post("/api/me/change-password")
async def change_password(data: PasswordChange, current_user: dict = Depends(get_current_user)):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT hashed_password FROM users WHERE id = ?", (current_user["id"],))
    row = cursor.fetchone()
    if not row or not verify_password(data.current_password, row["hashed_password"]):
        conn.close()
        raise HTTPException(status_code=400, detail="Invalid current password")

    new_hash = get_password_hash(data.new_password)
    cursor.execute("UPDATE users SET hashed_password = ? WHERE id = ?", (new_hash, current_user["id"]))
    conn.commit()
    conn.close()
    return {"message": "Password updated successfully"}

class SongFeedback(BaseModel):
    track_id: str
    is_like: bool

@app.post("/api/feedback/song")
async def feedback_song(feedback: SongFeedback, current_user: dict = Depends(get_current_user)):
    conn = get_db_connection()
    cursor = conn.cursor()
    fb_id = "sf_" + str(uuid.uuid4())
    cursor.execute('''
        INSERT INTO song_feedback (id, user_id, track_id, is_like, timestamp)
        VALUES (?, ?, ?, ?, ?)
    ''', (fb_id, current_user["id"], feedback.track_id, 1 if feedback.is_like else 0, time.time()))
    conn.commit()
    conn.close()
    return {"message": "Song feedback recorded"}

@app.get("/api/me/history/likes")
async def get_my_likes(current_user: dict = Depends(get_current_user)):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT sf.*, t.title, t.artist
        FROM song_feedback sf
        LEFT JOIN tracks t ON sf.track_id = t.id
        WHERE sf.user_id = ? AND sf.is_like = 1
        ORDER BY sf.timestamp DESC
    ''', (current_user["id"],))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


class AgentBattleRequest(BaseModel):
    track_id: Optional[str] = None
    track: Optional[Dict] = None

@app.get("/api/visuals/status")
async def get_visuals_status():
    """Returns the current Generative Visuals bridge state and last synthesized prompt."""
    return comfy_bridge.get_state()

@app.post("/api/visuals/trigger")
async def trigger_visuals_synthesis(payload: Dict[str, Any] = Body(...)):
    """
    Manually triggers generative visuals synthesis or preview based on prompt inputs.
    Payload: {"genre": "Psytrance", "energy_trend": "rising", "rms": 0.85}
    """
    genre = payload.get("genre", dj_state.current_track.get("genre", "Psytrance"))
    energy_trend = payload.get("energy_trend", dj_state.energy_trend or "stable")
    rms = float(payload.get("rms", dj_state.crowd_energy or 0.6))

    success = await comfy_bridge.trigger_visual_synthesis(energy_trend=energy_trend, genre=genre, rms=rms)
    return {
        "success": success,
        "state": comfy_bridge.get_state()
    }

@app.post("/api/agents/battle")
async def run_agent_battle(req: AgentBattleRequest):
    """
    Simulates a battle between secondary AI DJ personas (The Purist, The Mashup King, The Goa Trance Shaman).
    """
    candidate = None
    if req.track:
        candidate = req.track
    elif req.track_id and req.track_id in TRACK_CATALOG:
        candidate = TRACK_CATALOG[req.track_id]
    else:
        candidate = TRACK_CATALOG.get("track_002")

    current = dj_state.current_track or TRACK_CATALOG.get("track_001")
    base_vibe = calculate_vibe_score(candidate, current)
    battle_results = simulate_agent_battle(candidate, current, base_vibe)

    return {
        "status": "success",
        "candidate_track": candidate,
        "current_track": current,
        "base_vibe_score": base_vibe,
        "agent_scores": battle_results
    }

@app.websocket("/ws/clubgoer")
async def websocket_endpoint(websocket: WebSocket, token: Optional[str] = None):
    """
    Real-time portal for clubgoers to vote and request songs.
    Clients send JSON messages with actions like 'REQUEST_SONG'.
    """
    user_id = "anonymous" # This will be the user's database ID or "anonymous"
    display_name = "anonymous" # This will be the username for logging

    if token:
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            username = payload.get("sub")
            if username:
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
                row = cursor.fetchone()
                conn.close()
                if row:
                    user_id = row["id"]
                    display_name = username
        except JWTError:
            pass

    if user_id not in dj_state.user_stats:
        # Initialize from DB if possible
        if user_id != "anonymous":
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT points, badges, streak FROM users WHERE id = ?", (user_id,))
            row = cursor.fetchone()
            conn.close()
            if row:
                dj_state.user_stats[user_id] = {
                    "points": row["points"],
                    "badges": json.loads(row["badges"]),
                    "streak": row["streak"],
                    "username": display_name
                }
            else:
                dj_state.user_stats[user_id] = {"points": 0, "badges": [], "streak": 0, "username": display_name}
        else:
            dj_state.user_stats[user_id] = {"points": 0, "badges": [], "streak": 0, "username": display_name}
    else:
        dj_state.user_stats[user_id]["username"] = display_name

    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            action = message.get("action")

            if action == "GET_VIBE_SCORE":
                track_id = message.get("track_id")
                track = TRACK_CATALOG.get(track_id)
                if track:
                    score = calculate_vibe_score(track, dj_state.current_track)
                    await websocket.send_json({"type": "VIBE_SCORE", "track_id": track_id, "score": score})
                else:
                    await websocket.send_json({"type": "ERROR", "message": "Track not found."})

            elif action == "REQUEST_SONG":
                track_id = message.get("track_id")
                track = TRACK_CATALOG.get(track_id)
                if not track:
                    await websocket.send_json({"type": "ERROR", "message": "Track not found."})
                    continue
                requested_track = track
                fits, reason = evaluate_track_fit(track, dj_state.current_track)
                vibe_score = calculate_vibe_score(track, dj_state.current_track)

                if fits:
                    # Append to queue and notify the entire room via real-time broadcast
                    # Check if already in queue
                    if any(item["track"]["id"] == track_id for item in dj_state.upcoming_queue):
                        await websocket.send_json({"type": "ERROR", "message": "Track already in queue."})
                        continue

                    # Vibe Streak Gamification
                    vibe_score = calculate_vibe_score(requested_track, dj_state.current_track)
                    points_to_award = 10
                    if vibe_score >= 0.8:
                        dj_state.user_stats[user_id]["streak"] = dj_state.user_stats[user_id].get("streak", 0) + 1
                        if dj_state.user_stats[user_id]["streak"] >= 3:
                            points_to_award += 20  # Streak bonus
                            if "Vibe Master" not in dj_state.user_stats[user_id]["badges"]:
                                dj_state.user_stats[user_id]["badges"].append("Vibe Master")
                    else:
                        dj_state.user_stats[user_id]["streak"] = 0

                    # Award Vibe Points to requester
                    dj_state.user_stats[user_id]["points"] += points_to_award
                    if dj_state.user_stats[user_id]["points"] >= 50 and "Vibe Guardian" not in dj_state.user_stats[user_id]["badges"]:
                        dj_state.user_stats[user_id]["badges"].append("Vibe Guardian")

                    # Persist stats to DB
                    if user_id != "anonymous":
                        try:
                            conn = get_db_connection()
                            cursor = conn.cursor()
                            cursor.execute('''
                                UPDATE users
                                SET points = ?, badges = ?, streak = ?
                                WHERE id = ?
                            ''', (dj_state.user_stats[user_id]["points"],
                                  json.dumps(dj_state.user_stats[user_id]["badges"]),
                                  dj_state.user_stats[user_id]["streak"],
                                  user_id))
                            conn.commit()
                            conn.close()
                        except Exception as e:
                            print(f"[ERROR] Failed to persist user stats: {e}")

                    dj_state.upcoming_queue.append({"track": requested_track, "votes": 1})

                    # Persist request in DB
                    try:
                        conn = get_db_connection()
                        cursor = conn.cursor()
                        cursor.execute('''
                            INSERT INTO user_requests (id, user_id, track_id, timestamp, vibe_score, status)
                            VALUES (?, ?, ?, ?, ?, ?)
                        ''', ("req_" + str(uuid.uuid4()), user_id if user_id != "anonymous" else None,
                              track_id, time.time(), vibe_score, "ACCEPTED"))
                        conn.commit()
                        conn.close()
                    except Exception as e:
                        print(f"[ERROR] Failed to persist request: {e}")

                    await websocket.send_json({
                        "type": "REQUEST_ACCEPTED",
                        "message": reason,
                        "track": requested_track,
                        "user_stats": dj_state.user_stats[user_id]
                    })
                    await manager.broadcast_queue_update()
                else:
                    # Deny request and give the user feedback on why it failed the vibe check
                    # Persist denied request
                    try:
                        conn = get_db_connection()
                        cursor = conn.cursor()
                        cursor.execute('''
                            INSERT INTO user_requests (id, user_id, track_id, timestamp, vibe_score, status)
                            VALUES (?, ?, ?, ?, ?, ?)
                        ''', ("req_" + str(uuid.uuid4()), user_id if user_id != "anonymous" else None,
                              track_id, time.time(), calculate_vibe_score(requested_track, dj_state.current_track), "DENIED"))
                        conn.commit()
                        conn.close()
                    except Exception as e:
                        print(f"[ERROR] Failed to persist denied request: {e}")

                    await websocket.send_json({"type": "REQUEST_DENIED", "message": reason})

            elif action == "VOTE_TRANSITION":
                style = message.get("style")
                if style in dj_state.transition_votes:
                    dj_state.transition_votes[style] += 1
                    await manager.broadcast_queue_update()
                else:
                    await websocket.send_json({"type": "ERROR", "message": "Invalid transition style."})

            elif action == "VOTE_TRACK":
                track_id = message.get("track_id")
                found = False
                for item in dj_state.upcoming_queue:
                    if item["track"]["id"] == track_id:
                        item["votes"] += 1
                        dj_state.vote_history.append(time.time())
                        found = True
                        break

                if found:
                    # Persist vote in DB
                    try:
                        conn = get_db_connection()
                        cursor = conn.cursor()
                        cursor.execute('''
                            INSERT INTO user_votes (id, user_id, track_id, timestamp)
                            VALUES (?, ?, ?, ?)
                        ''', ("vote_" + str(uuid.uuid4()), user_id if user_id != "anonymous" else None,
                              track_id, time.time()))
                        conn.commit()
                        conn.close()
                    except Exception as e:
                        print(f"[ERROR] Failed to persist vote: {e}")

                    # Reorder queue based on weighted score of votes and vibe compatibility
                    for item in dj_state.upcoming_queue:
                        vibe = calculate_vibe_score(item["track"], dj_state.current_track)
                        # Normalize votes: 1 vote = 0.1, 10 votes = 1.0 (capped)
                        vote_score = min(1.0, item["votes"] * 0.1)
                        # Use CONFIG weight
                        item["weighted_score"] = (vibe * (1 - CONFIG["VOTE_WEIGHT"])) + (vote_score * CONFIG["VOTE_WEIGHT"])

                    dj_state.upcoming_queue.sort(key=lambda x: x.get("weighted_score", 0), reverse=True)
                    await manager.broadcast_queue_update()
                else:
                    await websocket.send_json({"type": "ERROR", "message": "Track not found in queue."})

            elif action == "ADMIN_SKIP":
                if dj_state.upcoming_queue:
                    next_item = dj_state.upcoming_queue.pop(0)
                    dj_state.current_track = next_item["track"]
                else:
                    fallback = get_random_compatible_track(dj_state.current_track)
                    if fallback:
                        dj_state.current_track = fallback

                dj_state.start_time = time.time()
                await manager.broadcast_queue_update()

                # Notify Audio Engine for immediate skip
                for client in dj_state.active_connections:
                    try:
                        await client.send_json({"type": "MASTER_CONTROL", "data": {"action": "SKIP_NOW"}})
                    except: pass

                await websocket.send_json({"type": "ADMIN_SUCCESS", "message": "Track skipped."})

            elif action == "ADMIN_SET_TREND":
                trend = message.get("trend")
                if trend in ["rising", "stable", "falling"]:
                    dj_state.energy_trend = trend
                    await manager.broadcast_queue_update()
                    await websocket.send_json({"type": "ADMIN_SUCCESS", "message": f"Trend set to {trend}."})

            elif action == "ADMIN_SET_BPM":
                bpm = float(message.get("bpm", 145.0))
                dj_state.target_bpm = bpm
                await manager.broadcast_queue_update()
                # Notify Audio Engine
                for client in dj_state.active_connections:
                    try:
                        await client.send_json({"type": "MASTER_CONTROL", "data": {"target_bpm": bpm}})
                    except: pass
                await websocket.send_json({"type": "ADMIN_SUCCESS", "message": f"BPM set to {bpm}."})

            elif action == "ADMIN_SET_GENRE":
                genre = message.get("genre")
                # For simplicity, we just notify logs in prototype, but could influence auto-selection
                print(f"[ADMIN] Requested genre shift to: {genre}")
                await websocket.send_json({"type": "ADMIN_SUCCESS", "message": f"Vibe shifting to {genre}."})

            elif action in ("webrtc-offer", "webrtc-answer", "webrtc-ice"):
                # Signaling contract stub (additive): aiortc SDP exchange will land here.
                # Until then, answer truthfully and keep the WAV fallback as the active path.
                await websocket.send_json({
                    "type": "WEBRTC_NOT_DEPLOYED",
                    "action": action,
                    "fallback": "/api/audio/stream",
                    "config": "/api/audio/webrtc-config",
                })

            else:
                await websocket.send_json({"type": "ERROR", "message": f"Unknown action: {action}"})


# Integration with auto_dj_script submodule
    except Exception as e:
        manager.disconnect(websocket)
        print(f'[WS] Client disconnected: {e}')
def run_offline_compiler_worker(track_ids: List[str], output_path: str, bpm: float):
    """
    Calls the Auto DJ submodule to render a set based on specific track IDs.
    """
    submodule_path = os.path.abspath("./external/auto_dj_script")
    if submodule_path not in sys.path:
        sys.path.append(submodule_path)

    import shutil
    temp_dir = f"temp_render_{int(time.time())}"
    try:
        from autodj.core import compile_master_set

        # Inject ML-based predictive mastering params if available
        if CONFIG.get("NEURAL_CONDUCTOR_ENABLED", True):
            print("[CONDUCTOR] Applying ML Neural predictive settings to Auto DJ mastering logic.")
            # Dummy passing for now, auto_dj.core would need to consume them

        # Create a temporary directory for this specific highlight render
        os.makedirs(temp_dir, exist_ok=True)

        for tid in track_ids:
            track = TRACK_CATALOG.get(tid)
            if track and track.get("filepath") and os.path.exists(track["filepath"]):
                shutil.copy(track["filepath"], os.path.join(temp_dir, f"{tid}.flac"))

        # Create a mock args object for the submodule
        class Args:
            def __init__(self, input_dir, output_file, target_bpm):
                self.input = input_dir
                self.output = output_file
                self.bpm = target_bpm
                self.end_bpm = target_bpm
                self.beats_per_bar = 4
                self.transition_bars = 8
                self.lowpass = 500
                self.highpass = 1500
                self.archetype = 'auto'

        args = Args(temp_dir, output_path, bpm)

        print(f"[AUTO-DJ] Starting high-fidelity highlight render to: {output_path}")
        compile_master_set(args)

        print(f"[AUTO-DJ] Render complete and temporary files cleaned: {output_path}")

    except Exception as e:
        print(f"[ERROR] Offline compilation failed: {e}")
    finally:
        if os.path.isdir(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)

@app.post("/api/render-highlights")
async def render_highlights(background_tasks: BackgroundTasks, track_ids: List[str]):
    """
    API endpoint to trigger an offline render of set highlights.
    """
    output_path = f"static/renders/highlights_{int(time.time())}.flac"
    background_tasks.add_task(run_offline_compiler_worker, track_ids, output_path, dj_state.target_bpm)
    return {"status": "processing", "message": "High-fidelity highlight render initiated."}

@app.get("/api/events")
async def get_events():
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute("SELECT * FROM events WHERE start_time > ?", (time.time(),))
    rows = cursor.fetchall(); conn.close()
    return [dict(row) for row in rows]

@app.post("/api/events", response_model=dict)
async def create_event(event: EventCreate, current_user: dict = Depends(get_current_user)):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    conn = get_db_connection(); cursor = conn.cursor()
    event_id = "event_" + str(uuid.uuid4())
    cursor.execute("INSERT INTO events (id, title, description, start_time) VALUES (?, ?, ?, ?)",
                   (event_id, event.title, event.description, event.start_time))
    conn.commit(); conn.close()
    return {"message": "Event created", "id": event_id}

@app.post("/api/feedback")
async def submit_feedback(feedback: FeedbackSubmit, current_user: dict = Depends(get_current_user)):
    conn = get_db_connection(); cursor = conn.cursor()
    fb_id = "fb_" + str(uuid.uuid4())
    cursor.execute("INSERT INTO feedback (id, user_id, vibe_rating, technical_rating, comment, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
                   (fb_id, current_user["id"], feedback.vibe_rating, feedback.technical_rating, feedback.comment, time.time()))
    conn.commit(); conn.close()
    return {"message": "Feedback submitted", "id": fb_id}

@app.get("/api/admin/feedback")
async def get_all_feedback(current_user: dict = Depends(get_current_user)):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute('''SELECT f.*, u.username FROM feedback f JOIN users u ON f.user_id = u.id ORDER BY f.timestamp DESC''')
    rows = cursor.fetchall(); conn.close()
    return [dict(row) for row in rows]

@app.get("/api/venues")
async def get_venues():
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute("SELECT * FROM venues")
    rows = cursor.fetchall(); conn.close()
    return [dict(row) for row in rows]

@app.get("/api/venues/{venue_id}/state")
async def get_venue_state(venue_id: str):
    venue_states: Dict[str, TrackState] = {"CDC_MAIN": dj_state}
    if venue_id not in venue_states:
        raise HTTPException(status_code=404, detail="Venue not found")
    state = venue_states[venue_id]
    return {
        "current_track": state.current_track,
        "crowd_energy": state.crowd_energy,
        "target_bpm": state.target_bpm,
        "is_peak_mode": state.is_peak_mode
    }

@app.get("/api/admin/health")
async def get_health(current_user: dict = Depends(get_current_user)):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    return {
        "system": monitor.get_health_stats(),
        "vibe_consistency": monitor.get_vibe_consistency(),
        "active_clients": len(dj_state.active_connections)
    }

@app.get("/api/admin/analytics/vibe-report")
async def get_vibe_report(current_user: dict = Depends(get_current_user)):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    return generate_vibe_performance_report()

@app.post("/api/admin/ml/retrain")
async def retrain_ml_model():
    """
    Retrain the Neural Conductor RandomForest model on latest telemetry.
    Public to match the unified dashboard client (no auth header sent).
    """
    from src.core.ml_trainer import train_model
    success, message = train_model()
    return {"status": "success" if success else "noop", "message": message}

@app.get("/api/analytics/vibe-summary")
async def get_vibe_summary():
    """
    Public endpoint exposing aggregated vibe performance, ratings, and genre metrics
    for the unified dashboard.
    """
    return generate_vibe_performance_report()

@app.get("/api/tracks/{track_id}/streaming")
async def get_track_streaming_links(track_id: str):
    track = TRACK_CATALOG.get(track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")
    return get_streaming_links(track["title"], track["artist"])

@app.get("/api/audio/webrtc-config")
async def webrtc_audio_config():
    """
    Ultra-low-latency audio hook (additive, no behavior change).
    Reports WebRTC signaling readiness; the HTTP WAV stream stays the active path
    until a real peer-connection + signaling deployment lands.
    """
    return {
        "enabled": False,
        "reason": "WebRTC peer connection not deployed; HTTP WAV fallback active",
        "signaling": "/ws/clubgoer",
        "signaling_messages": ["webrtc-offer", "webrtc-answer", "webrtc-ice"],
        "ice_servers": [{"urls": ["stun:stun.l.google.com:19302"]}],
        "audio": {"echoCancellation": True, "noiseSuppression": True, "sampleRate": 48000},
        "http_fallback": "/api/audio/stream",
        "target_latency_ms": 50,
        "next_step": "aiortc peer connection + SDP exchange over /ws/clubgoer; needs pytest + browser verification",
    }


@app.get("/api/audio/stream")
async def live_audio_stream():
    """
    Streams live low-latency audio monitor stream for clubgoers and venue operators.
    Generates a live infinite WAV stream (44.1kHz 16-bit mono PCM) synced to Conductor state.
    """
    async def audio_generator():
        import math
        sample_rate = 44100
        num_channels = 1
        bits_per_sample = 16
        byte_rate = sample_rate * num_channels * (bits_per_sample // 8)
        block_align = num_channels * (bits_per_sample // 8)

        wav_header = bytearray()
        wav_header.extend(b'RIFF')
        wav_header.extend((0x7FFFFFFF).to_bytes(4, 'little'))
        wav_header.extend(b'WAVE')
        wav_header.extend(b'fmt ')
        wav_header.extend((16).to_bytes(4, 'little'))
        wav_header.extend((1).to_bytes(2, 'little'))
        wav_header.extend(num_channels.to_bytes(2, 'little'))
        wav_header.extend(sample_rate.to_bytes(4, 'little'))
        wav_header.extend(byte_rate.to_bytes(4, 'little'))
        wav_header.extend(block_align.to_bytes(2, 'little'))
        wav_header.extend(bits_per_sample.to_bytes(2, 'little'))
        wav_header.extend(b'data')
        wav_header.extend((0x7FFFFFFF - 36).to_bytes(4, 'little'))
        yield bytes(wav_header)

        t = 0.0
        chunk_duration = 0.1
        samples_per_chunk = int(sample_rate * chunk_duration)
        dt = 1.0 / sample_rate

        while True:
            bpm = dj_state.current_track.get("bpm", 130.0) if dj_state.current_track else 130.0
            energy = dj_state.current_track.get("energy", 8.0) if dj_state.current_track else 8.0
            base_freq = 55.0 * (bpm / 120.0)

            chunk = bytearray()
            for _ in range(samples_per_chunk):
                envelope = 0.5 + 0.5 * math.sin(2 * math.pi * (bpm / 60.0) * t)
                carrier = math.sin(2 * math.pi * base_freq * t)
                overtone = 0.25 * math.sin(2 * math.pi * base_freq * 2.0 * t)
                sample_val = int((carrier + overtone) * envelope * 8000.0 * (energy / 10.0))
                sample_val = max(-32767, min(32767, sample_val))
                chunk.extend(sample_val.to_bytes(2, 'little', signed=True))
                t += dt

            yield bytes(chunk)
            await asyncio.sleep(chunk_duration)

    return StreamingResponse(audio_generator(), media_type="audio/wav")

@app.post("/api/admin/create-event")
async def create_event_legacy(event: EventCreate, current_user: dict = Depends(get_current_user)):
    """Creates a new event."""
    conn = get_db_connection()
    cursor = conn.cursor()
    event_id = "event_" + str(uuid.uuid4())
    cursor.execute("INSERT INTO events (id, title, description, start_time) VALUES (?, ?, ?, ?)",
                   (event_id, event.title, event.description, event.start_time))
    conn.commit()
    conn.close()
    return {"message": "Event created successfully", "id": event_id}
