"use client";

import { useState } from "react";
import { Activity, Send } from "lucide-react";
import MediaUploader from "@/components/MediaUploader";
import GroundingCanvas from "@/components/GroundingCanvas";
import StreamingConsole from "@/components/StreamingConsole";
import { streamAnalysis, type GroundedBox } from "@/lib/sse_client";

export default function Page() {
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [imageUrl, setImageUrl] = useState("");
  const [audioFile, setAudioFile] = useState<File | null>(null);
  const [query, setQuery] = useState("");
  const [boxes, setBoxes] = useState<GroundedBox[]>([]);
  const [text, setText] = useState("");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  async function analyze() {
    if (!imageFile) {
      setError("Select an image first.");
      return;
    }
    setRunning(true);
    setError("");
    setBoxes([]);
    setText("");
    const formData = new FormData();
    formData.append("image", imageFile);
    formData.append("query", query);
    if (audioFile) formData.append("audio", audioFile);
    try {
      await streamAnalysis(
        formData,
        (delta) => setText((current) => current + delta),
        (box) => setBoxes((current) => [...current, box]),
        () => setRunning(false),
      );
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Analysis failed");
    } finally {
      setRunning(false);
    }
  }

  return (
    <main>
      <header>
        <div className="brand-mark"><Activity size={20} /></div>
        <div>
          <h1>FieldSight Grounding</h1>
          <p>Multimodal inspection workspace</p>
        </div>
      </header>
      <section className="workspace">
        <aside>
          <h2>Inspection input</h2>
          <MediaUploader
            onImage={(file, preview) => {
              setImageFile(file);
              setImageUrl(preview);
              setBoxes([]);
              setText("");
            }}
            onAudio={setAudioFile}
          />
          {audioFile && <div className="audio-status">Audio ready: {audioFile.name}</div>}
          <label className="query-label">
            Text intent
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Highlight cracks, leakage, severity..."
            />
          </label>
          <button className="analyze-button" onClick={analyze} disabled={running}>
            <Send size={16} />
            {running ? "Analyzing..." : "Run grounding analysis"}
          </button>
          {error && <p className="error">{error}</p>}
        </aside>
        <div className="visual-column">
          <GroundingCanvas imageUrl={imageUrl} boxes={boxes} />
        </div>
        <aside className="console-column">
          <div className="console-heading">
            <h2>Live analysis</h2>
            <span className={running ? "live active" : "live"}>{running ? "LIVE" : "READY"}</span>
          </div>
          <StreamingConsole text={text} />
          <div className="telemetry">
            <span>Entities</span><strong>{boxes.length}</strong>
            <span>Audio</span><strong>{audioFile ? "Attached" : "None"}</strong>
          </div>
        </aside>
      </section>
    </main>
  );
}
