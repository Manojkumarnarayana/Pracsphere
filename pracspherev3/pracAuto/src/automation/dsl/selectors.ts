import type { PortalName } from "./types";

export type PortalDslSelectors = {
  userID: string;
  password: string;
  tan?: string;
  captcha?: string;
  button: string;
  link: string;
  input: string;
  select: string;
  radio: string;
  checkbox: string;
  file: string;
  table: string;
  errors: string[];
  status: string[];
  modal: string;
};

export const portalDslSelectors: Record<PortalName, PortalDslSelectors> = {
  incometax: {
    userID: "#panAdhaarUserId",
    password: "#loginPasswordField",
    captcha: "[name*='captcha' i], #captcha, input[placeholder*='captcha' i]",
    button: "button, input[type='button'], input[type='submit']",
    link: "a, [role='link']",
    input: "input, textarea",
    select: "select",
    radio: "input[type='radio']",
    checkbox: "input[type='checkbox']",
    file: "input[type='file']",
    table: "table",
    errors: [".error", ".mat-error", ".alert", "[role='alert']", ".validation-error"],
    status: ["[role='status']", ".status", ".alert", "main", "body"],
    modal: "[role='dialog'], .modal, .cdk-overlay-pane"
  },
  gst: {
    userID: "#username",
    password: "#user_pass",
    captcha: "#captcha, input[name*='captcha' i], input[placeholder*='captcha' i]",
    button: "button, input[type='button'], input[type='submit'], a.btn",
    link: "a, [role='link']",
    input: "input, textarea",
    select: "select",
    radio: "input[type='radio']",
    checkbox: "input[type='checkbox']",
    file: "input[type='file']",
    table: "table",
    errors: [".err", ".error", ".alert-danger", ".validation-error", "[role='alert']"],
    status: [".status", ".alert", ".panel", "main", "body"],
    modal: ".modal, [role='dialog']"
  },
  traces: {
    userID: "input[name*='user' i], input[name*='tan' i], input[type='text']",
    password: "input[type='password']",
    tan: "input[name*='tan' i], input[id*='tan' i]",
    captcha: "input[name*='captcha' i], #captcha, input[placeholder*='captcha' i]",
    button: "button, input[type='button'], input[type='submit'], a",
    link: "a, [role='link']",
    input: "input, textarea",
    select: "select",
    radio: "input[type='radio']",
    checkbox: "input[type='checkbox']",
    file: "input[type='file']",
    table: "table",
    errors: [".error", ".alert-danger", ".validation-error", "[role='alert']"],
    status: [".status", ".alert", "main", "body"],
    modal: ".modal, [role='dialog']"
  },
  mca: {
    userID: "input[name='userName'], input#userName, input[name='username'], input[name*='user' i]",
    password: "input[name='password'], input#password, input[type='password']",
    captcha: "input[name*='captcha' i], #captcha, input[placeholder*='captcha' i]",
    button: "button, input[type='button'], input[type='submit'], a.btn",
    link: "a, [role='link']",
    input: "input, textarea",
    select: "select",
    radio: "input[type='radio']",
    checkbox: "input[type='checkbox']",
    file: "input[type='file']",
    table: "table",
    errors: [".error", ".alert-danger", ".validation-error", ".field-error", "[role='alert']"],
    status: [".status", ".alert", ".srn-status", "main", "body"],
    modal: ".modal, [role='dialog']"
  }
};

export function looksLikeSelector(value: string): boolean {
  return /^(#|\.|\[|input|select|textarea|button|a|table|form|\*)/i.test(value.trim());
}

