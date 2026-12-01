export type AutomationResult<T = any> = {
  success: boolean;
  // gap1 P0-05: "not_implemented" = a placeholder that did nothing on the portal (never reported as done).
  status?: "not_implemented";
  action: string;
  message?: string;
  data?: T;
  error?: string;
  page?: PageSnapshot;
};

export type PageSnapshot = {
  url: string;
  title: string;
  textPreview?: string;
};

export type FindOptions = {
  selector?: string;
  text?: string;
  exact?: boolean;
  timeout?: number;
  interval?: number;
  requireVisible?: boolean;
  requireEnabled?: boolean;
};

export type ClickOptions = FindOptions & {
  beforeClickDelay?: number;
  afterClickDelay?: number;
  scrollIntoView?: boolean;
};

export type FillOptions = {
  clearFirst?: boolean;
  delayAfter?: number;
};

export type SmartSubmitOptions = {
  buttonSelector?: string;
  buttonText: string;
  maxRetries?: number;
  clickTimeout?: number;
  waitAfterClick?: number;
  checkInterval?: number;
  successWhen?: () => boolean | Promise<boolean>;
  errorWhen?: () => string | false | Promise<string | false>;
  processingWhen?: () => boolean | Promise<boolean>;
  onBeforeClick?: (attempt: number) => void | Promise<void>;
  onAfterClick?: (attempt: number) => void | Promise<void>;
};
