import { apiRequest } from "@/lib/api/client";

export interface TraceSummary {
  trace_id: string;
  conversation_id: string;
  endpoint: string;
  user_message: string;
  intent: string | null;
  workflow_action: string | null;
  status: string;
  started_at: string;
  total_duration_ms: number;
  appointment_created: boolean;
  requires_confirmation: boolean;
  interrupted: boolean;
  has_rag: boolean;
  step_count: number;
  error: string | null;
}

export interface TraceStep {
  stage?: string;
  name: string;
  parent?: string | null;
  status: string;
  timestamp: string;
  duration_ms: number;
  input_summary: unknown;
  output_summary: unknown;
  metadata: Record<string, unknown>;
  error: string | null;
}

export interface RagCandidate {
  rank: number;
  chunk_id: string;
  document_id: string;
  title: string;
  page_number: number | null;
  vector_score: number | null;
  bm25_score: number | null;
  reranker_score: number | null;
  status: "selected" | "rejected" | "retrieved" | "reranking";
  text: string;
}

export interface McpCallRecord {
  tool_name: string;
  arguments: Record<string, unknown>;
  result_summary: unknown;
  duration_ms: number;
  status: string;
  error: string | null;
  timestamp: string;
}

export interface TraceDetail extends TraceSummary {
  response: string | null;
  response_preview: string | null;
  ended_at: string | null;
  steps: TraceStep[];
  executed_nodes?: string[];
  mcp_calls?: McpCallRecord[];
  context_assembly?: Record<string, unknown> | null;
  llm_execution?: Record<string, unknown> | null;
  rag: {
    original_query: string;
    retrieval_query?: string;
    retrieval_method?: string;
    embedding_model?: string;
    reranker_model?: string | null;
    hybrid_used?: boolean;
    threshold?: number;
    counts?: {
      vector?: number;
      bm25?: number;
      hybrid?: number;
      reranked?: number;
      selected?: number;
    };
    candidates?: RagCandidate[];
    sources: Array<{ document_id: string; title?: string; page_number: number }>;
    generation_status?: string;
    citation_validation?: Record<string, unknown>;
    context_size_chars?: number;
  } | null;
}

export interface AiAnalytics {
  total_requests: number;
  total_conversations: number;
  successful_requests: number;
  failed_requests: number;
  rag_requests: number;
  bookings_completed: number;
  avg_response_time_ms: number;
  requests_by_intent: Record<string, number>;
}

export interface SystemHealthResponse {
  status: string;
  components: Array<{
    name: string;
    status: string;
    detail: string;
  }>;
}

export interface GraphTopology {
  nodes: Array<{ id: string; label: string }>;
  edges: Array<{ source: string; target: string; conditional: boolean }>;
}

export function listTraces(params?: {
  q?: string;
  intent?: string;
  status?: string;
}): Promise<{ traces: TraceSummary[] }> {
  const sp = new URLSearchParams();
  if (params?.q?.trim()) sp.set("q", params.q.trim());
  if (params?.intent?.trim()) sp.set("intent", params.intent.trim());
  if (params?.status?.trim()) sp.set("status", params.status.trim());
  const qs = sp.toString();
  return apiRequest<{ traces: TraceSummary[] }>(
    `/api/v1/observability/traces${qs ? `?${qs}` : ""}`
  );
}

export function getTrace(traceId: string): Promise<TraceDetail> {
  return apiRequest<TraceDetail>(`/api/v1/observability/traces/${traceId}`);
}

export function getAiAnalytics(): Promise<AiAnalytics> {
  return apiRequest<AiAnalytics>("/api/v1/observability/analytics");
}

export function getSystemHealth(): Promise<SystemHealthResponse> {
  return apiRequest<SystemHealthResponse>("/api/v1/observability/health");
}

export function getGraphTopology(): Promise<GraphTopology> {
  return apiRequest<GraphTopology>("/api/v1/observability/graph");
}
