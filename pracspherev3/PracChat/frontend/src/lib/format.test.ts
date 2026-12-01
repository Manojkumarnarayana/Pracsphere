import { describe, expect, it } from "vitest";

import { toMarkup } from "../components/Message";
import { plainText, tokenize } from "./format";

const RAVI = "11111111-1111-1111-1111-111111111111";
const RAVIK = "22222222-2222-2222-2222-222222222222";

describe("message text", () => {
  it("tokenizes formatting, mentions and links", () => {
    const t = tokenize(`*bold* _it_ ~st~ \`x\` <@${RAVI}> https://db2.in end`);
    expect(t.filter((x) => x.t !== "text").map((x) => x.t)).toEqual(["bold", "italic", "strike", "code", "mention", "link"]);
  });
  it("turns readable mentions into markup, longest name first", () => {
    const people = [{ id: RAVI, name: "Ravi", email: "" }, { id: RAVIK, name: "Ravi Kumar", email: "" }];
    expect(toMarkup("hi @Ravi Kumar and @Ravi, @all", people)).toBe(`hi <@${RAVIK}> and <@${RAVI}>, <@all>`);
  });
  it("renders markup back to names", () => {
    expect(plainText(`ping <@${RAVI}> <@all>`, { [RAVI]: "Ravi" })).toBe("ping @Ravi @all");
  });
});
