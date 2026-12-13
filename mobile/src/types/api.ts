export type LanguageCode = "en" | "hi" | "hinglish";

export type Verdict =
  | "HIGH_RISK"
  | "LOOKS_SUSPICIOUS"
  | "NO_OBVIOUS_RED_FLAGS"
  | "UNABLE_TO_DETERMINE";

export interface UserOut {
  id: string;
  email: string | null;
  is_guest: boolean;
  preferred_language: string;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in_seconds: number;
  user: UserOut;
}

export interface FindingOut {
  indicator: string;
  category: string;
  severity: "low" | "medium" | "high" | "critical";
  confidence: number;
  source: string;
  evidence_masked: string;
  explanation: string;
  explanation_key: string;
  action_key: string;
}

export interface CheckResultResponse {
  id: string;
  input_type: "text" | "url" | "image";
  status: "queued" | "processing" | "completed" | "failed";
  verdict: Verdict;
  language: LanguageCode;
  headline: string;
  explanation: string;
  findings: FindingOut[];
  next_steps: string[];
  disclaimer: string;
  checks_performed: string[];
  checks_not_performed: string[];
  processing_ms: number | null;
  created_at: string;
}

export interface CheckSummaryOut {
  id: string;
  input_type: string;
  status: string;
  verdict: string | null;
  language: string;
  headline: string | null;
  finding_count: number;
  created_at: string;
}

export interface CheckHistoryResponse {
  items: CheckSummaryOut[];
  next_cursor: string | null;
}

export interface ApiErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    request_id?: string;
  };
}
