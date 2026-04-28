const BACKEND_URL =
  import.meta.env.VITE_BACKEND_URL ?? "http://localhost:8000";

type ChatHistoryEntry = {
  role: "user" | "assistant";
  content: string;
};

export async function sendMessage(
  message: string,
  history: ChatHistoryEntry[],
  onChunk: (chunk: string) => void,
) {
  const response = await fetch(`${BACKEND_URL}/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ message, history }),
  });

  if (!response.ok) {
    throw new Error(`Backend returned HTTP ${response.status}`);
  }

  if (!response.body) {
    throw new Error("Streaming response body is unavailable.");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let assembledResponse = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) {
      break;
    }

    const chunk = decoder.decode(value, { stream: true });
    if (!chunk) {
      continue;
    }

    assembledResponse += chunk;
    onChunk(chunk);
  }

  const finalChunk = decoder.decode();
  if (finalChunk) {
    assembledResponse += finalChunk;
    onChunk(finalChunk);
  }

  return assembledResponse;
}
