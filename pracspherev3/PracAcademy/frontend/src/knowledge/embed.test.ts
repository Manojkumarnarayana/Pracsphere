import { describe, expect, it } from "vitest";

import { embedUrl } from "./nodes";

describe("embedUrl", () => {
  it("turns watch links into embeds", () => {
    expect(embedUrl("https://www.youtube.com/watch?v=dQw4w9WgXcQ")).toBe("https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ");
    expect(embedUrl("https://youtu.be/dQw4w9WgXcQ")).toBe("https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ");
    expect(embedUrl("https://vimeo.com/123456789")).toBe("https://player.vimeo.com/video/123456789");
    expect(embedUrl("https://drive.google.com/file/d/abc_DEF-1/view")).toBe("https://drive.google.com/file/d/abc_DEF-1/preview");
  });
  it("refuses other hosts and plain http", () => {
    expect(embedUrl("https://example.test/v/1")).toBeNull();
    expect(embedUrl("http://youtu.be/dQw4w9WgXcQ")).toBeNull();
  });
});
