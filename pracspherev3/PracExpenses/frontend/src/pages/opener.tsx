import { createContext, useContext } from "react";

import type { Expense } from "../expenses/types";

/** Opens the expense form over any page (provided by AppLayout). */
export const OpenExpense = createContext<(e: Expense | "new", receipt?: File) => void>(() => undefined);
export const useOpenExpense = () => useContext(OpenExpense);
