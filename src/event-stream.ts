/** Reads SSE data frames across arbitrary UTF-8 and network chunk boundaries. */
export async function* eventData(body: ReadableStream<Uint8Array>) {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let data: string[] = [];
  try {
    while (true) {
      const { value, done } = await reader.read();
      buffer += done
        ? decoder.decode()
        : decoder.decode(value, { stream: true });
      let end: number;
      while ((end = buffer.indexOf("\n")) !== -1) {
        const line = buffer.slice(0, end).replace(/\r$/, "");
        buffer = buffer.slice(end + 1);
        if (!line) {
          if (data.length) yield data.join("\n");
          data = [];
        } else if (line.startsWith("data:"))
          data.push(line.slice(5).replace(/^ /, ""));
      }
      if (buffer.length > 131072) throw new Error("stream_frame_too_large");
      if (done) break;
    }
    // A frame is committed only at its blank-line delimiter.
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}
