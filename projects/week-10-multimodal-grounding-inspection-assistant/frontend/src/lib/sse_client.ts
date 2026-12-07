export type GroundedBox = {
  label: string;
  ymin: number;
  xmin: number;
  ymax: number;
  xmax: number;
  severity: "LOW" | "MED" | "HIGH";
};

export async function streamAnalysis(
  formData: FormData,
  onText: (text: string) => void,
  onBox: (box: GroundedBox) => void,
  onDone: () => void,
) {
  const baseUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  const response = await fetch(`${baseUrl}/api/analyze`, {
    method: "POST",
    body: formData,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(
      typeof body?.detail === "string" ? body.detail : `Analysis failed (${response.status})`,
    );
  }
  if (!response.body) {
    throw new Error("Analysis response has no stream");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let boundary = buffer.indexOf("\n\n");
    while (boundary >= 0) {
      const frame = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const eventLine = frame.split("\n").find((line) => line.startsWith("event: "));
      const dataLine = frame.split("\n").find((line) => line.startsWith("data: "));
      if (!eventLine || !dataLine) continue;
      const event = eventLine.slice(7);
      const data = JSON.parse(dataLine.slice(6));
      if (event === "text") onText(data.text ?? "");
      if (event === "box") onBox(data as GroundedBox);
      if (event === "error") throw new Error(data.message ?? "Analysis failed");
      if (event === "done") onDone();
      boundary = buffer.indexOf("\n\n");
    }
  }
}
