import { describe, expect, it } from "vitest";

import { canonicalCoursePath, courseHref, lessonHref } from "./links";

const ID = "e6d2b866-ada4-41a0-966d-f284d23af8e2";

describe("readable links", () => {
  it("builds course and content links from link names, falling back to ids", () => {
    expect(courseHref({ id: ID, slug: "pracexpenses-training-video" })).toBe("/courses/pracexpenses-training-video");
    expect(courseHref({ id: ID })).toBe(`/courses/${ID}`);
    expect(lessonHref("pracexpenses-training-video", { id: "x", slug: "pracexpenses-walkthrough-english" }))
      .toBe("/courses/pracexpenses-training-video/pracexpenses-walkthrough-english");
  });

  it("swaps an id in the address for the link name, keeping the page and its query", () => {
    const c = { slug: "pracexpenses-training-video" };
    expect(canonicalCoursePath(`/courses/${ID}`, "", c)).toBe("/courses/pracexpenses-training-video");
    expect(canonicalCoursePath(`/courses/${ID}/edit`, "?tab=settings", c)).toBe("/courses/pracexpenses-training-video/edit?tab=settings");
    expect(canonicalCoursePath("/courses/pracexpenses-training-video/edit", "", c)).toBeNull();
    expect(canonicalCoursePath("/learning", "", c)).toBeNull();
  });
});
