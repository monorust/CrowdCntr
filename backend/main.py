"""
CrowdCntr Backend - Main Application (Fixed for background-task Ollama usage)
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import socketio
import redis.asyncio as redis
import json
import asyncio
from datetime import datetime
import random
import string
from typing import Dict, List
from utils.agents import PacerAgent, QuestionAgent, EmotionAgent
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

# CORS
cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Socket.IO
sio = socketio.AsyncServer(async_mode='asgi', cors_allowed_origins='*')
socket_app = socketio.ASGIApp(sio, app)

# Redis client (will be set on startup)
redis_client = None

# ──────────────────────────────────────────────────────────────
# Lazy-loaded agents
# ──────────────────────────────────────────────────────────────
_pacer_agent: PacerAgent | None = None
_question_agent: QuestionAgent | None = None
_emotion_agent: EmotionAgent | None = None

async def get_pacer_agent() -> PacerAgent:
    global _pacer_agent
    if _pacer_agent is None:
        _pacer_agent = PacerAgent()
    return _pacer_agent

async def get_question_agent() -> QuestionAgent:
    global _question_agent
    if _question_agent is None:
        _question_agent = QuestionAgent()
    return _question_agent

async def get_emotion_agent() -> EmotionAgent:
    global _emotion_agent
    if _emotion_agent is None:
        _emotion_agent = EmotionAgent()
    return _emotion_agent

# ──────────────────────────────────────────────────────────────

# Config
QUESTION_WINDOW = 120
PACER_WINDOW = 60
REACTION_WINDOW = 20

@app.on_event("startup")
async def startup_event():
    global redis_client
    redis_url = os.getenv("REDIS_URL", "redis://redis:6379")
    redis_client = await redis.from_url(redis_url, decode_responses=True)
    print(f"Connected to Redis at {redis_url}")

    # Warm up Ollama model once at startup
    print("Warming up Ollama model...")
    try:
        await (await get_pacer_agent()).analyze([])  # triggers loading
        print("Ollama model warmed up")
    except Exception as e:
        print(f"Ollama warmup failed: {e}")

@app.on_event("shutdown")
async def shutdown_event():
    if redis_client:
        await redis_client.close()
        print("Redis connection closed")

def generate_code() -> str:
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

# ====================== REST ENDPOINTS ======================

@app.post("/api/session/create")
async def create_session(data: dict):
    import secrets
    code = generate_code()
    presenter_token = secrets.token_urlsafe(32)

    session_data = {
        "name": data["name"],
        "code": code,
        "presenter_token": presenter_token,
        "created_at": datetime.now().isoformat()
    }
    await redis_client.set(f"session:{code}", json.dumps(session_data))

    # Initialize empty structures
    await redis_client.set(f"reactions:{code}", json.dumps({"speed_up":0,"slow_down":0,"show_code":0,"lost":0}))
    await redis_client.set(f"timeseries:{code}", json.dumps([{"time":"0s","total":0}]))
    await redis_client.set(f"emotions:{code}", json.dumps({
        "interested":25,"confused":25,"frustrated":25,"excited":25,
        "summary":"Waiting for questions..."
    }))

    # Start background workers
    asyncio.create_task(process_window(code))
    asyncio.create_task(cleanup_expired_reactions(code))
    asyncio.create_task(update_pacer_alerts(code))

    return {"code": code, "presenterToken": presenter_token}

@app.get("/api/session/join/{code}")
async def join_session(code: str):
    session = await redis_client.get(f"session:{code}")
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    session_data = json.loads(session)
    return {"status": "ok", "name": session_data.get("name", "Presentation")}

@app.post("/api/session/end/{code}")
async def end_session(code: str):
    keys = [
        f"session:{code}", f"reactions:{code}", f"reactions_timed:{code}",
        f"questions:{code}", f"timeseries:{code}", f"reaction_stream:{code}",
        f"emotions:{code}"
    ]
    if await redis_client.exists(*keys):
        await redis_client.delete(*keys)
    await sio.emit("session_ended", room=f"session:{code}")
    return {"status": "ok"}

# ====================== SOCKET.IO EVENTS ======================

@sio.event
async def connect(sid, environ, auth):
    query = environ.get('QUERY_STRING', '')
    params = dict(p.split('=') for p in query.split('&') if '=' in p)
    session_code = params.get('sessionCode')
    role = params.get('role')
    presenter_token = params.get('presenterToken')

    if not session_code:
        raise ConnectionRefusedError("sessionCode required")

    if role == 'presenter':
        session = await redis_client.get(f"session:{session_code}")
        if not session:
            raise ConnectionRefusedError("Session not found")
        if json.loads(session).get("presenter_token") != presenter_token:
            raise ConnectionRefusedError("Invalid presenter token")

    await sio.enter_room(sid, f"session:{session_code}")
    if role == 'presenter':
        await sio.enter_room(sid, f"presenter:{session_code}")

        # Send current state on connect
        timestamp = datetime.now().timestamp()
        recent = await redis_client.zrangebyscore(f"reactions_timed:{session_code}", timestamp-REACTION_WINDOW, timestamp)
        counts = {"speed_up":0,"slow_down":0,"show_code":0,"lost":0}
        for r in recent:
            typ = json.loads(r)["type"]
            if typ in counts:
                counts[typ] += 1
        await sio.emit("reaction_update", counts, room=sid)

        timeseries = json.loads(await redis_client.get(f"timeseries:{session_code}") or "[]")
        await sio.emit("timeseries_update", timeseries, room=sid)

        emotions = json.loads(await redis_client.get(f"emotions:{session_code}") or '{"summary":""}')
        await sio.emit("emotion_stats", emotions, room=sid)

        await sio.emit("alert", {"message": "• Waiting for reactions..."}, room=sid)

@sio.event
async def disconnect(sid):
    pass

@sio.event
async def reaction(sid, data):
    session_code = await _get_session_code_from_sid(sid)
    if not session_code:
        return

    typ = data.get("type")
    ts = datetime.now().timestamp()
    await redis_client.zadd(f"reactions_timed:{session_code}", {json.dumps({"type":typ,"timestamp":ts}): ts})

    counts = await _get_recent_reaction_counts(session_code)
    await sio.emit("reaction_update", counts, room=f"presenter:{session_code}")

@sio.event
async def question(sid, data):
    """
    Handle incoming question from audience.
    
    Process:
    1. Store question in Redis
    2. Analyze question emotion using AI
    3. Store emotion percentages
    4. Aggregate with existing emotions
    """
    session_code = await _get_session_code_from_sid(sid)
    if not session_code:
        return

    q = data.get("text")
    
    # Store question with timestamp
    await redis_client.lpush(f"questions:{session_code}", json.dumps({
        "text": q,
        "timestamp": datetime.now().isoformat()
    }))

    # Analyze this question's emotion (AI call per question)
    emotion_agent = await get_emotion_agent()
    question_emotions = await emotion_agent.analyze_question(q)
    
    # Store individual question emotion
    await redis_client.lpush(f"question_emotions:{session_code}", json.dumps({
        "emotions": question_emotions,
        "timestamp": datetime.now().isoformat()
    }))
    
    print(f"[Question] Analyzed emotion: {question_emotions}")

# ====================== HELPERS ======================

async def _get_session_code_from_sid(sid: str) -> str | None:
    rooms = sio.rooms(sid)
    for room in rooms:
        if room.startswith('session:'):
            return room.split(':', 1)[1]
    return None

async def _get_recent_reaction_counts(session_code: str) -> dict:
    ts = datetime.now().timestamp()
    recent = await redis_client.zrangebyscore(f"reactions_timed:{session_code}", ts-REACTION_WINDOW, ts)
    counts = {"speed_up":0,"slow_down":0,"show_code":0,"lost":0}
    for r in recent:
        typ = json.loads(r)["type"]
        if typ in counts:
            counts[typ] += 1
    return counts

# ====================== BACKGROUND TASKS ======================

async def cleanup_expired_reactions(session_code: str):
    while True:
        await asyncio.sleep(1)
        if not await redis_client.exists(f"session:{session_code}"):
            break
        ts = datetime.now().timestamp()
        await redis_client.zremrangebyscore(f"reactions_timed:{session_code}", 0, ts-REACTION_WINDOW)
        counts = await _get_recent_reaction_counts(session_code)
        if int(ts) % 2 == 0:  # emit every ~2s for smoothness
            await sio.emit("reaction_update", counts, room=f"presenter:{session_code}")

async def update_pacer_alerts(session_code: str):
    interval_count = 0
    start_time = datetime.now()
    while True:
        await asyncio.sleep(20)
        interval_count += 1
        if not await redis_client.exists(f"session:{session_code}"):
            break

        ts = datetime.now().timestamp()

        # Timeseries update (every 20s)
        recent_20 = await redis_client.zrangebyscore(f"reactions_timed:{session_code}", ts-REACTION_WINDOW, ts)
        elapsed = int((datetime.now() - start_time).total_seconds())
        timeseries = json.loads(await redis_client.get(f"timeseries:{session_code}") or "[]")
        timeseries.append({"time": f"{elapsed}s", "total": len(recent_20)})
        if len(timeseries) > 8:
            timeseries = timeseries[-8:]
        await redis_client.set(f"timeseries:{session_code}", json.dumps(timeseries))
        await sio.emit("timeseries_update", timeseries, room=f"presenter:{session_code}")

        # AI pacing alert every 60s
        if interval_count % 3 == 0:
            recent_60 = await redis_client.zrangebyscore(f"reactions_timed:{session_code}", ts-PACER_WINDOW, ts)
            reactions = [json.loads(r) for r in recent_60]
            alert = await (await get_pacer_agent()).analyze(reactions)
            await sio.emit("alert", {"message": alert}, room=f"presenter:{session_code}")

async def process_window(session_code: str):
    """
    Process questions and emotions every window (60s).
    
    Process:
    1. Cluster questions into top 3 themes
    2. Aggregate emotion percentages from individual analyses
    3. Generate AI summary from aggregated emotions
    4. Emit results to presenter
    """
    while True:
        await asyncio.sleep(QUESTION_WINDOW)
        if not await redis_client.exists(f"session:{session_code}"):
            break

        # Get recent questions for clustering
        raw = await redis_client.lrange(f"questions:{session_code}", 0, -1)
        cutoff = datetime.now().timestamp() - QUESTION_WINDOW
        recent_questions = [
            json.loads(q)["text"] for q in raw
            if datetime.fromisoformat(json.loads(q)["timestamp"]).timestamp() >= cutoff
        ]

        if recent_questions:
            # Cluster questions
            question_agent = await get_question_agent()
            top = await question_agent.cluster(recent_questions)
            await sio.emit("top_questions", {"questions": top}, room=f"presenter:{session_code}")
            
            # Aggregate emotions from individual question analyses
            emotion_raw = await redis_client.lrange(f"question_emotions:{session_code}", 0, -1)
            recent_emotions = [
                json.loads(e)["emotions"] for e in emotion_raw
                if datetime.fromisoformat(json.loads(e)["timestamp"]).timestamp() >= cutoff
            ]
            
            if recent_emotions:
                # Calculate average percentages
                num_emotions = len(recent_emotions)
                aggregated = {
                    "interested": sum(e["interested"] for e in recent_emotions) // num_emotions,
                    "confused": sum(e["confused"] for e in recent_emotions) // num_emotions,
                    "frustrated": sum(e["frustrated"] for e in recent_emotions) // num_emotions,
                    "excited": sum(e["excited"] for e in recent_emotions) // num_emotions
                }
                
                # Normalize to ensure sum is 100
                total = sum(aggregated.values())
                if total > 0:
                    aggregated = {k: int((v / total) * 100) for k, v in aggregated.items()}
                    # Ensure exactly 100
                    diff = 100 - sum(aggregated.values())
                    aggregated["interested"] += diff
                
                # Generate AI summary from aggregated percentages
                emotion_agent = await get_emotion_agent()
                summary = await emotion_agent.generate_summary(aggregated)
                
                # Emit emotion stats with summary
                emotion_stats = {
                    **aggregated,
                    "summary": summary
                }
                
                print(f"[Emotions] Aggregated from {num_emotions} questions: {aggregated}")
                print(f"[Emotions] Summary: {summary}")
                
                await sio.emit("emotion_stats", emotion_stats, room=f"presenter:{session_code}")

        # Keep only recent questions
        remaining = [q for q in raw if datetime.fromisoformat(json.loads(q)["timestamp"]).timestamp() >= cutoff]
        await redis_client.delete(f"questions:{session_code}")
        if remaining:
            await redis_client.rpush(f"questions:{session_code}", *remaining)