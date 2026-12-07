"use client";

import { useEffect, useRef, useState } from "react";
import type { GroundedBox } from "@/lib/sse_client";

type Props = { imageUrl: string; boxes: GroundedBox[] };

export default function GroundingCanvas({ imageUrl, boxes }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const imageRef = useRef<HTMLImageElement>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });

  useEffect(() => {
    const image = imageRef.current;
    if (!image) return;
    const draw = () => {
      const canvas = canvasRef.current;
      const shell = canvas?.parentElement;
      if (!canvas) return;
      const imageRect = image.getBoundingClientRect();
      const shellRect = shell?.getBoundingClientRect();
      const rect = {
        width: imageRect.width,
        height: imageRect.height,
      };
      canvas.style.left = `${shellRect ? imageRect.left - shellRect.left : 0}px`;
      canvas.style.top = `${shellRect ? imageRect.top - shellRect.top : 0}px`;
      canvas.style.width = `${rect.width}px`;
      canvas.style.height = `${rect.height}px`;
      const dpr = window.devicePixelRatio || 1;
      canvas.width = Math.round(rect.width * dpr);
      canvas.height = Math.round(rect.height * dpr);
      setSize({ width: rect.width, height: rect.height });
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, rect.width, rect.height);
      for (const box of boxes) {
        const x = (box.xmin / 1000) * rect.width;
        const y = (box.ymin / 1000) * rect.height;
        const w = ((box.xmax - box.xmin) / 1000) * rect.width;
        const h = ((box.ymax - box.ymin) / 1000) * rect.height;
        const colors = { LOW: "#22c55e", MED: "#f59e0b", HIGH: "#ef4444" };
        ctx.strokeStyle = colors[box.severity] ?? colors.MED;
        ctx.lineWidth = 3;
        ctx.strokeRect(x, y, w, h);
        ctx.fillStyle = colors[box.severity] ?? colors.MED;
        ctx.font = "600 12px ui-sans-serif";
        const label = `${box.label} · ${box.severity}`;
        const textWidth = ctx.measureText(label).width + 12;
        ctx.fillRect(x, Math.max(0, y - 24), textWidth, 24);
        ctx.fillStyle = "#ffffff";
        ctx.fillText(label, x + 6, Math.max(12, y - 8));
      }
    };
    draw();
    const observer = new ResizeObserver(draw);
    if (image) observer.observe(image);
    window.addEventListener("resize", draw);
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", draw);
    };
  }, [boxes, imageUrl, size.width]);

  return (
    <div className="canvas-shell">
      {imageUrl ? (
        <>
          <img ref={imageRef} src={imageUrl} alt="Uploaded ground truth" />
          <canvas ref={canvasRef} />
        </>
      ) : (
        <div className="empty-canvas">Upload an image to begin</div>
      )}
    </div>
  );
}
