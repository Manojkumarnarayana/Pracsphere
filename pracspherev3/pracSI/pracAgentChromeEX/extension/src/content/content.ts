/**
 * Content script on the listed portals (and, in the dev build only, the local mock portal). It talks only to the
 * extension (SEC-03): it never calls the backend. The only credential it receives is a PracSIVault username +
 * password for the playbook's declared login fields, for one fill (`exec.login`, D-22). It never solves or reads captchas,
 * reads OTPs, signs with a DSC or clicks a final submit or pay control (SUITE-CONTRACTS.md section 5, executor.ts).
 */
import type { ContentMsg } from "../lib/messages";
import { check, execute, fillLogin, highlight, readFields } from "./executor";

chrome.runtime.onMessage.addListener((msg: ContentMsg, sender, reply: (r: unknown) => void) => {
  if (sender.id !== chrome.runtime.id) return false; // only our own extension pages
  switch (msg?.type) {
    case "ping":
      reply({ ok: true, component: "content", version: chrome.runtime.getManifest().version, host: location.host, origin: location.origin });
      return false;
    case "exec.step":
      void execute(document, location, msg).then(reply);
      return true;
    case "exec.login": // PracSIVault credential for the login form only (D-22); never stored, never echoed
      void fillLogin(document, location, msg).then(reply);
      return true;
    case "exec.verify":
      if (location.origin !== msg.origin) reply({ ok: false, reason: "Not on the portal page" });
      else reply(check(document, msg.step.verify, location));
      return false;
    case "exec.highlight":
      reply({ ok: location.origin === msg.origin && highlight(document, msg.step) });
      return false;
    case "page.read_fields":
      reply(location.origin === msg.origin ? readFields(document, msg.fields as never) : {});
      return false;
    default:
      return false;
  }
});
