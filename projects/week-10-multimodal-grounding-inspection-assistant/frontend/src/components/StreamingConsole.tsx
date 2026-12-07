"use client";

import { useEffect, useRef } from "react";

export default function StreamingConsole({ text }: { text: string }) {
  const consoleRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    consoleRef.current?.scrollTo({ top: consoleRef.current.scrollHeight });
  }, [text]);
  return (
    <div ref={consoleRef} className="stream-console">
      {text ? <pre>{text}</pre> : <span className="muted">Waiting for analysis...</span>}
    </div>
  );
}
