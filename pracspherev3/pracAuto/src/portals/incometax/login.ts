import { createPage } from "../../automation/core/createPage";
import { runTwoStepLoginFlow } from "../../automation/flows/TwoStepLoginFlow";
import { incomeTaxSelectors } from "./selectors";

export async function incomeTaxLogin(credentials: {
  username: string;
  password: string;
}) {
  const page = createPage();

  return await runTwoStepLoginFlow(
    page,
    {
      action: "login-incometax",
      usernameSelector: incomeTaxSelectors.usernameInput,
      passwordSelector: incomeTaxSelectors.passwordInput,
      checkboxSelector: incomeTaxSelectors.passwordCheckbox,
      step1ButtonText: incomeTaxSelectors.step1ButtonText,
      step1ButtonSelector: incomeTaxSelectors.step1ButtonSelector,
      step2ButtonText: incomeTaxSelectors.step2ButtonText,
      step2ButtonSelector: incomeTaxSelectors.step2ButtonSelector,
      invalidPasswordText: incomeTaxSelectors.invalidPasswordText,
      dualLogin: {
        titleText: incomeTaxSelectors.dualLoginTitle,
        buttonText: incomeTaxSelectors.dualLoginButtonText
      },
      successWhen: () => {
        return window.location.hash.includes("#/dashboard");
      }
    },
    credentials
  );
}
