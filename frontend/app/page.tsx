"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import {
  Activity,
  AlertCircle,
  ArrowRight,
  Building2,
  CheckCircle2,
  ChevronDown,
  Clock3,
  FileCheck2,
  FileText,
  FolderOpen,
  LayoutDashboard,
  LoaderCircle,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  Target,
  UploadCloud,
  Workflow,
} from "lucide-react";
const API = (
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");
const DEFAULT_TIMEOUT_MS = 30000;
// LLM analysis runs requirement batches through several providers
// sequentially, so it needs far longer than ordinary CRUD calls.
const AI_TIMEOUT_MS = 240000;
const COMPANY_STORAGE_KEY = "tenderbid-company-profile";
const NO_REQUIREMENTS: Requirement[] = [];
type Page =
  | "Dashboard"
  | "Tender Portfolio"
  | "New Tender"
  | "Requirements"
  | "Capability Match"
  | "Decision"
  | "Company Profile"
  | "System Status";
type Tender = {
  id: number;
  title: string;
  source?: string;
  file_name?: string;
  status?: string;
  requirements_count?: number;
};
type Requirement = {
  id?: number;
  category?: string;
  requirement_type?: string;
  requirement_text: string;
  mandatory: boolean;
  source_page?: number | null;
  value?: string | null;
  confidence?: number | null;
};
type CompanyForm = {
  company_name: string;
  years_of_experience: string;
  annual_turnover: string;
  domains: string;
  certifications: string;
  completed_projects: string;
};
type Company = {
  company_id: number;
  company_name: string;
  years_of_experience: number;
  annual_turnover: number;
  domains: string;
  certifications: string;
  completed_projects: string;
  demo?: boolean;
};
type UploadResult = {
  tender_id: number;
  filename: string;
  pages: number;
  chunks: number;
  requirements: number;
  status: string;
  demo?: boolean;
  note?: string;
};
// Shape returned by GET /match (rule-based).
type RuleMatch = {
  requirement_id: number;
  category?: string;
  requirement: string;
  mandatory: boolean;
  status: string;
  score: number;
  reason?: string;
};
// Shape returned by GET /ai-match (LLM, with server-side fallback).
type AiMatch = {
  requirement_id: number;
  match_status: string;
  score: number;
  reasoning: string;
  evidence: string;
  confidence: number;
  analysis_source?: string;
};
type DecisionItem = {
  requirement_id: number;
  requirement_text: string;
  mandatory: boolean;
  match_status: string;
  score: number | null;
  confidence: number | null;
  reasoning: string;
  evidence: string;
  source_page?: number | null;
  analysis_source?: string;
};
type BidDecision = {
  decision: string;
  summary?: string;
  tender_title?: string;
  reasons?: string[] | string;
  mandatory_gaps?: number;
  requirements_requiring_review?: number;
  total_requirements?: number;
  requirement_results?: DecisionItem[];
  human_review_required?: boolean;
  fallback_requirements?: number;
};
type AnalysisState = {
  tenderId: number;
  companyId: number;
  mode: "ai" | "rule";
  notice?: string;
  aiMatches?: AiMatch[];
  ruleRows?: DecisionItem[];
  raw: unknown;
};
type DecisionState = {
  tenderId: number;
  companyId: number;
  fallback: boolean;
  notice?: string;
  result: BidDecision;
};
class ApiError extends Error {
  // undefined status = network failure or timeout (no HTTP response).
  constructor(message: string, readonly status?: number) {
    super(message);
  }
}
function errorMessage(error: unknown, fallback: string) {
  return error instanceof Error ? error.message : fallback;
}
// Server errors and timeouts are worth retrying with the rule-based
// endpoint; 4xx errors (missing company, no requirements) are not.
function shouldFallBack(error: unknown) {
  return (
    error instanceof ApiError &&
    (error.status === undefined || error.status >= 500)
  );
}
function isMissingCompany(error: unknown) {
  return (
    error instanceof ApiError &&
    error.status === 400 &&
    /company profile not found/i.test(error.message)
  );
}
const EMPTY_FORM: CompanyForm = {
  company_name: "",
  years_of_experience: "",
  annual_turnover: "",
  domains: "",
  certifications: "",
  completed_projects: "",
};
function formatErrorDetail(data: unknown, status: number): string {
  if (data && typeof data === "object") {
    const { detail, error } = data as { detail?: unknown; error?: unknown };
    if (typeof detail === "string") return detail;
    // FastAPI validation errors: [{loc: [...], msg: "..."}]
    if (Array.isArray(detail)) {
      return detail
        .map((item) => {
          const entry = item as { loc?: unknown[]; msg?: string };
          const field = entry.loc?.slice(1).join(".");
          return field ? `${field}: ${entry.msg}` : entry.msg;
        })
        .filter(Boolean)
        .join("; ");
    }
    if (typeof error === "string") return error;
  }
  if (typeof data === "string" && data.trim()) return data.slice(0, 300);
  return `Request failed (${status})`;
}
async function apiRequest<T>(
  path: string,
  options?: RequestInit,
  timeoutMs = DEFAULT_TIMEOUT_MS
): Promise<T> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
  let response: Response;
  try {
    response = await fetch(`${API}${path}`, {
      ...options,
      signal: controller.signal,
    });
  } catch {
    if (controller.signal.aborted) {
      throw new ApiError(
        `The backend did not respond within ${Math.round(timeoutMs / 1000)}s.`
      );
    }
    throw new ApiError(
      `Cannot connect to ${API}. Start FastAPI and check CORS settings.`
    );
  } finally {
    window.clearTimeout(timeout);
  }
  const text = await response.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (!response.ok) {
    throw new ApiError(formatErrorDetail(data, response.status), response.status);
  }
  return data as T;
}
function rowsFromRuleMatches(matches: RuleMatch[]): DecisionItem[] {
  return matches.map((match) => ({
    requirement_id: match.requirement_id,
    requirement_text: match.requirement,
    mandatory: Boolean(match.mandatory),
    match_status: match.status,
    score: typeof match.score === "number" ? match.score : null,
    confidence: null,
    reasoning: match.reason || "",
    evidence: "",
    analysis_source: "rule_based",
  }));
}
function rowsFromAiMatches(
  matches: AiMatch[],
  requirements: Requirement[]
): DecisionItem[] {
  const byId = new Map(
    requirements.map((requirement) => [requirement.id, requirement])
  );
  return matches.map((match) => {
    const requirement = byId.get(match.requirement_id);
    return {
      requirement_id: match.requirement_id,
      requirement_text:
        requirement?.requirement_text || `Requirement #${match.requirement_id}`,
      mandatory: Boolean(requirement?.mandatory),
      match_status: match.match_status,
      score: match.score,
      confidence: match.confidence,
      reasoning: match.reasoning,
      evidence: match.evidence,
      source_page: requirement?.source_page,
      analysis_source: match.analysis_source,
    };
  });
}
// Client-side decision used only when /bid-decision is unavailable.
// It never recommends BID or NO-BID: rule-based matching is too coarse.
function decisionFromRuleRows(rows: DecisionItem[]): BidDecision {
  const mandatoryGaps = rows.filter(
    (row) => row.mandatory && row.match_status === "GAP"
  ).length;
  const notMatched = rows.filter((row) => row.match_status !== "MATCH");
  return {
    decision: "REVIEW REQUIRED",
    summary: mandatoryGaps
      ? `Rule-based matching flagged ${mandatoryGaps} possible mandatory gap(s). A reviewer must confirm them before deciding.`
      : "Rule-based matching is shown for reference only. A reviewer must confirm the requirements before deciding.",
    total_requirements: rows.length,
    mandatory_gaps: mandatoryGaps,
    requirements_requiring_review: notMatched.length,
    reasons: notMatched.map(
      (row) =>
        `Requirement ${row.requirement_id} (${prettyLabel(row.match_status)}): ${
          row.reasoning || "no supporting detail"
        }`
    ),
    requirement_results: rows,
    human_review_required: true,
  };
}
function prettyLabel(value?: string | null) {
  return (value || "Unknown")
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}
function statusClass(status?: string) {
  const value = (status || "").toLowerCase();
  if (
    value.includes("healthy") ||
    value.includes("processed") ||
    value.includes("completed") ||
    value === "bid" ||
    value === "match"
  ) {
    return "bg-emerald-50 text-emerald-700";
  }
  if (
    value.includes("pending") ||
    value.includes("processing") ||
    value.includes("review") ||
    value.includes("partial") ||
    value.includes("unknown") ||
    value.includes("checking")
  ) {
    return "bg-amber-50 text-amber-700";
  }
  if (
    value.includes("error") ||
    value.includes("failed") ||
    value.includes("disconnected") ||
    value.includes("unavailable") ||
    value.includes("no-bid") ||
    value === "gap"
  ) {
    return "bg-red-50 text-red-700";
  }
  return "bg-slate-100 text-slate-600";
}
function StatusBadge({ status }: { status?: string }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-[10px] font-bold ${statusClass(status)}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {prettyLabel(status)}
    </span>
  );
}
function Panel({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={`rounded-xl border border-slate-200 bg-white shadow-sm ${className}`}
    >
      {children}
    </section>
  );
}
function Button({
  children,
  onClick,
  disabled,
  secondary = false,
  type = "button",
}: {
  children: ReactNode;
  onClick?: () => void;
  disabled?: boolean;
  secondary?: boolean;
  type?: "button" | "submit";
}) {
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`inline-flex h-10 items-center justify-center gap-2 rounded-lg px-4 text-xs font-bold transition disabled:cursor-not-allowed disabled:opacity-50 ${
        secondary
          ? "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
          : "bg-blue-600 text-white shadow-sm hover:bg-blue-700"
      }`}
    >
      {children}
    </button>
  );
}
function PageIntro({
  eyebrow,
  title,
  subtitle,
  action,
}: {
  eyebrow: string;
  title: string;
  subtitle: string;
  action?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <div className="mb-2 text-[10px] font-extrabold tracking-[.18em] text-blue-600">
          {eyebrow}
        </div>
        <h1 className="text-3xl font-bold tracking-tight text-slate-800">
          {title}
        </h1>
        <p className="mt-2 text-xs text-slate-400">{subtitle}</p>
      </div>
      {action}
    </div>
  );
}
function Metric({
  title,
  value,
  subtitle,
  icon: Icon,
  iconClass,
}: {
  title: string;
  value: string | number;
  subtitle: string;
  icon: typeof FileText;
  iconClass: string;
}) {
  return (
    <Panel className="p-5">
      <div
        className={`mb-4 grid h-10 w-10 place-items-center rounded-lg ${iconClass}`}
      >
        <Icon size={19} />
      </div>
      <p className="text-xs font-semibold text-slate-400">{title}</p>
      <p className="mt-1 text-3xl font-extrabold tracking-tight text-slate-800">
        {value}
      </p>
      <p className="mt-1 text-[10px] text-slate-400">{subtitle}</p>
    </Panel>
  );
}
function EmptyState({
  title,
  message,
  action,
}: {
  title: string;
  message: string;
  action?: () => void;
}) {
  return (
    <div className="flex min-h-48 flex-col items-center justify-center px-5 py-10 text-center">
      <div className="mb-3 grid h-12 w-12 place-items-center rounded-xl bg-slate-100 text-slate-400">
        <FileText size={22} />
      </div>
      <h3 className="text-sm font-bold text-slate-700">{title}</h3>
      <p className="mt-2 max-w-sm text-xs leading-5 text-slate-400">
        {message}
      </p>
      {action && (
        <div className="mt-4">
          <Button onClick={action}>
            <Plus size={15} />
            New tender
          </Button>
        </div>
      )}
    </div>
  );
}
function TenderTable({
  tenders,
  onOpen,
}: {
  tenders: Tender[];
  onOpen: (tender: Tender) => void;
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[720px] text-left">
        <thead className="bg-slate-50 text-[10px] text-slate-400">
          <tr>
            {["Tender", "Source", "Status", "Requirements", "File", ""].map(
              (heading, index) => (
                <th key={index} className="px-4 py-3 font-bold">
                  {heading}
                </th>
              )
            )}
          </tr>
        </thead>
        <tbody>
          {tenders.map((tender) => (
            <tr
              key={tender.id}
              className="border-t border-slate-100 hover:bg-slate-50"
            >
              <td className="px-4 py-3">
                <button
                  onClick={() => onOpen(tender)}
                  className="flex items-center gap-3 text-left"
                >
                  <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-blue-50 text-blue-600">
                    <FileText size={18} />
                  </span>
                  <span>
                    <strong className="block max-w-64 truncate text-xs text-slate-700">
                      {tender.title}
                    </strong>
                    <small className="text-[10px] text-slate-400">
                      Tender ID #{tender.id}
                    </small>
                  </span>
                </button>
              </td>
              <td className="px-4 py-3 text-xs text-slate-500">
                {tender.source || "—"}
              </td>
              <td className="px-4 py-3">
                <StatusBadge status={tender.status} />
              </td>
              <td className="px-4 py-3 text-xs">
                {tender.requirements_count ?? 0}
              </td>
              <td className="max-w-40 truncate px-4 py-3 text-xs text-slate-500">
                {tender.file_name || "—"}
              </td>
              <td className="px-4 py-3">
                <button
                  onClick={() => onOpen(tender)}
                  aria-label={`Open ${tender.title}`}
                  className="grid h-8 w-8 place-items-center rounded-lg text-slate-400 hover:bg-blue-50 hover:text-blue-600"
                >
                  <ArrowRight size={17} />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
function TenderSelector({
  tenders,
  selectedId,
  setSelectedId,
}: {
  tenders: Tender[];
  selectedId: number | "";
  setSelectedId: (value: number | "") => void;
}) {
  return (
    <label className="relative flex h-10 max-w-sm items-center rounded-lg border border-slate-200 bg-white px-3">
      <select
        className="w-full min-w-48 appearance-none bg-transparent pr-6 text-xs outline-none"
        value={selectedId}
        onChange={(event) =>
          setSelectedId(
            event.target.value ? Number(event.target.value) : ""
          )
        }
      >
        <option value="">Select tender</option>
        {tenders.map((tender) => (
          <option key={tender.id} value={tender.id}>
            #{tender.id} — {tender.title}
          </option>
        ))}
      </select>
      <ChevronDown
        size={15}
        className="pointer-events-none absolute right-3 text-slate-400"
      />
    </label>
  );
}
function toDisplayList(value: unknown): string[] {
  if (Array.isArray(value)) {
    return value.map((item) =>
      typeof item === "string" ? item : JSON.stringify(item)
    );
  }
  if (typeof value === "string" && value.trim()) {
    return value
      .split(/\r?\n|;(?=\s*\S)/)
      .map((item) => item.trim())
      .filter(Boolean);
  }
  return [];
}
function DecisionList({
  title,
  items,
  emptyText,
}: {
  title: string;
  items: string[];
  emptyText: string;
}) {
  return (
    <div className="rounded-lg border border-slate-200 p-4">
      <h3 className="text-xs font-bold text-slate-700">{title}</h3>
      {items.length > 0 ? (
        <ul className="mt-3 list-disc space-y-2 pl-5 text-xs leading-5 text-slate-600">
          {items.map((item, index) => (
            <li key={`${title}-${index}`}>{item}</li>
          ))}
        </ul>
      ) : (
        <p className="mt-2 text-xs text-slate-400">{emptyText}</p>
      )}
    </div>
  );
}
function JsonResult({ result }: { result: unknown }) {
  return (
    <pre className="mt-5 max-h-[500px] overflow-auto whitespace-pre-wrap break-words rounded-lg bg-slate-50 p-4 text-xs leading-5 text-slate-700">
      {JSON.stringify(result, null, 2)}
    </pre>
  );
}
function FallbackNotice({ message }: { message: string }) {
  return (
    <div className="mt-5 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
      <AlertCircle size={16} className="shrink-0" />
      <span>{message}</span>
    </div>
  );
}
function formatRatio(value: number | null | undefined) {
  return typeof value === "number" ? `${Math.round(value * 100)}%` : "—";
}
function MatchTable({ rows }: { rows: DecisionItem[] }) {
  if (rows.length === 0) {
    return (
      <p className="mt-5 text-xs text-slate-400">
        No requirement results were returned.
      </p>
    );
  }
  return (
    <div className="mt-5 overflow-x-auto rounded-lg border border-slate-200">
      <table className="w-full min-w-[760px] text-left">
        <thead className="bg-slate-50 text-[10px] text-slate-400">
          <tr>
            {["Requirement", "Mandatory", "Status", "Score", "Confidence", "Reasoning", "Source"].map(
              (heading) => (
                <th key={heading} className="px-4 py-3 font-bold">
                  {heading}
                </th>
              )
            )}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={row.requirement_id}
              className="border-t border-slate-100 align-top text-xs"
            >
              <td className="max-w-xs whitespace-normal px-4 py-3 text-slate-700">
                {row.requirement_text}
              </td>
              <td className="px-4 py-3">{row.mandatory ? "Yes" : "No"}</td>
              <td className="px-4 py-3">
                <StatusBadge status={row.match_status} />
              </td>
              <td className="px-4 py-3">{formatRatio(row.score)}</td>
              <td className="px-4 py-3">{formatRatio(row.confidence)}</td>
              <td className="max-w-sm whitespace-normal px-4 py-3 text-slate-600">
                {row.reasoning || "—"}
                {row.evidence && row.evidence !== row.reasoning && (
                  <span className="mt-1 block text-[10px] text-slate-400">
                    Evidence: {row.evidence}
                  </span>
                )}
              </td>
              <td className="px-4 py-3 text-[10px] text-slate-500">
                {prettyLabel(row.analysis_source || "llm")}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export default function HomePage() {
  const [page, setPage] = useState<Page>("Tender Portfolio");
  const [tenders, setTenders] = useState<Tender[]>([]);
  const [selectedId, setSelectedId] = useState<number | "">("");
  // Requirements are tagged with their tender so a stale response
  // for a previously selected tender is never displayed.
  const [loadedRequirements, setLoadedRequirements] = useState<{
    tenderId: number;
    items: Requirement[];
  } | null>(null);
  const [company, setCompany] = useState<Company | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [backendHealthy, setBackendHealthy] = useState(false);
  const [error, setError] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [uploadResult, setUploadResult] = useState<UploadResult | null>(null);
  const [form, setForm] = useState<CompanyForm>(EMPTY_FORM);
  const [analysisState, setAnalysisState] = useState<AnalysisState | null>(null);
  const [decisionState, setDecisionState] = useState<DecisionState | null>(null);
  const refreshTenders = useCallback(async () => {
    try {
      const data = await apiRequest<{ count: number; tenders: Tender[] }>("/tenders");
      const list = data.tenders || [];
      setTenders(list);
      // Default to the newest tender, and drop a selection that no longer exists.
      setSelectedId((current) =>
        current !== "" && list.some((tender) => tender.id === current)
          ? current
          : list[0]?.id ?? ""
      );
    } catch (e) {
      setTenders([]);
      setError(errorMessage(e, "Could not load tenders from the backend."));
    } finally {
      setLoading(false);
    }
  }, []);
  const checkHealth = useCallback(async () => {
    try {
      const data = await apiRequest<{ status: string }>("/health");
      setBackendHealthy(data.status?.toLowerCase() === "healthy");
    } catch {
      setBackendHealthy(false);
    }
  }, []);
  useEffect(() => {
    // Initial sync from the API and from localStorage (unavailable during SSR).
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refreshTenders();
    void checkHealth();
    try {
      const saved = localStorage.getItem(COMPANY_STORAGE_KEY);
      if (saved) {
        const profile = JSON.parse(saved) as Company;
        setCompany(profile);
        setForm({
          company_name: profile.company_name,
          years_of_experience: String(profile.years_of_experience),
          annual_turnover: String(profile.annual_turnover),
          domains: profile.domains,
          certifications: profile.certifications,
          completed_projects: profile.completed_projects,
        });
      }
    } catch {
      // Ignore unavailable or invalid saved profile data.
    }
  }, [refreshTenders, checkHealth]);
  // Capability Match and Decision also need requirement text to label results.
  const needsRequirements =
    page === "Requirements" ||
    page === "Capability Match" ||
    page === "Decision";
  const requirementsLoaded =
    selectedId !== "" && loadedRequirements?.tenderId === selectedId;
  const requirements = requirementsLoaded
    ? loadedRequirements.items
    : NO_REQUIREMENTS;
  useEffect(() => {
    if (!needsRequirements || selectedId === "" || requirementsLoaded) return;
    let cancelled = false;
    apiRequest<{ requirements: Requirement[] }>(
      `/requirements/${selectedId}`
    )
      .then((data) => {
        if (!cancelled) {
          setLoadedRequirements({
            tenderId: selectedId,
            items: data.requirements || [],
          });
        }
      })
      .catch((e) => {
        if (!cancelled) {
          setLoadedRequirements({ tenderId: selectedId, items: [] });
          setError(errorMessage(e, "Failed to load requirements."));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [needsRequirements, selectedId, requirementsLoaded]);
  // Only show results that belong to the current tender and company.
  const analysis =
    analysisState &&
    analysisState.tenderId === selectedId &&
    analysisState.companyId === company?.company_id
      ? analysisState
      : null;
  const analysisRows = useMemo(() => {
    if (!analysis) return [];
    return analysis.mode === "ai"
      ? rowsFromAiMatches(analysis.aiMatches || [], requirements)
      : analysis.ruleRows || [];
  }, [analysis, requirements]);
  const decision =
    decisionState &&
    decisionState.tenderId === selectedId &&
    decisionState.companyId === company?.company_id
      ? decisionState
      : null;
  const decisionRows = decision?.result.requirement_results || [];
  const decisionCounts = {
    total: decision?.result.total_requirements ?? decisionRows.length,
    matched: decisionRows.filter((row) => row.match_status === "MATCH").length,
    partial: decisionRows.filter((row) => row.match_status === "PARTIAL_MATCH")
      .length,
    gaps: decisionRows.filter((row) => row.match_status === "GAP").length,
  };
  const mandatoryGapItems = decisionRows
    .filter((row) => row.mandatory && row.match_status === "GAP")
    .map((row) => `#${row.requirement_id}: ${row.requirement_text}`);
  const reviewItems = decisionRows
    .filter(
      (row) =>
        row.match_status === "REVIEW" || row.match_status === "PARTIAL_MATCH"
    )
    .map((row) => `#${row.requirement_id}: ${row.requirement_text}`);
  const evidenceItems = decisionRows
    .filter((row) => row.evidence.trim())
    .map((row) => `#${row.requirement_id}: ${row.evidence}`);
  const filteredTenders = useMemo(() => {
    return tenders.filter((tender) => {
      const query = search.trim().toLowerCase();
      const matchesSearch =
        !query ||
        `${tender.id} ${tender.title} ${tender.file_name || ""} ${tender.source || ""}`
          .toLowerCase()
          .includes(query);
      const matchesStatus =
        statusFilter === "all" ||
        (tender.status || "").toLowerCase() === statusFilter;
      return matchesSearch && matchesStatus;
    });
  }, [tenders, search, statusFilter]);
  const selectedTender = tenders.find(
    (tender) => tender.id === Number(selectedId)
  );
  const totalRequirements = tenders.reduce(
    (sum, tender) => sum + (tender.requirements_count || 0),
    0
  );
  const processedCount = tenders.filter((tender) =>
    ["processed", "completed"].includes(
      (tender.status || "").toLowerCase()
    )
  ).length;
  const pendingCount = tenders.filter((tender) =>
    ["uploaded", "processing", "pending"].includes(
      (tender.status || "").toLowerCase()
    )
  ).length;
  function openTender(tender: Tender) {
    setSelectedId(tender.id);
    setPage("Requirements");
    setError("");
  }
  function refreshWorkspace() {
    setLoading(true);
    setLoadedRequirements(null);
    void refreshTenders();
    void checkHealth();
  }
  function forgetStaleCompany() {
    setCompany(null);
    try {
      localStorage.removeItem(COMPANY_STORAGE_KEY);
    } catch {
      // Storage may be unavailable; the in-memory reset is enough.
    }
    setError(
      "The saved company profile no longer exists in the backend database. Save the company profile again."
    );
    setPage("Company Profile");
  }
  async function handleUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setUploadResult(null);
    if (!file || !file.name.toLowerCase().endsWith(".pdf")) {
      setError("Please select a valid PDF file.");
      return;
    }
    setWorking(true);
    try {
      const body = new FormData();
      body.append("file", file);
      // Upload embeds the PDF and runs LLM requirement extraction.
      const result = await apiRequest<UploadResult>(
        "/upload-tender",
        { method: "POST", body },
        AI_TIMEOUT_MS
      );
      setUploadResult(result);
      setSelectedId(result.tender_id);
      setLoadedRequirements(null);
      await refreshTenders();
    } catch (e) {
      setError(
        `PDF upload failed: ${errorMessage(e, "check the backend logs and try again.")}`
      );
    } finally {
      setWorking(false);
    }
  }
  async function handleCompanySubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setWorking(true);
    try {
      const params = new URLSearchParams({
        company_name: form.company_name,
        years_of_experience: form.years_of_experience,
        annual_turnover: form.annual_turnover,
        domains: form.domains,
        certifications: form.certifications,
        completed_projects: form.completed_projects,
      });
      const result = await apiRequest<{
        company_id: number;
        company_name: string;
      }>(`/company-profile?${params.toString()}`, { method: "POST" });
      const saved: Company = {
        company_id: result.company_id,
        company_name: result.company_name,
        years_of_experience: Number(form.years_of_experience),
        annual_turnover: Number(form.annual_turnover),
        domains: form.domains,
        certifications: form.certifications,
        completed_projects: form.completed_projects,
      };
      setCompany(saved);
      try {
        localStorage.setItem(COMPANY_STORAGE_KEY, JSON.stringify(saved));
      } catch {
        // The profile still works for this session without storage.
      }
    } catch (e) {
      setError(
        `Could not save company profile: ${errorMessage(e, "check the backend and try again.")}`
      );
    } finally {
      setWorking(false);
    }
  }
  // Returns the tender/company pair to analyze, or null after reporting why not.
  function analysisTarget() {
    if (selectedId === "") {
      setError("Select or upload a tender first.");
      return null;
    }
    if (!company) {
      setError("Create and save a company profile first.");
      setPage("Company Profile");
      return null;
    }
    return { tenderId: selectedId, companyId: company.company_id };
  }
  async function fetchRuleRows(tenderId: number, companyId: number) {
    const result = await apiRequest<{ matches: RuleMatch[] }>(
      `/match/${tenderId}/${companyId}`
    );
    return { raw: result, rows: rowsFromRuleMatches(result.matches || []) };
  }
  async function runAnalysis(ai: boolean) {
    setError("");
    const target = analysisTarget();
    if (!target) return;
    const { tenderId, companyId } = target;
    setAnalysisState(null);
    setWorking(true);
    try {
      if (!ai) {
        const { raw, rows } = await fetchRuleRows(tenderId, companyId);
        setAnalysisState({ tenderId, companyId, mode: "rule", ruleRows: rows, raw });
        return;
      }
      try {
        const result = await apiRequest<{ analysis: AiMatch[] }>(
          `/ai-match/${tenderId}/${companyId}`,
          undefined,
          AI_TIMEOUT_MS
        );
        const aiMatches = result.analysis || [];
        const fallbackCount = aiMatches.filter(
          (match) => match.analysis_source === "rule_based_fallback"
        ).length;
        setAnalysisState({
          tenderId,
          companyId,
          mode: "ai",
          aiMatches,
          raw: result,
          notice: fallbackCount
            ? `The AI providers could not analyze ${fallbackCount} of ${aiMatches.length} requirement(s); those rows use rule-based fallback results.`
            : undefined,
        });
      } catch (aiError) {
        if (!shouldFallBack(aiError)) throw aiError;
        // AI endpoint failed or timed out: fall back to rule-based matching.
        const { raw, rows } = await fetchRuleRows(tenderId, companyId);
        setAnalysisState({
          tenderId,
          companyId,
          mode: "rule",
          ruleRows: rows,
          raw,
          notice: `AI analysis was unavailable (${errorMessage(aiError, "unknown error")}). Showing rule-based matching instead.`,
        });
      }
    } catch (e) {
      if (isMissingCompany(e)) {
        forgetStaleCompany();
        return;
      }
      setError(`Analysis failed: ${errorMessage(e, "check the backend logs and try again.")}`);
    } finally {
      setWorking(false);
    }
  }
  async function runBidDecision() {
    setError("");
    const target = analysisTarget();
    if (!target) return;
    const { tenderId, companyId } = target;
    setDecisionState(null);
    setWorking(true);
    try {
      try {
        const result = await apiRequest<BidDecision>(
          `/bid-decision/${tenderId}/${companyId}`,
          undefined,
          AI_TIMEOUT_MS
        );
        setDecisionState({
          tenderId,
          companyId,
          fallback: false,
          result,
          notice: result.fallback_requirements
            ? `The AI providers could not analyze ${result.fallback_requirements} requirement(s); those use low-confidence rule-based results, so human review is required.`
            : undefined,
        });
      } catch (decisionError) {
        if (!shouldFallBack(decisionError)) throw decisionError;
        // Decision service failed or timed out: derive a provisional
        // REVIEW REQUIRED result from rule-based matching.
        const { rows } = await fetchRuleRows(tenderId, companyId);
        setDecisionState({
          tenderId,
          companyId,
          fallback: true,
          result: decisionFromRuleRows(rows),
          notice: `The AI decision service was unavailable (${errorMessage(decisionError, "unknown error")}). This provisional result is based on rule-based matching only.`,
        });
      }
    } catch (e) {
      if (isMissingCompany(e)) {
        forgetStaleCompany();
        return;
      }
      setError(`Bid decision failed: ${errorMessage(e, "check the backend logs and try again.")}`);
    } finally {
      setWorking(false);
    }
  }
  const navigation = [
    { name: "Dashboard" as Page, icon: LayoutDashboard },
    { name: "Tender Portfolio" as Page, icon: FolderOpen },
    { name: "New Tender" as Page, icon: Plus },
    { name: "Requirements" as Page, icon: FileText },
    { name: "Capability Match" as Page, icon: Target },
    { name: "Decision" as Page, icon: ShieldCheck },
    { name: "Company Profile" as Page, icon: Building2 },
    { name: "System Status" as Page, icon: Activity },
  ];
  function intro(title: string, subtitle: string) {
    return (
      <PageIntro
        eyebrow="TENDERBID AI WORKSPACE"
        title={title}
        subtitle={subtitle}
        action={
          page === "Dashboard" || page === "Tender Portfolio" ? (
            <Button onClick={() => setPage("New Tender")}>
              <Plus size={16} /> New tender
            </Button>
          ) : page === "Requirements" ||
            page === "Capability Match" ||
            page === "Decision" ? (
            <TenderSelector
              tenders={tenders}
              selectedId={selectedId}
              setSelectedId={setSelectedId}
            />
          ) : undefined
        }
      />
    );
  }
  return (
    <div className="min-h-screen bg-slate-50 text-slate-800 md:flex">
      <aside className="flex w-full flex-col bg-gradient-to-b from-[#102958] to-[#123a7b] p-4 text-white md:sticky md:top-0 md:h-screen md:w-[250px] md:shrink-0">
        <div className="flex items-center gap-3 px-2 py-4 md:pb-10">
          <div className="grid h-10 w-10 place-items-center rounded-xl bg-blue-600 shadow-lg">
            <Sparkles size={22} />
          </div>
          <div>
            <div className="text-lg font-extrabold tracking-tight">
              TenderBid <span className="text-blue-300">AI</span>
            </div>
            <div className="text-[10px] text-blue-200">
              AI-Powered Bid Intelligence
            </div>
          </div>
        </div>
        <div className="mb-3 px-3 text-[10px] font-extrabold tracking-[.18em] text-blue-200">
          WORKSPACE
        </div>
        <nav className="grid grid-cols-2 gap-1 md:flex md:flex-col">
          {navigation
            .filter((item) => item.name !== "System Status")
            .map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.name}
                  onClick={() => {
                    setPage(item.name);
                    setError("");
                  }}
                  className={`flex h-11 items-center gap-3 rounded-xl px-3 text-left text-xs font-medium transition ${
                    page === item.name
                      ? "bg-gradient-to-r from-blue-500 to-blue-600 text-white shadow-lg"
                      : "text-blue-100 hover:bg-white/10"
                  }`}
                >
                  <Icon size={18} />
                  {item.name}
                  {item.name === "New Tender" && (
                    <Plus size={15} className="ml-auto" />
                  )}
                </button>
              );
            })}
        </nav>
        <div className="mb-3 mt-6 px-3 text-[10px] font-extrabold tracking-[.18em] text-blue-200">
          SYSTEM
        </div>
        <button
          onClick={() => setPage("System Status")}
          className={`flex h-11 items-center gap-3 rounded-xl px-3 text-left text-xs ${
            page === "System Status"
              ? "bg-blue-600 text-white"
              : "text-blue-100 hover:bg-white/10"
          }`}
        >
          <Activity size={18} /> System Status
        </button>
        <div className="mt-auto hidden border-t border-white/15 px-2 pt-4 text-[10px] text-blue-100 md:block">
          <span
            className={`mr-2 inline-block h-2 w-2 rounded-full ${
              backendHealthy ? "bg-emerald-400" : "bg-red-400"
            }`}
          />
          {backendHealthy ? "Backend connected" : "Backend disconnected"}
        </div>
      </aside>
      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex min-h-[70px] flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-3 md:px-8">
          <div className="flex items-center gap-3 text-xs text-slate-400">
            Workspace <span className="text-lg">›</span>
            <strong className="text-slate-700">{page}</strong>
          </div>
          <div className="flex items-center gap-2">
            <label className="flex h-10 items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 text-slate-400">
              <Search size={16} />
              <input
                className="w-28 bg-transparent text-xs outline-none sm:w-44"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search workspace"
              />
            </label>
            <button
              title="Refresh"
              onClick={refreshWorkspace}
              className="grid h-9 w-9 place-items-center rounded-lg border border-slate-200 text-slate-500"
            >
              <RefreshCw size={15} />
            </button>
            <div className="grid h-9 w-9 place-items-center rounded-full bg-blue-100 text-xs font-bold text-blue-700">
              TB
            </div>
          </div>
        </header>
        <div className="mx-auto w-full max-w-[1600px] flex-1 px-4 py-7 md:px-8">
          {error && (
            <div className="mb-5 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
              <AlertCircle size={17} className="shrink-0" />
              <span>{error}</span>
              <button
                className="ml-auto"
                onClick={() => setError("")}
                aria-label="Dismiss error"
              >
                ×
              </button>
            </div>
          )}
          {page === "Dashboard" && (
            <>
              {intro(
                "Dashboard",
                "A live view of your tender pipeline and analysis workspace."
              )}
              <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <Metric
                  title="Total tenders"
                  value={loading ? "—" : tenders.length}
                  subtitle="Workspace records"
                  icon={FolderOpen}
                  iconClass="bg-blue-50 text-blue-600"
                />
                <Metric
                  title="Requirements found"
                  value={loading ? "—" : totalRequirements}
                  subtitle="Across listed tenders"
                  icon={FileCheck2}
                  iconClass="bg-violet-50 text-violet-600"
                />
                <Metric
                  title="Processed tenders"
                  value={loading ? "—" : processedCount}
                  subtitle="Backend status"
                  icon={CheckCircle2}
                  iconClass="bg-emerald-50 text-emerald-600"
                />
                <Metric
                  title="Awaiting processing"
                  value={loading ? "—" : pendingCount}
                  subtitle="Uploaded or pending"
                  icon={Clock3}
                  iconClass="bg-amber-50 text-amber-600"
                />
              </div>
              <div className="grid grid-cols-1 gap-4 xl:grid-cols-[1.7fr_1fr]">
                <Panel className="overflow-hidden">
                  <div className="flex items-center justify-between p-5">
                    <div>
                      <h2 className="text-sm font-bold">Recent tenders</h2>
                      <p className="mt-1 text-[11px] text-slate-400">
                        Latest documents in your workspace
                      </p>
                    </div>
                    <button
                      onClick={() => setPage("Tender Portfolio")}
                      className="text-xs font-bold text-blue-600"
                    >
                      View portfolio →
                    </button>
                  </div>
                  {tenders.length > 0 ? (
                    <TenderTable
                      tenders={tenders.slice(0, 5)}
                      onOpen={openTender}
                    />
                  ) : (
                    <EmptyState
                      title={loading ? "Loading tenders" : "No tenders found"}
                      message="Upload a tender PDF to get started."
                      action={!loading ? () => setPage("New Tender") : undefined}
                    />
                  )}
                </Panel>
                <Panel className="p-5">
                  <h2 className="text-sm font-bold">System health</h2>
                  <p className="mt-1 text-[11px] text-slate-400">
                    Current backend connection
                  </p>
                  <div className="my-5 flex items-center gap-3 border-b border-slate-100 pb-5">
                    <div
                      className={`grid h-10 w-10 place-items-center rounded-lg ${
                        backendHealthy
                          ? "bg-emerald-50 text-emerald-600"
                          : "bg-red-50 text-red-600"
                      }`}
                    >
                      {backendHealthy ? (
                        <CheckCircle2 size={20} />
                      ) : (
                        <AlertCircle size={20} />
                      )}
                    </div>
                    <div className="flex-1">
                      <strong className="text-xs">FastAPI backend</strong>
                      <p className="mt-1 text-[10px] text-slate-400">
                        {backendHealthy ? "Connected" : "Connection unavailable"}
                      </p>
                    </div>
                    <StatusBadge
                      status={backendHealthy ? "healthy" : "disconnected"}
                    />
                  </div>
                  <p className="mb-4 text-[10px] leading-5 text-slate-400">
                    Database, vector-store and decision-engine health are not
                    independently confirmed by the current API.
                  </p>
                  <Button
                    secondary
                    onClick={() => setPage("System Status")}
                  >
                    View system status <ArrowRight size={15} />
                  </Button>
                </Panel>
              </div>
            </>
          )}
          {page === "Tender Portfolio" && (
            <>
              {intro(
                "INTELLIGENCE WORKSPACE",
                "Review every tender document connected to your workspace."
              )}
              <Panel className="overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 p-4">
                  <label className="flex h-9 min-w-[220px] flex-1 items-center gap-2 rounded-lg border border-slate-200 px-3 text-slate-400 sm:max-w-sm">
                    <Search size={15} />
                    <input
                      className="w-full text-xs outline-none"
                      placeholder="Search tender sources or files"
                      value={search}
                      onChange={(event) => setSearch(event.target.value)}
                    />
                  </label>
                  <div className="flex items-center gap-2">
                    <label className="relative">
                      <select
                        className="h-9 appearance-none rounded-lg border border-slate-200 bg-white pl-3 pr-8 text-xs"
                        value={statusFilter}
                        onChange={(event) => setStatusFilter(event.target.value)}
                      >
                        <option value="all">All statuses</option>
                        <option value="processed">Processed</option>
                        <option value="processing">Processing</option>
                        <option value="uploaded">Uploaded</option>
                        <option value="failed">Failed</option>
                      </select>
                      <ChevronDown
                        size={14}
                        className="pointer-events-none absolute right-2 top-3 text-slate-400"
                      />
                    </label>
                    <button
                      title="Refresh"
                      onClick={refreshWorkspace}
                      className="grid h-9 w-9 place-items-center rounded-lg border border-slate-200 text-slate-500"
                    >
                      <RefreshCw size={15} />
                    </button>
                  </div>
                </div>
                {loading ? (
                  <div className="space-y-3 p-5">
                    {[1, 2, 3, 4].map((number) => (
                      <div
                        key={number}
                        className="h-12 animate-pulse rounded bg-slate-100"
                      />
                    ))}
                  </div>
                ) : filteredTenders.length > 0 ? (
                  <TenderTable
                    tenders={filteredTenders}
                    onOpen={openTender}
                  />
                ) : (
                  <EmptyState
                    title="No tenders found"
                    message={
                      tenders.length
                        ? "Try another search or status filter."
                        : "Upload a PDF to create your first tender."
                    }
                    action={!tenders.length ? () => setPage("New Tender") : undefined}
                  />
                )}
                <div className="flex justify-between border-t border-slate-100 px-5 py-3 text-[10px] text-slate-400">
                  <span>Showing {filteredTenders.length} of {tenders.length} tenders</span>
                  <span>FastAPI data</span>
                </div>
              </Panel>
            </>
          )}
          {page === "New Tender" && (
            <>
              {intro(
                "DOCUMENT INGESTION",
                "Upload a tender or RFP PDF to extract and organize requirements."
              )}
              <Panel className="mx-auto max-w-2xl p-6 sm:p-8">
                <div className="mb-6 text-center">
                  <UploadCloud
                    size={29}
                    className="mx-auto mb-3 text-blue-600"
                  />
                  <h2 className="text-base font-bold">Upload tender document</h2>
                  <p className="mt-2 text-xs text-slate-400">
                    FastAPI will process the PDF when the backend is available.
                  </p>
                </div>
                <form onSubmit={handleUpload}>
                  <label className="flex min-h-48 cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-blue-200 bg-blue-50/30 p-5 text-center hover:bg-blue-50/70">
                    <input
                      type="file"
                      accept=".pdf,application/pdf"
                      className="hidden"
                      onChange={(event) => {
                        setFile(event.target.files?.[0] || null);
                        setUploadResult(null);
                      }}
                    />
                    <FileText size={26} className="text-blue-500" />
                    <strong className="max-w-full break-all text-xs text-slate-700">
                      {file?.name || "Choose a PDF file"}
                    </strong>
                    <span className="text-[10px] text-slate-400">
                      {file
                        ? `${(file.size / 1024 / 1024).toFixed(2)} MB`
                        : "PDF files only"}
                    </span>
                    <span className="text-xs font-bold text-blue-600">
                      Browse files
                    </span>
                  </label>
                  <button
                    type="submit"
                    disabled={working || !file}
                    className="mt-5 flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-blue-600 text-xs font-bold text-white disabled:opacity-50"
                  >
                    {working ? (
                      <LoaderCircle size={16} className="animate-spin" />
                    ) : (
                      <UploadCloud size={16} />
                    )}
                    {working ? "Processing document…" : "Upload and analyze"}
                  </button>
                </form>
                {uploadResult && (
                  <div
                    className="mt-5 rounded-lg border border-emerald-200 bg-emerald-50 p-4"
                  >
                    <h3 className="font-bold text-emerald-800">Upload completed</h3>
                    <p className="mt-2 break-words text-xs">
                      {uploadResult.filename}
                    </p>
                    <div className="mt-3 grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
                      <div>
                        <span className="block text-slate-500">Tender ID</span>
                        <strong>{uploadResult.tender_id}</strong>
                      </div>
                      <div>
                        <span className="block text-slate-500">Pages</span>
                        <strong>{uploadResult.pages}</strong>
                      </div>
                      <div>
                        <span className="block text-slate-500">Chunks</span>
                        <strong>{uploadResult.chunks}</strong>
                      </div>
                      <div>
                        <span className="block text-slate-500">Requirements</span>
                        <strong>{uploadResult.requirements}</strong>
                      </div>
                    </div>
                    <button
                      onClick={() => setPage("Tender Portfolio")}
                      className="mt-4 text-xs font-bold text-blue-700"
                    >
                      View portfolio →
                    </button>
                  </div>
                )}
              </Panel>
            </>
          )}
          {page === "Requirements" && (
            <>
              {intro(
                "DOCUMENT INTELLIGENCE",
                "Inspect extracted criteria and source-page references."
              )}
              <Panel className="overflow-hidden">
                <div className="p-5">
                  <h2 className="text-sm font-bold">
                    {selectedTender?.title || "Tender requirements"}
                  </h2>
                  <p className="mt-1 text-[11px] text-slate-400">
                    Requirements returned by FastAPI
                  </p>
                </div>
                {selectedId === "" ? (
                  <EmptyState
                    title="Select a tender"
                    message="Upload or select a tender to see requirements."
                    action={() => setPage("New Tender")}
                  />
                ) : !requirementsLoaded ? (
                  <EmptyState
                    title="Loading requirements"
                    message="Fetching extracted requirements from the backend."
                  />
                ) : requirements.length === 0 ? (
                  <EmptyState
                    title="No requirements returned"
                    message="Check whether the requirements endpoint exists and whether the PDF has been processed."
                  />
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[650px] text-left">
                      <thead className="bg-slate-50 text-[10px] text-slate-400">
                        <tr>
                          {[
                            "Category",
                            "Requirement",
                            "Mandatory",
                            "Source page",
                            "Value",
                          ].map((heading) => (
                            <th key={heading} className="px-4 py-3">
                              {heading}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {requirements.map((requirement, index) => (
                          <tr
                            key={requirement.id ?? index}
                            className="border-t border-slate-100 text-xs"
                          >
                            <td className="px-4 py-3">
                              {prettyLabel(
                                requirement.category ||
                                  requirement.requirement_type
                              )}
                            </td>
                            <td className="max-w-md whitespace-normal px-4 py-3 text-slate-700">
                              {requirement.requirement_text}
                            </td>
                            <td className="px-4 py-3">
                              <StatusBadge
                                status={
                                  requirement.mandatory ? "mandatory" : "optional"
                                }
                              />
                            </td>
                            <td className="px-4 py-3">
                              {requirement.source_page ?? "—"}
                            </td>
                            <td className="px-4 py-3">
                              {requirement.value ?? "—"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Panel>
            </>
          )}
          {page === "Company Profile" && (
            <>
              {intro(
                "COMPANY INTELLIGENCE",
                "Save experience, financial capacity, domains and certifications."
              )}
              <Panel className="mx-auto max-w-3xl p-5 sm:p-7">
                <div className="mb-5 flex items-center gap-3">
                  <Building2 className="text-blue-600" size={23} />
                  <div>
                    <h2 className="text-sm font-bold">Company information</h2>
                    <p className="mt-1 text-[11px] text-slate-400">
                      Submit to the existing company profile API.
                    </p>
                  </div>
                </div>
                <form
                  onSubmit={async (event) => {
                    await handleCompanySubmit(event);
                  }}
                >
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    {(
                      [
                        ["company_name", "Company name", "text"],
                        ["years_of_experience", "Years of experience", "number"],
                        ["annual_turnover", "Annual turnover", "number"],
                        ["domains", "Domains", "text"],
                        ["certifications", "Certifications", "text"],
                        ["completed_projects", "Completed projects", "text"],
                      ] as const
                    ).map(([key, title, type]) => (
                      <label
                        key={key}
                        className={`flex flex-col gap-2 ${
                          ["certifications", "completed_projects"].includes(key)
                            ? "sm:col-span-2"
                            : ""
                        }`}
                      >
                        <span className="text-[11px] font-bold text-slate-600">
                          {title}
                        </span>
                        <input
                          required={[
                            "company_name",
                            "years_of_experience",
                            "annual_turnover",
                            "domains",
                          ].includes(key)}
                          type={type}
                          min={type === "number" ? 0 : undefined}
                          step={
                            key === "annual_turnover" ? "any" : undefined
                          }
                          value={form[key]}
                          onChange={(event) =>
                            setForm({ ...form, [key]: event.target.value })
                          }
                          className="h-10 rounded-lg border border-slate-200 px-3 text-xs outline-none focus:border-blue-400"
                          placeholder={title}
                        />
                      </label>
                    ))}
                  </div>
                  <div className="mt-5">
                    <Button type="submit" disabled={working}>
                      {working ? (
                        <LoaderCircle size={15} className="animate-spin" />
                      ) : (
                        <CheckCircle2 size={15} />
                      )}
                      Save company profile
                    </Button>
                  </div>
                </form>
                {company && (
                  <div className="mt-6 border-t border-slate-100 pt-5">
                    <h3 className="text-sm font-bold">Active company</h3>
                    <p className="mt-2 text-xs text-slate-500">
                      {company.company_name}
                    </p>
                    <p className="mt-1 text-xs text-slate-400">
                      Company ID: {company.company_id}
                    </p>
                  </div>
                )}
              </Panel>
            </>
          )}
          {page === "Capability Match" && (
            <>
              {intro(
                "COMPANY FIT ANALYSIS",
                "Compare a tender with your saved company profile."
              )}
              <Panel className="p-5">
                <div className="flex flex-wrap items-center gap-4">
                  <Target size={26} className="text-blue-600" />
                  <div className="min-w-48 flex-1">
                    <h2 className="text-sm font-bold">
                      Requirement-to-capability matching
                    </h2>
                    <p className="mt-1 text-xs text-slate-400">
                      {company
                        ? `${company.company_name} · Company ID ${company.company_id}`
                        : "Create a company profile first."}
                    </p>
                  </div>
                  <Button
                    secondary
                    disabled={working || !company || selectedId === ""}
                    onClick={() => void runAnalysis(false)}
                  >
                    {working ? (
                      <LoaderCircle size={15} className="animate-spin" />
                    ) : (
                      <Workflow size={15} />
                    )}
                    Run matching
                  </Button>
                  <Button
                    disabled={working || !company || selectedId === ""}
                    onClick={() => void runAnalysis(true)}
                  >
                    <Sparkles size={15} />
                    AI analysis
                  </Button>
                </div>
                {analysis && (
                  <>
                    {analysis.notice && <FallbackNotice message={analysis.notice} />}
                    <p className="mt-5 text-[11px] font-bold text-slate-500">
                      {analysis.mode === "ai"
                        ? "AI capability analysis"
                        : "Rule-based matching"}{" "}
                      · {analysisRows.length} requirement(s)
                    </p>
                    <MatchTable rows={analysisRows} />
                    <details className="mt-4">
                      <summary className="cursor-pointer text-[11px] font-bold text-slate-500">
                        Raw response
                      </summary>
                      <JsonResult result={analysis.raw} />
                    </details>
                  </>
                )}
              </Panel>
            </>
          )}
          {page === "Decision" && (
            <>
              {intro(
                "BID / NO-BID INTELLIGENCE",
                "Use requirement-level evidence to support a transparent pursuit decision."
              )}
              <Panel className="p-5 sm:p-6">
                <div className="flex flex-wrap items-start gap-4">
                  <div className="grid h-11 w-11 place-items-center rounded-xl bg-blue-50 text-blue-600">
                    <ShieldCheck size={24} />
                  </div>
                  <div className="min-w-48 flex-1">
                    <h2 className="text-sm font-bold">Bid decision assessment</h2>
                    <p className="mt-2 max-w-3xl text-xs leading-5 text-slate-500">
                      The backend evaluates the selected tender against the saved company profile.
                      Review the recommendation, reasons, mandatory gaps, and evidence before deciding.
                    </p>
                    <p className="mt-2 text-[10px] leading-4 text-slate-400">
                      BID = appears suitable to pursue. NO-BID = confirmed critical gap.
                      REVIEW REQUIRED = evidence or human verification is still needed.
                    </p>
                  </div>
                  <Button
                    disabled={working || !company || selectedId === ""}
                    onClick={() => void runBidDecision()}
                  >
                    {working ? (
                      <LoaderCircle size={15} className="animate-spin" />
                    ) : (
                      <ShieldCheck size={15} />
                    )}
                    {working ? "Evaluating..." : "Generate bid decision"}
                  </Button>
                </div>
                {!company && (
                  <div className="mt-5 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                    Save a company profile before generating a decision.
                    <button
                      className="ml-2 font-bold underline"
                      onClick={() => setPage("Company Profile")}
                    >
                      Open company profile
                    </button>
                  </div>
                )}
                {decision && (
                  <div className="mt-6 space-y-4">
                    {decision.notice && <FallbackNotice message={decision.notice} />}
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-5">
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div>
                          <p className="text-[10px] font-extrabold tracking-[.16em] text-slate-400">
                            {decision.fallback
                              ? "PROVISIONAL (RULE-BASED FALLBACK)"
                              : "BACKEND RECOMMENDATION"}
                          </p>
                          <h3 className="mt-2 text-xl font-extrabold text-slate-800">
                            {prettyLabel(decision.result.decision)}
                          </h3>
                        </div>
                        <StatusBadge status={decision.result.decision} />
                      </div>
                      {decision.result.summary && (
                        <p className="mt-3 text-xs leading-5 text-slate-600">
                          {decision.result.summary}
                        </p>
                      )}
                    </div>
                    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
                      <Metric
                        title="Requirements analyzed"
                        value={decisionCounts.total}
                        subtitle={
                          decision.fallback
                            ? "Rule-based matching"
                            : "Returned by decision service"
                        }
                        icon={FileCheck2}
                        iconClass="bg-blue-50 text-blue-600"
                      />
                      <Metric
                        title="Matched"
                        value={decisionCounts.matched}
                        subtitle="Status MATCH"
                        icon={CheckCircle2}
                        iconClass="bg-emerald-50 text-emerald-600"
                      />
                      <Metric
                        title="Partial matches"
                        value={decisionCounts.partial}
                        subtitle="Needs closer review"
                        icon={Target}
                        iconClass="bg-amber-50 text-amber-600"
                      />
                      <Metric
                        title="Gaps"
                        value={decisionCounts.gaps}
                        subtitle={`${decision.result.mandatory_gaps ?? mandatoryGapItems.length} confirmed mandatory`}
                        icon={AlertCircle}
                        iconClass="bg-red-50 text-red-600"
                      />
                    </div>
                    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                      <DecisionList
                        title="Why this recommendation?"
                        items={toDisplayList(decision.result.reasons)}
                        emptyText="All requirements were matched with sufficient confidence."
                      />
                      <DecisionList
                        title="Mandatory gaps"
                        items={mandatoryGapItems}
                        emptyText="No mandatory requirement was assessed as a gap."
                      />
                      <DecisionList
                        title="Items requiring review"
                        items={reviewItems}
                        emptyText="No requirement was marked for review or as a partial match."
                      />
                      <DecisionList
                        title="Evidence"
                        items={evidenceItems}
                        emptyText="No supporting evidence was returned."
                      />
                    </div>
                    <Panel className="p-4">
                      <h3 className="text-xs font-bold text-slate-700">
                        Requirement-level results
                      </h3>
                      <MatchTable rows={decisionRows} />
                      <details className="mt-4">
                        <summary className="cursor-pointer text-[11px] font-bold text-slate-500">
                          Raw response
                        </summary>
                        <JsonResult result={decision.result} />
                      </details>
                    </Panel>
                    <p className="text-[10px] leading-5 text-slate-400">
                      This is decision support, not an automatic business approval.
                      Confirm mandatory requirements and source-document evidence with a human reviewer.
                    </p>
                  </div>
                )}
              </Panel>
            </>
          )}
          {page === "System Status" && (
            <>
              {intro(
                "PLATFORM HEALTH",
                "Check the actual status returned by your backend."
              )}
              <Panel className="p-5">
                <div className="flex items-center gap-3 border-b border-slate-100 pb-4">
                  <Activity className="text-blue-600" size={22} />
                  <div className="flex-1">
                    <h2 className="text-sm font-bold">FastAPI backend</h2>
                    <p className="mt-1 text-xs text-slate-400">
                      GET /health
                    </p>
                  </div>
                  <StatusBadge
                    status={backendHealthy ? "healthy" : "disconnected"}
                  />
                </div>
                <div className="flex items-center gap-3 py-4">
                  <FolderOpen className="text-blue-600" size={22} />
                  <div className="flex-1">
                    <h2 className="text-sm font-bold">Tender API</h2>
                    <p className="mt-1 text-xs text-slate-400">
                      GET /tenders
                    </p>
                  </div>
                  <StatusBadge
                    status={loading ? "checking" : backendHealthy ? "connected" : "disconnected"}
                  />
                </div>
                <div className="mt-2 rounded-lg bg-slate-50 p-4">
                  <p className="text-[10px] text-slate-400">
                    Frontend API URL
                  </p>
                  <code className="mt-2 block break-all text-xs text-blue-700">
                    {API}
                  </code>
                  <p className="mt-3 text-[10px] leading-5 text-slate-400">
                    Database, Qdrant and decision-engine health are not
                    independently verified by the current endpoint list.
                  </p>
                </div>
                <div className="mt-4">
                  <Button
                    secondary
                    onClick={refreshWorkspace}
                  >
                    <RefreshCw size={15} />
                    Refresh status
                  </Button>
                </div>
              </Panel>
            </>
          )}
        </div>
        <footer className="flex flex-wrap justify-between gap-2 border-t border-slate-200 bg-white px-5 py-4 text-[10px] text-slate-400 md:px-8">
          <span>© TenderBid AI</span>
          <span>
            AI-powered bid intelligence · Human-reviewed decision support
          </span>
        </footer>
      </main>
    </div>
  );
}
