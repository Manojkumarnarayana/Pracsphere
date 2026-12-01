import { website } from "../../automation/dsl/website";

export async function mcaDir12Example(input: {
  userID: string;
  password: string;
  companyCin: string;
  din: string;
  appointmentDate: string;
  dir2File?: string;
  mbp1File?: string;
}) {
  return await website("mca")
    .login({ userID: input.userID, password: input.password })
    .manualCaptcha("Complete MCA CAPTCHA manually if shown")
    .form("DIR-12")
    .field("CIN")
    .fill(input.companyCin)
    .button("Pre-fill")
    .field("DIN")
    .fill(input.din)
    .date("Date of Appointment")
    .fill(input.appointmentDate)
    .dropdown("Designation")
    .select("Director")
    .dropdown("Category")
    .select("Promoter")
    .upload("Consent to act as director", input.dir2File)
    .upload("Interest disclosure", input.mbp1File)
    .button("Check Form")
    .readErrors()
    .manualDsc("Complete DSC signing manually")
    .manualPayment("Complete payment manually")
    .run();
}

