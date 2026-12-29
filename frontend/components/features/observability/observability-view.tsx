"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  ArrowRight,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Clock,
  Copy,
  Cpu,
  Database,
  FileText,
  GitBranch,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  Sparkles,
  Wrench,
  XCircle,
} from "lucide-react";
import {
  getAiAnalytics,
  getGraphTopology,
  getSystemHealth,
  getTrace,
  listTraces,
  type AiAnalytics,
  type GraphTopology,
  type RagCandidate,
  type SystemHealthResponse,
  type TraceDetail,
  type TraceStep,
  type TraceSummary,
} from "@/lib/api/observability";
import { ApiError } from "@/lib/api/client";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Alert } from "@/components/ui/alert";
import { Tabs } from "@/components/ui/tabs";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { formatDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";

type ObsTab = "pipeline" | "graph" | "health";

function statusColorClasses(status: string) {
  if (status === "error") {
    return "border-rose-300 bg-rose-50 text-rose-800";
  }
  if (status === "warning") {
    return "border-amber-300 bg-amber-50 text-amber-900";
  }
  if (status === "skipped") {
    return "border-slate-200 bg-slate-50 text-slate-400";
  }
  if (status === "active") {
    return "border-blue-400 bg-blue-50 text-blue-900 ring-2 ring-blue-200";
  }
  return "border-emerald-300 bg-emerald-50 text-emerald-900";
}

function barColorClass(status: string) {
  if (status === "error") return "bg-rose-500";
  if (status === "warning") return "bg-amber-500";
  if (status === "skipped") return "bg-slate-300";
  return "bg-teal-600";
}

export function ObservabilityView() {
  const [tab, setTab] = useState<ObsTab>("pipeline");
  const [traces, setTraces] = useState<TraceSummary[]>([]);
  const [selectedTrace, setSelectedTrace] = useState<TraceDetail | null>(null);
  const [selectedStepIdx, setSelectedStepIdx] = useState<number>(0);
  const [playing, setPlaying] = useState(false);
  const [showRawJson, setShowRawJson] = useState(false);
  const [copiedContext, setCopiedContext] = useState(false);
  const [expandedChunkId, setExpandedChunkId] = useState<string | null>(null);
  const [analytics, setAnalytics] = useState<AiAnalytics | null>(null);
  const [health, setHealth] = useState<SystemHealthResponse | null>(null);
  const [graph, setGraph] = useState<GraphTopology | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [traceRes, analyticsRes, healthRes, graphRes] = await Promise.all([
        listTraces(),
        getAiAnalytics(),
        getSystemHealth(),
        getGraphTopology(),
      ]);
      setTraces(traceRes.traces);
      setAnalytics(analyticsRes);
      setHealth(healthRes);
      setGraph(graphRes);
      if (traceRes.traces.length > 0) {
        const targetId = selectedTrace?.trace_id ?? traceRes.traces[0].trace_id;
        const stillExists = traceRes.traces.some((t) => t.trace_id === targetId);
        const detail = await getTrace(
          stillExists ? targetId : traceRes.traces[0].trace_id
        );
        setSelectedTrace(detail);
        setSelectedStepIdx(0);
      }
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : "Unable to load observability data."
      );
    } finally {
      setLoading(false);
    }
  }, [selectedTrace?.trace_id]);

  useEffect(() => {
    void loadAll();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const steps: TraceStep[] = useMemo(
    () => selectedTrace?.steps ?? [],
    [selectedTrace]
  );

  // Interactive replay timer
  useEffect(() => {
    if (!playing || steps.length === 0) return;
    const timer = window.setInterval(() => {
      setSelectedStepIdx((prev) => {
        if (prev >= steps.length - 1) {
          setPlaying(false);
          return prev;
        }
        return prev + 1;
      });
    }, 1100);
    return () => window.clearInterval(timer);
  }, [playing, steps.length]);

  async function handleSelectTrace(traceId: string) {
    setPlaying(false);
    setShowRawJson(false);
    try {
      const detail = await getTrace(traceId);
      setSelectedTrace(detail);
      setSelectedStepIdx(0);
      setExpandedChunkId(null);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "Unable to load trace detail."
      );
    }
  }

  async function handleCopyContext(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedContext(true);
      window.setTimeout(() => setCopiedContext(false), 1600);
    } catch {
      // Clipboard unavailable
    }
  }

  const activeStep = steps[selectedStepIdx] ?? null;
  const maxStepMs = useMemo(
    () => Math.max(1, ...steps.map((s) => s.duration_ms || 0)),
    [steps]
  );

  const ragCandidates: RagCandidate[] = selectedTrace?.rag?.candidates ?? [];
  const contextPreview =
    typeof selectedTrace?.context_assembly?.context_preview === "string"
      ? selectedTrace.context_assembly.context_preview
      : "";

  return (
    <div className="mx-auto max-w-6xl space-y-5 p-5 lg:p-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h2 className="text-xl font-semibold tracking-tight text-slate-900">
            Visual AI Pipeline Inspector
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Trace every real query across LangGraph nodes, MCP tools, RAG
            retrieval, context assembly, and Ollama generation.
          </p>
        </div>
        <Button
          size="sm"
          variant="secondary"
          onClick={() => void loadAll()}
          disabled={loading}
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
          />
          Refresh
        </Button>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      <Tabs
        value={tab}
        onChange={setTab}
        options={[
          {
            value: "pipeline",
            label: "Pipeline Inspector",
            count: traces.length,
          },
          {
            value: "graph",
            label: "LangGraph Topology",
            count: graph?.nodes.length,
          },
          {
            value: "health",
            label: "System Health",
            count: health?.components.length,
          },
        ]}
      />

      {loading ? (
        <Skeleton className="h-72 w-full rounded-xl" />
      ) : tab === "pipeline" ? (
        traces.length === 0 ? (
          <EmptyState
            icon={<Activity className="h-5 w-5" />}
            title="No execution traces recorded yet"
            description="Send a policy, doctor, or booking message in the AI Receptionist (/assistant) to inspect its live end-to-end execution pipeline here."
          />
        ) : (
          <div className="space-y-5">
            {/* A. Trace Selector */}
            <Card>
              <CardContent className="flex flex-col gap-3 p-4 lg:flex-row lg:items-center lg:justify-between">
                <div className="min-w-0 flex-1 space-y-1.5">
                  <label
                    htmlFor="trace-selector"
                    className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500"
                  >
                    Select historical trace
                  </label>
                  <select
                    id="trace-selector"
                    value={selectedTrace?.trace_id ?? ""}
                    onChange={(e) => void handleSelectTrace(e.target.value)}
                    className="flex h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/20"
                  >
                    {traces.map((t) => (
                      <option key={t.trace_id} value={t.trace_id}>
                        [{t.intent ?? "unknown"}] {t.user_message.slice(0, 72)}{" "}
                        ({t.total_duration_ms} ms) — #{t.trace_id}
                      </option>
                    ))}
                  </select>
                </div>

                {selectedTrace && (
                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <Badge
                      variant={
                        selectedTrace.status === "ok" ? "success" : "danger"
                      }
                    >
                      {selectedTrace.status}
                    </Badge>
                    <Badge variant="brand">
                      {selectedTrace.intent ?? "unknown"}
                    </Badge>
                    <Badge variant="outline" className="font-mono tabular-nums">
                      <Clock className="h-3 w-3" />
                      {selectedTrace.total_duration_ms} ms
                    </Badge>
                    <Badge variant="outline" className="font-mono text-[10px]">
                      {selectedTrace.trace_id}
                    </Badge>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* B. Visual Execution Pipeline + Replay Controls */}
            {selectedTrace && (
              <Card>
                <CardHeader className="flex-row flex-wrap items-center justify-between gap-3">
                  <div>
                    <CardTitle>Execution pipeline</CardTitle>
                    <p className="mt-0.5 text-xs text-slate-500">
                      Original query:{" "}
                      <span className="font-medium text-slate-800">
                        &ldquo;{selectedTrace.user_message}&rdquo;
                      </span>
                    </p>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={selectedStepIdx <= 0}
                      onClick={() => {
                        setPlaying(false);
                        setSelectedStepIdx((p) => Math.max(0, p - 1));
                      }}
                      title="Previous stage"
                    >
                      <ChevronLeft className="h-3.5 w-3.5" />
                    </Button>
                    <Button
                      size="sm"
                      variant="primary"
                      onClick={() => setPlaying((p) => !p)}
                      disabled={steps.length === 0}
                    >
                      {playing ? (
                        <>
                          <Pause className="h-3.5 w-3.5" />
                          Pause
                        </>
                      ) : (
                        <>
                          <Play className="h-3.5 w-3.5" />
                          Play
                        </>
                      )}
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={selectedStepIdx >= steps.length - 1}
                      onClick={() => {
                        setPlaying(false);
                        setSelectedStepIdx((p) =>
                          Math.min(steps.length - 1, p + 1)
                        );
                      }}
                      title="Next stage"
                    >
                      <ChevronRight className="h-3.5 w-3.5" />
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        setPlaying(false);
                        setSelectedStepIdx(0);
                      }}
                      title="Reset replay"
                    >
                      <RotateCcw className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </CardHeader>

                <CardContent className="overflow-x-auto pb-5">
                  <div className="flex items-center gap-2 min-w-max py-1">
                    {steps.map((step, idx) => {
                      const isSelected = idx === selectedStepIdx;
                      const visualStatus = isSelected ? "active" : step.status;
                      return (
                        <div
                          key={`${step.name}-${idx}`}
                          className="flex items-center gap-2"
                        >
                          <button
                            type="button"
                            onClick={() => {
                              setPlaying(false);
                              setSelectedStepIdx(idx);
                            }}
                            className={cn(
                              "flex min-w-[140px] flex-col items-start rounded-xl border px-3 py-2.5 text-left transition-all",
                              statusColorClasses(visualStatus)
                            )}
                          >
                            <span className="text-[10px] font-semibold uppercase tracking-wider opacity-70">
                              {step.stage ?? "step"} #{idx + 1}
                            </span>
                            <span className="mt-0.5 text-xs font-semibold leading-tight">
                              {step.name}
                            </span>
                            <span className="mt-1 font-mono text-[10px] tabular-nums opacity-80">
                              {step.duration_ms} ms
                            </span>
                          </button>
                          {idx < steps.length - 1 && (
                            <ArrowRight className="h-4 w-4 shrink-0 text-slate-300" />
                          )}
                        </div>
                      );
                    })}
                  </div>
                </CardContent>
              </Card>
            )}

            {/* C. Stage Inspection Panel */}
            {activeStep && selectedTrace && (
              <div className="grid gap-5 lg:grid-cols-5">
                <Card className="lg:col-span-3">
                  <CardHeader className="flex-row items-center justify-between gap-2">
                    <div>
                      <CardTitle>
                        Stage #{selectedStepIdx + 1}: {activeStep.name}
                      </CardTitle>
                      <p className="mt-0.5 text-xs text-slate-500">
                        {formatDateTime(activeStep.timestamp)} ·{" "}
                        <span className="font-mono">
                          {activeStep.duration_ms} ms
                        </span>
                      </p>
                    </div>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => setShowRawJson((p) => !p)}
                    >
                      {showRawJson ? "Hide JSON" : "Raw JSON"}
                    </Button>
                  </CardHeader>
                  <CardContent className="space-y-4 text-xs">
                    {activeStep.error && (
                      <Alert variant="error" title="Stage error">
                        {activeStep.error}
                      </Alert>
                    )}

                    <div className="grid gap-3 sm:grid-cols-2">
                      <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3">
                        <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                          Input summary
                        </p>
                        <pre className="max-h-48 overflow-auto whitespace-pre-wrap break-words font-mono text-[11px] text-slate-700">
                          {activeStep.input_summary != null
                            ? JSON.stringify(activeStep.input_summary, null, 2)
                            : "—"}
                        </pre>
                      </div>
                      <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3">
                        <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                          Output summary
                        </p>
                        <pre className="max-h-48 overflow-auto whitespace-pre-wrap break-words font-mono text-[11px] text-slate-700">
                          {activeStep.output_summary != null
                            ? JSON.stringify(activeStep.output_summary, null, 2)
                            : "—"}
                        </pre>
                      </div>
                    </div>

                    {showRawJson && (
                      <pre className="max-h-64 overflow-auto rounded-lg border border-slate-200 bg-slate-950 p-3 font-mono text-[11px] text-slate-100">
                        {JSON.stringify(activeStep, null, 2)}
                      </pre>
                    )}

                    {/* Final response preview */}
                    {selectedTrace.response && (
                      <div className="rounded-lg border border-teal-200/80 bg-teal-50/40 p-3">
                        <p className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-teal-800">
                          Final response returned to user
                        </p>
                        <p className="whitespace-pre-wrap leading-relaxed text-slate-800">
                          {selectedTrace.response}
                        </p>
                      </div>
                    )}
                  </CardContent>
                </Card>

                {/* Right summary column: RAG & MCP */}
                <div className="space-y-4 lg:col-span-2">
                  {/* RAG Card */}
                  <Card>
                    <CardHeader>
                      <CardTitle className="flex items-center gap-2">
                        <FileText className="h-4 w-4 text-violet-600" />
                        RAG Retrieval Pipeline
                      </CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-3 text-xs">
                      {!selectedTrace.rag ? (
                        <p className="text-slate-500">
                          Not executed in this trace (operational or
                          non-policy query).
                        </p>
                      ) : (
                        <>
                          <div className="grid grid-cols-2 gap-2 text-[11px]">
                            <div className="rounded-lg bg-slate-50 p-2">
                              <span className="text-slate-500">Method</span>
                              <p className="font-semibold text-slate-800">
                                {selectedTrace.rag.retrieval_method ?? "Vector"}
                              </p>
                            </div>
                            <div className="rounded-lg bg-slate-50 p-2">
                              <span className="text-slate-500">Embeddings</span>
                              <p className="font-semibold text-slate-800">
                                {selectedTrace.rag.embedding_model ?? "—"}
                              </p>
                            </div>
                            <div className="rounded-lg bg-slate-50 p-2">
                              <span className="text-slate-500">BM25 / Hybrid</span>
                              <p className="font-medium text-slate-600">
                                {selectedTrace.rag.hybrid_used
                                  ? "Executed"
                                  : "Not executed"}
                              </p>
                            </div>
                            <div className="rounded-lg bg-slate-50 p-2">
                              <span className="text-slate-500">Reranker</span>
                              <p className="font-medium text-slate-600">
                                {selectedTrace.rag.reranker_model ??
                                  "Not executed"}
                              </p>
                            </div>
                          </div>

                          {ragCandidates.length > 0 && (
                            <div className="space-y-2">
                              <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                                Retrieved Chunks ({ragCandidates.length})
                              </p>
                              {ragCandidates.map((c) => {
                                const selected = c.status === "selected";
                                const expanded = expandedChunkId === c.chunk_id;
                                return (
                                  <div
                                    key={c.chunk_id}
                                    className={cn(
                                      "rounded-lg border p-2.5",
                                      selected
                                        ? "border-emerald-200 bg-emerald-50/60"
                                        : "border-rose-200 bg-rose-50/50"
                                    )}
                                  >
                                    <button
                                      type="button"
                                      onClick={() =>
                                        setExpandedChunkId(
                                          expanded ? null : c.chunk_id
                                        )
                                      }
                                      className="flex w-full items-center justify-between gap-2 text-left"
                                    >
                                      <span className="font-semibold text-slate-900">
                                        #{c.rank} {c.document_id} (p.
                                        {c.page_number ?? "?"})
                                      </span>
                                      <div className="flex items-center gap-1.5">
                                        <Badge
                                          variant={
                                            selected ? "success" : "danger"
                                          }
                                        >
                                          {c.vector_score ?? "—"}
                                        </Badge>
                                        {expanded ? (
                                          <ChevronUp className="h-3.5 w-3.5 text-slate-400" />
                                        ) : (
                                          <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
                                        )}
                                      </div>
                                    </button>
                                    {expanded && (
                                      <p className="mt-2 whitespace-pre-wrap border-t border-slate-200/70 pt-2 text-[11px] leading-relaxed text-slate-700">
                                        {c.text}
                                      </p>
                                    )}
                                  </div>
                                );
                              })}
                            </div>
                          )}

                          {contextPreview && (
                            <div className="space-y-1.5">
                              <div className="flex items-center justify-between">
                                <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                                  Assembled LLM context
                                </span>
                                <button
                                  type="button"
                                  onClick={() =>
                                    void handleCopyContext(contextPreview)
                                  }
                                  className="inline-flex items-center gap-1 text-[11px] font-medium text-teal-700 hover:underline"
                                >
                                  {copiedContext ? (
                                    <>
                                      <Check className="h-3 w-3" />
                                      Copied
                                    </>
                                  ) : (
                                    <>
                                      <Copy className="h-3 w-3" />
                                      Copy
                                    </>
                                  )}
                                </button>
                              </div>
                              <pre className="max-h-36 overflow-auto whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-2 font-mono text-[10px] text-slate-700">
                                {contextPreview}
                              </pre>
                            </div>
                          )}
                        </>
                      )}
                    </CardContent>
                  </Card>

                  {/* MCP Tool Calls */}
                  <Card>
                    <CardHeader>
                      <CardTitle className="flex items-center gap-2">
                        <Wrench className="h-4 w-4 text-teal-700" />
                        MCP Tool Calls ({selectedTrace.mcp_calls?.length ?? 0})
                      </CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-2 text-xs">
                      {!selectedTrace.mcp_calls ||
                      selectedTrace.mcp_calls.length === 0 ? (
                        <p className="text-slate-500">
                          No MCP tools executed in this trace.
                        </p>
                      ) : (
                        selectedTrace.mcp_calls.map((call, idx) => (
                          <div
                            key={`${call.tool_name}-${idx}`}
                            className="rounded-lg border border-slate-200 bg-slate-50 p-2.5"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-mono font-semibold text-slate-900">
                                {call.tool_name}
                              </span>
                              <span className="font-mono text-[10px] text-teal-700 tabular-nums">
                                {call.duration_ms} ms
                              </span>
                            </div>
                            <pre className="mt-1.5 max-h-24 overflow-auto rounded bg-white p-1.5 font-mono text-[10px] text-slate-600">
                              {JSON.stringify(call.arguments, null, 2)}
                            </pre>
                          </div>
                        ))
                      )}
                    </CardContent>
                  </Card>
                </div>
              </div>
            )}

            {/* D. Execution Waterfall Timeline */}
            {selectedTrace && (
              <Card>
                <CardHeader>
                  <CardTitle>Execution waterfall timeline</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2">
                  {steps.map((step, idx) => {
                    const widthPct = Math.max(
                      4,
                      Math.round(((step.duration_ms || 0) / maxStepMs) * 100)
                    );
                    const isSelected = idx === selectedStepIdx;
                    return (
                      <button
                        key={`tl-${step.name}-${idx}`}
                        type="button"
                        onClick={() => {
                          setPlaying(false);
                          setSelectedStepIdx(idx);
                        }}
                        className={cn(
                          "flex w-full items-center gap-3 rounded-lg border px-3 py-2 text-left text-xs transition-colors",
                          isSelected
                            ? "border-teal-500 bg-teal-50/60"
                            : "border-slate-100 bg-slate-50/40 hover:bg-slate-50"
                        )}
                      >
                        <span className="w-48 shrink-0 truncate font-medium text-slate-800">
                          {idx + 1}. {step.name}
                        </span>
                        <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-slate-200/70">
                          <div
                            className={cn(
                              "h-full rounded-full transition-all",
                              barColorClass(step.status)
                            )}
                            style={{ width: `${widthPct}%` }}
                          />
                        </div>
                        <span className="w-20 shrink-0 text-right font-mono text-[11px] tabular-nums text-slate-600">
                          {step.duration_ms} ms
                        </span>
                      </button>
                    );
                  })}
                </CardContent>
              </Card>
            )}
          </div>
        )
      ) : tab === "graph" ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <GitBranch className="h-4 w-4 text-teal-700" />
              Live compiled LangGraph topology
            </CardTitle>
          </CardHeader>
          <CardContent className="grid gap-5 md:grid-cols-2">
            <div>
              <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                Nodes ({graph?.nodes.length ?? 0})
              </h4>
              <div className="flex flex-wrap gap-2">
                {graph?.nodes.map((node) => {
                  const executed =
                    selectedTrace?.executed_nodes?.includes(node.id) ?? false;
                  return (
                    <Badge
                      key={node.id}
                      variant={executed ? "success" : "outline"}
                      className="font-mono"
                    >
                      {node.id}
                    </Badge>
                  );
                })}
              </div>
            </div>
            <div>
              <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                Edges ({graph?.edges.length ?? 0})
              </h4>
              <div className="max-h-72 space-y-1.5 overflow-y-auto font-mono text-xs">
                {graph?.edges.map((edge, idx) => (
                  <div
                    key={idx}
                    className="flex items-center justify-between rounded border border-slate-100 bg-slate-50 px-2.5 py-1.5"
                  >
                    <span>
                      {edge.source} → {edge.target}
                    </span>
                    {edge.conditional && (
                      <Badge variant="warning" className="text-[9px]">
                        cond
                      </Badge>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {health?.components.map((comp) => {
            const healthy = comp.status === "healthy";
            return (
              <Card key={comp.name}>
                <CardContent className="flex items-start gap-3 p-4">
                  {healthy ? (
                    <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
                  ) : (
                    <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
                  )}
                  <div>
                    <p className="text-sm font-semibold text-slate-900">
                      {comp.name}
                    </p>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {comp.detail}
                    </p>
                    <Badge
                      variant={healthy ? "success" : "danger"}
                      className="mt-2 capitalize"
                    >
                      {comp.status}
                    </Badge>
                  </div>
                </CardContent>
              </Card>
            );
          })}
          <Card>
            <CardContent className="flex items-start gap-3 p-4">
              <Database className="mt-0.5 h-5 w-5 shrink-0 text-teal-600" />
              <div>
                <p className="text-sm font-semibold text-slate-900">
                  Requests by intent
                </p>
                <div className="mt-2 space-y-1 text-xs">
                  {analytics &&
                  Object.entries(analytics.requests_by_intent).length > 0 ? (
                    Object.entries(analytics.requests_by_intent).map(
                      ([intent, count]) => (
                        <div
                          key={intent}
                          className="flex items-center justify-between gap-4"
                        >
                          <span className="text-slate-600">{intent}</span>
                          <span className="font-semibold tabular-nums">
                            {count}
                          </span>
                        </div>
                      )
                    )
                  ) : (
                    <span className="text-slate-400">No requests recorded</span>
                  )}
                </div>
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="flex items-start gap-3 p-4">
              <Sparkles className="mt-0.5 h-5 w-5 shrink-0 text-violet-600" />
              <div>
                <p className="text-sm font-semibold text-slate-900">
                  Avg response time
                </p>
                <p className="mt-1 text-xl font-semibold tabular-nums text-slate-900">
                  {analytics?.avg_response_time_ms ?? 0} ms
                </p>
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="flex items-start gap-3 p-4">
              <Cpu className="mt-0.5 h-5 w-5 shrink-0 text-blue-600" />
              <div>
                <p className="text-sm font-semibold text-slate-900">
                  RAG queries
                </p>
                <p className="mt-1 text-xl font-semibold tabular-nums text-slate-900">
                  {analytics?.rag_requests ?? 0}
                </p>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
