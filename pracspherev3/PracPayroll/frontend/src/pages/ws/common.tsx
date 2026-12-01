/** Shared pieces of the company workspace screens added for companies (loans, Form 16). */
import { useQuery } from "@tanstack/react-query";
import { Select } from "antd";
import type { CSSProperties } from "react";

import { api } from "../../api/client";
import type { Employee } from "../../payroll";

export function useEmployees(status = "") {
  return useQuery({ queryKey: ["employees-of", status], queryFn: () => api<Employee[]>(`/employees${status ? `?status=${status}` : ""}`) });
}

/** Employee picker (active employees of the open company). */
export function EmployeeSelect(props: { value?: string; onChange?: (v: string) => void; allowClear?: boolean; placeholder?: string; style?: CSSProperties }) {
  const q = useEmployees();
  return (
    <Select showSearch optionFilterProp="label" loading={q.isLoading} placeholder={props.placeholder ?? "Select an employee"} allowClear={props.allowClear}
      value={props.value} onChange={props.onChange} style={props.style ?? { width: "100%" }}
      options={(q.data ?? []).filter((e) => e.status !== "exited").map((e) => ({ value: e.id, label: `${e.name} (${e.code})` }))} />
  );
}

export const muted = { color: "var(--pr-text-muted)", fontSize: 12 } as const;
