# Week 10: Multimodal Grounding and Streaming Inspection

This project implements a dual-stack visual grounding assistant for infrastructure damage or UI inspection. FastAPI accepts an image and optional voice recording, transcribes audio with Whisper, invokes a GPT vision model, and streams text plus bounding-box events over Server-Sent Events. Next.js renders the image and projected labels on a responsive canvas.

## Architecture

```mermaid
sequenceDiagram
    participant User
    participant Next as Next.js Client
    participant Fast as FastAPI
    participant Whisper
    participant VLM
    participant Canvas

    User->>Next: Upload image, text/voice intent
    Next->>Fast: POST multipart /api/analyze
    Fast->>Fast: Pillow resize and RGB conversion
    Fast->>Whisper: Optional WebM/WAV/MP3 transcription
    Whisper-->>Fast: Transcript
    Fast->>VLM: Base64 image + fused prompt
    VLM-->>Fast: Text + <box ... /> tag stream
    Fast-->>Next: text/event-stream text and box events
    Next->>Canvas: Parse normalized [0,1000] coordinates
    Canvas-->>User: Live text and responsive overlays
```

## Project layout

```text
week-10-multimodal-grounding-inspection-assistant/
├── backend/
│   ├── src/main.py
│   ├── src/media_processor.py
│   ├── src/multimodal_engine.py
│   ├── src/schemas.py
│   └── tests/
├── frontend/
│   ├── src/app/
│   ├── src/components/
│   ├── src/lib/sse_client.ts
│   └── tests/e2e_smoke.spec.ts
├── ai_prompt_log.md
├── docker-compose.yml
└── README.md
```

## Backend setup

Requires Python 3.11+ and `uv` (or pip).

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
cp .env.example .env
uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload
```

Set `OPENAI_API_KEY` for live Whisper and GPT-4o analysis. The service has a no-key demo mode that streams an example box.
If OpenAI authentication fails, replace the expired or invalid key in `backend/.env` and restart the backend. Do not share the key or commit the `.env` file.
Browser recordings use a supported WebM, MP4, or Ogg format and are sent to Whisper with a matching file extension.

## Frontend setup

Requires Node.js 20+ and npm or pnpm.

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open http://localhost:3000.

## Environment variables

| Location | Variable | Required | Description |
| --- | --- | --- | --- |
| Backend | `OPENAI_API_KEY` | For live analysis | OpenAI API key used by Whisper and GPT-4o |
| Backend | `OPENAI_MODEL` | No | Vision model; default `gpt-4o` |
| Backend | `PORT` | No | Backend container/startup port; default `8000` |
| Backend | `CORS_ORIGINS` | No | Comma-separated allowed Next.js origins |
| Frontend | `NEXT_PUBLIC_API_URL` | No | FastAPI origin; default `http://localhost:8000` |

## Visual grounding specification

The model emits `[ymin, xmin, ymax, xmax]` coordinates normalized to 0–1000:

- left = `xmin / 1000 * renderedImageWidth`
- top = `ymin / 1000 * renderedImageHeight`
- width = `(xmax - xmin) / 1000 * renderedImageWidth`
- height = `(ymax - ymin) / 1000 * renderedImageHeight`

The canvas is aligned to the actual rendered `<img>` element, not the surrounding card. This avoids coordinate drift from letterboxing or responsive resizing. Coordinates are parsed incrementally by a server buffer and redrawn through `ResizeObserver`.

## SSE protocol

```text
event: text
data: {"text":"Streaming explanation"}

event: box
data: {"label":"Crack","ymin":120,"xmin":45,"ymax":380,"xmax":410,"severity":"HIGH"}

event: done
data: {}
```

The browser reads the `ReadableStream` one chunk at a time and waits for the `\n\n` frame separator.

## Tests

Backend:

```bash
cd backend
pytest -v
```

Frontend smoke test:

```bash
cd frontend
npm install
npx playwright install chromium
npx playwright test
```

## Docker Compose

```bash
docker compose up --build
```

Open http://localhost:3000. Stop with `docker compose down`.

## Security and resilience notes

- Uploaded media types and image/audio presence are validated.
- Images are downsampled to at most 2048 pixels per side and converted to RGB JPEG before encoding.
- API keys remain server-side and are never sent to Next.js.
- SSE output is incremental and has no blocking image/base64 processing on the client.
- Coordinate values are constrained and ordered by Pydantic before delivery.
- The demo remains functional without external credentials.

## AI audit summary

See [ai_prompt_log.md](./ai_prompt_log.md) for the initial prompt, concrete flaws found, before/after corrections, and verification evidence.
