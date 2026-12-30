import { expect, it } from "vitest";
import { eventData } from "./event-stream";
it("handles split UTF-8, CRLF, comments, multiline frames and truncated tails", async () => {
  const bytes = new TextEncoder().encode(
    ': heartbeat\r\ndata: {"text":\r\ndata: "中文"}\r\n\r\ndata: [DONE]\n\ndata: unfinished',
  );
  const stream = new ReadableStream<Uint8Array>({
    start(c) {
      for (const byte of bytes) c.enqueue(new Uint8Array([byte]));
      c.close();
    },
  });
  const frames = [];
  for await (const frame of eventData(stream)) frames.push(frame);
  expect(frames).toEqual(['{"text":\n"中文"}', "[DONE]"]);
});
