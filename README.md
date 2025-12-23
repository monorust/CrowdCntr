# CrowdCntr

An interactive presentation platform that provides real-time audience feedback and AI-powered insights to presenters. Built with Next.js, FastAPI, Socket.IO, Redis, and Ollama for local AI processing.

## Features

### For Presenters
- Real-time reaction tracking (Speed Up, Slow Down, Show Code, I'm Lost)
- Live reaction trend visualization with time-series charts
- AI-powered pacing alerts based on audience feedback
- Top questions clustering using AI
- Audience emotion analysis (Interested, Confused, Frustrated, Excited)
- Session management with unique codes and secure presenter tokens

### For Audience
- Quick reaction buttons for instant feedback
- Question submission with rate limiting
- Clean, responsive interface
- Real-time synchronization with presenter view

## Architecture

### Frontend (Next.js + TypeScript)
- Server-side rendering with Next.js 16
- Real-time communication via Socket.IO client
- Tailwind CSS for styling with custom design system
- Radix UI components for accessible dialogs and interactions
- Recharts for data visualization

### Backend (FastAPI + Python)
- WebSocket support through Socket.IO
- Redis for session management and time-series data
- Ollama integration for local AI processing
- Three specialized AI agents:
  - PacerAgent: Analyzes reactions and provides pacing suggestions
  - QuestionAgent: Clusters questions into common themes
  - EmotionAgent: Analyzes audience emotions from questions

### Infrastructure
- Docker Compose for orchestration
- Redis for fast in-memory data storage
- Ollama for local LLM inference (phi3:mini model)

## Prerequisites

- Docker and Docker Compose
- 3GB+ RAM available for Ollama

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/MohamedAli-BenLtaief/CrowdCntr.git
cd CrowdCntr
```

### 2. Configure environment variables

Backend (.env already configured):
```
REDIS_URL=redis://redis:6379
OLLAMA_URL=http://ollama:11434
OLLAMA_MODEL=phi3:mini
HOST=0.0.0.0
PORT=8000
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

### 3. Start all services

```bash
docker-compose up -d
```

This will start:
- Redis on port 6379
- Ollama on port 11434 (downloads phi3:mini model on first run)
- Backend API on port 8000
- Frontend on port 3000

Note: First startup may take several minutes as Ollama downloads the AI model (~2.3 GB).

The application will be available at http://localhost:3000

## Usage

### Creating a Session

1. Navigate to http://localhost:3000
2. Enter a session name and click "Create"
3. You'll be redirected to the presenter view with a unique session code
4. Share the session code with your audience

### Joining as Audience

1. Navigate to http://localhost:3000
2. Enter the session code and click "Join"
3. Use reaction buttons to provide feedback
4. Submit questions for the presenter

### Presenter Dashboard

The presenter view displays:
- Reaction counts in real-time
- Reaction trend chart (last 8 data points)
- AI-generated pacing alerts (updated every 60 seconds)
- Top 3 clustered questions (updated every 120 seconds)
- Audience emotion breakdown with AI analysis

### Ending a Session

Click "End Session" in the presenter view. All participants will be disconnected and session data will be cleared.

## Configuration

### Adjusting AI Model

Edit `docker-compose.yml` to change the Ollama model:

```yaml
environment:
  - OLLAMA_MODEL=phi3:mini  # Change to another model
```