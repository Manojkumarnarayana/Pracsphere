import type { AutomationActionType } from "../../automation/registry/actionTypes";
import type { PortalKey } from "../../shared/types/portal";

const ACTIONS_BY_PORTAL: Record<PortalKey, { value: AutomationActionType; label: string }[]> = {
  gst: [{ value: "login-gst", label: "Login" }],
  incometax: [{ value: "login-incometax", label: "Login" }],
  traces: [{ value: "login-traces", label: "Login" }],
  mca: [
    { value: "login-mca", label: "Login" },
    { value: "fill-dir-12-appointment", label: "DIR-12 Appointment" },
    { value: "fill-inc-22", label: "INC-22" },
    { value: "fill-inc-24", label: "INC-24" },
    { value: "check-srn-status", label: "Check SRN Status" }
  ]
};

export function actionsForPortal(portal: PortalKey) {
  return ACTIONS_BY_PORTAL[portal];
}

export function ActionSelector({
  portal,
  value,
  onChange
}: {
  portal: PortalKey;
  value: AutomationActionType;
  onChange: (action: AutomationActionType) => void;
}) {
  return (
    <label className="field">
      <span>Action</span>
      <select value={value} onChange={event => onChange(event.target.value as AutomationActionType)}>
        {actionsForPortal(portal).map(action => (
          <option key={action.value} value={action.value}>
            {action.label}
          </option>
        ))}
      </select>
    </label>
  );
}

