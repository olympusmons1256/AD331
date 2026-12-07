# AI Prompt Log and Audit Trail

## Initial prompt used

> Build a production-grade FastAPI and Next.js 14 multimodal grounding system. Accept multipart image plus optional WebM/WAV/MP3 audio or text. Resize images in Pillow, transcribe optional audio with Whisper, call a GPT-4o vision model, and stream `<box ... />` grounding tags and text as text/event-stream. Build a responsive canvas overlay and automated pytest coverage.

## Audit findings

### 1. Responsive canvas coordinate drift

**Before:** The draft mapped normalized coordinates to the full upload-card dimensions. A contained image with letterboxing could place boxes at incorrect positions.

**After:** `GroundingCanvas` reads the actual `<img>` element's bounding rectangle, positions the canvas over that rectangle, and redraws on `ResizeObserver` and window resize events.

### 2. Chunk-split box parsing

**Before:** A regex ran once on every model delta and emitted text. A tag split across network chunks could be emitted or stripped incorrectly.

**After:** `BoxParser` retains an incomplete `<box` suffix in a persistent buffer, emits completed text only after complete tags are found, and validates coordinate bounds and ymin/ymax ordering with Pydantic.

### 3. WebM audio header rejection

**Before:** A naive audio handler assumed every recording was MP4 or WAV and rejected browser-generated WebM before media validation.

**After:** `validate_audio` explicitly permits `audio/webm` and `video/webm`, forwards the original bytes to Whisper, and rejects empty or unsupported uploads.

### 4. Base64 and image memory behavior

**Before:** High-resolution images could be retained and base64-encoded without a size limit.

**After:** Pillow downscales the longest side to 2048 pixels, converts to RGB JPEG, and keeps the one encoded data URL local to the prepared image object. The input bytes are not reused after the multipart read.

### 5. SSE frame parsing

**Before:** A simple `endsWith("\n")` parser could lose a data frame split at a read boundary.

**After:** The frontend keeps an unresolved buffer and flushes only complete `\n\n` frames. It parses independent event/data lines and handles text, box, and done events separately.

## Refactoring summary

The final implementation separates upload and media processing, ASR, VLM streaming, schemas, and UI rendering. Live provider calls use async OpenAI clients; demo mode avoids credentials while preserving the streaming protocol and testable response shape.
