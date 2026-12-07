"use client";

import { useEffect, useRef, useState } from "react";
import { ImagePlus, Mic, Square } from "lucide-react";

type Props = {
  onImage: (file: File, preview: string) => void;
  onAudio: (file: File | null) => void;
};

export default function MediaUploader({ onImage, onAudio }: Props) {
  const [recording, setRecording] = useState(false);
  const [error, setError] = useState("");
  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);

  async function startRecording() {
    setError("");
    onAudio(null);
    let stream: MediaStream | undefined;
    try {
      const mimeType = ["audio/webm", "audio/mp4", "audio/ogg"]
        .find((type) => MediaRecorder.isTypeSupported(type));
      if (!mimeType) throw new Error("This browser does not support a compatible recording format.");
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream, { mimeType });
      let failed = false;
      recorder.current = mediaRecorder;
      chunks.current = [];
      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size) chunks.current.push(event.data);
      };
      mediaRecorder.onerror = () => {
        failed = true;
        setRecording(false);
        setError("Recording failed. Please try again.");
      };
      mediaRecorder.onstop = () => {
        const type = mediaRecorder.mimeType.split(";")[0];
        const extension = type === "audio/mp4" ? "mp4" : type === "audio/ogg" ? "ogg" : "webm";
        const blob = new Blob(chunks.current, { type });
        if (!failed && blob.size) {
          onAudio(new File([blob], `recording.${extension}`, { type }));
        } else if (!failed) {
          setError("The recording was empty. Please try again.");
        }
        mediaRecorder.stream.getTracks().forEach((track) => track.stop());
      };
      mediaRecorder.start();
      setRecording(true);
    } catch (caught) {
      stream?.getTracks().forEach((track) => track.stop());
      setError(caught instanceof Error ? caught.message : "Could not start recording.");
    }
  }

  function stopRecording() {
    recorder.current?.stop();
    setRecording(false);
  }

  useEffect(() => () => recorder.current?.stream.getTracks().forEach((track) => track.stop()), []);

  function selectImage(file?: File) {
    if (!file) return;
    onImage(file, URL.createObjectURL(file));
  }

  return (
    <div className="grid gap-3">
      <label className="upload-drop">
        <ImagePlus size={20} />
        <span>Drop or select an image</span>
        <input
          type="file"
          accept="image/png,image/jpeg,image/webp"
          onChange={(event) => selectImage(event.target.files?.[0])}
        />
      </label>
      <button
        className={recording ? "recording" : "record-button"}
        type="button"
        onClick={recording ? stopRecording : startRecording}
      >
        {recording ? <Square size={16} /> : <Mic size={16} />}
        {recording ? "Stop recording" : "Record voice query"}
      </button>
      {error && <p className="error" role="alert">{error}</p>}
    </div>
  );
}
