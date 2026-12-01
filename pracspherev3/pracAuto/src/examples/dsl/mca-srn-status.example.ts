import { website } from "../../automation/dsl/website";

export async function mcaSrnStatusExample(srn: string) {
  return await website("mca")
    .goTo("Track SRN")
    .field("SRN")
    .fill(srn)
    .button("Submit")
    .readStatus()
    .run();
}

