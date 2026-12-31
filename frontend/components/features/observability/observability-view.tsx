"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  Activity,
  Check,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Copy,
  FileText,
  GitBranch,
  Loader2,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  Send,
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
import { sendChatMessage } from "@/lib/api/chat";
import { ApiError } from "@/lib/api/client";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Alert } from "@/components/ui/alert";
import { Tabs } from "@/components/ui/tabs";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { formatDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";

type ObsTab = "pipeline" | "graph" | "health";
type Mode = "live" | "replay";

const DEMO_PROMPTS = [
  "What is the clinic's refund policy?",
  "What are the clinic's working hours?",
  "List all doctors and their specialisations.",
  "Show available appointment slots for Dr. Rahul Menon tomorrow.",
];

export function ObservabilityView() {
  const [tab, setTab] = useState<ObsTab>("pipeline");
  const [mode, setMode] = useState<Mode>("live");
  const [liveQuery, setLiveQuery] = useState(DEMO_PROMPTS[0]);
  const [runningLive, setRunningLive] = useState(false);

  const [traces, setTraces] = useState<TraceSummary[]>([]);
  const [selectedTrace, setSelectedTrace] = useState<TraceDetail | null>(null);
  const [selectedStepIdx, setSelectedStepIdx] = useState<number>(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState<number>(1);
  const [showRawJson, setShowRawJson] = useState(false);
  const [copiedContext, setCopiedContext] = useState(false);
  const [expandedChunkId, setExpandedChunkId] = useState<string | null>(null);

  const [analytics, setAnalytics] = useState<AiAnalytics | null>(null);
  const [health, setHealth] = useState<SystemHealthResponse | null>(null);
  const [graph, setGraph] = useState<GraphTopology | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAll = useCallback(
    async (preferTraceId?: string) => {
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
          const targetId =
            preferTraceId ??
            selectedTrace?.trace_id ??
            traceRes.traces[0].trace_id;
          const exists = traceRes.traces.some((t) => t.trace_id === targetId);
          const detail = await getTrace(
            exists ? targetId : traceRes.traces[0].trace_id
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
    },
    [selectedTrace?.trace_id]
  );

  useEffect(() => {
    void loadAll();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const steps: TraceStep[] = useMemo(
    () => selectedTrace?.steps ?? [],
    [selectedTrace]
  );

  // Replay timer respecting playback speed
  useEffect(() => {
    if (!playing || steps.length === 0) return;
    const intervalMs = Math.max(250, Math.round(1100 / speed));
    const timer = window.setInterval(() => {
      setSelectedStepIdx((prev) => {
        if (prev >= steps.length - 1) {
          setPlaying(false);
          return prev;
        }
        return prev + 1;
      });
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [playing, speed, steps.length]);

  async function handleRunLiveQuery(event?: FormEvent) {
    event?.preventDefault();
    const q = liveQuery.trim();
    if (!q || runningLive) return;

    setRunningLive(true);
    setPlaying(false);
    setError("");
    try {
      await sendChatMessage({ message: q });
      const traceRes = await listTraces();
      setTraces(traceRes.traces);
      if (traceRes.traces.length > 0) {
        const newest = await getTrace(traceRes.traces[0].trace_id);
        setSelectedTrace(newest);
        setSelectedStepIdx(0);
        setExpandedChunkId(null);
        setPlaying(true);
      }
      const [analyticsRes, healthRes] = await Promise.all([
        getAiAnalytics(),
        getSystemHealth(),
      ]);
      setAnalytics(analyticsRes);
      setHealth(healthRes);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : "Live execution failed. Ensure FastAPI and Ollama are running."
      );
    } finally {
      setRunningLive(false);
    }
  }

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
  const slowestStep = useMemo(() => {
    if (steps.length === 0) return null;
    return steps.reduce((a, b) => (b.duration_ms > a.duration_ms ? b : a));
  }, [steps]);

  const ragCandidates: RagCandidate[] = selectedTrace?.rag?.candidates ?? [];
  const selectedChunkCount = ragCandidates.filter(
    (c) => c.status === "selected"
  ).length;
  const contextPreview =
    typeof selectedTrace?.context_assembly?.context_preview === "string"
      ? selectedTrace.context_assembly.context_preview
      : "";

  return (
    <div className="mx-auto max-w-7xl space-y-5 p-5 lg:p-6">
      {/* Header + Mode Switch */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h2 className="text-xl font-semibold tracking-tight text-slate-900">
            Live AI Execution Pipeline
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Submit a real query or replay any recorded trace to inspect LangGraph
            nodes, MCP calls, RAG chunks, and Ollama generation.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5">
            <button
              type="button"
              onClick={() => setMode("live")}
              className={cn(
                "rounded-md px-3 py-1.5 text-xs font-medium transition-colors",
                mode === "live"
                  ? "bg-white text-teal-800 shadow-xs"
                  : "text-slate-600 hover:text-slate-900"
              )}
            >
              Live Execution
            </button>
            <button
              type="button"
              onClick={() => setMode("replay")}
              className={cn(
                "rounded-md px-3 py-1.5 text-xs font-medium transition-colors",
                mode === "replay"
                  ? "bg-white text-teal-800 shadow-xs"
                  : "text-slate-600 hover:text-slate-900"
              )}
            >
              Trace Replay
            </button>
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
          </Button>
        </div>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      {/* Mode A: Live Query Runner / Mode B: Historical Trace Selector */}
      <Card>
        <CardContent className="p-4">
          {mode === "live" ? (
            <div className="space-y-2.5">
              <form
                onSubmit={(e) => void handleRunLiveQuery(e)}
                className="flex flex-col gap-2 sm:flex-row"
              >
                <Input
                  value={liveQuery}
                  onChange={(e) => setLiveQuery(e.target.value)}
                  placeholder="Enter a real query to trace live…"
                  disabled={runningLive}
                  className="h-10 flex-1"
                />
                <Button
                  type="submit"
                  size="lg"
                  variant="primary"
                  loading={runningLive}
                  disabled={!liveQuery.trim()}
                >
                  {runningLive ? (
                    "Executing…"
                  ) : (
                    <>
                      <Send className="h-4 w-4" />
                      Run Live Trace
                    </>
                  )}
                </Button>
              </form>
              <div className="flex flex-wrap gap-1.5">
                {DEMO_PROMPTS.map((p) => (
                  <button
                    key={p}
                    type="button"
                    disabled={runningLive}
                    onClick={() => setLiveQuery(p)}
                    className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] text-slate-600 transition-colors hover:border-teal-300 hover:bg-teal-50 hover:text-teal-800"
                  >
                    {p}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
              <label
                htmlFor="replay-select"
                className="text-xs font-semibold uppercase tracking-wider text-slate-500 shrink-0"
              >
                Trace
              </label>
              <select
                id="replay-select"
                value={selectedTrace?.trace_id ?? ""}
                onChange={(e) => void handleSelectTrace(e.target.value)}
                className="flex h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/20"
              >
                {traces.map((t) => (
                  <option key={t.trace_id} value={t.trace_id}>
                    [{t.intent ?? "unknown"}] {t.user_message.slice(0, 72)} (
                    {t.total_duration_ms} ms) — #{t.trace_id}
                  </option>
                ))}
              </select>
            </div>
          )}
        </CardContent>
      </Card>

      <Tabs
        value={tab}
        onChange={setTab}
        options={[
          {
            value: "pipeline",
            label: "Animated Pipeline",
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
        <Skeleton className="h-80 w-full rounded-xl" />
      ) : tab === "pipeline" ? (
        runningLive ? (
          <Card className="border-blue-200 bg-blue-50/40">
            <CardContent className="flex flex-col items-center justify-center gap-3 py-16 text-center">
              <Loader2 className="h-8 w-8 animate-spin text-blue-600" />
              <p className="text-sm font-semibold text-blue-950">
                Executing live query through ClinicFlow AI backend…
              </p>
              <p className="max-w-md text-xs text-blue-800">
                &ldquo;{liveQuery}&rdquo; — LangGraph, MCP, ChromaDB, and Ollama
                spans will appear automatically when completed.
              </p>
            </CardContent>
          </Card>
        ) : !selectedTrace ? (
          <EmptyState
            icon={<Activity className="h-5 w-5" />}
            title="Ready to trace"
            description="Click Run Live Trace above to execute a real query through the backend and watch every pipeline stage animate."
          />
        ) : (
          <div className="space-y-5">
            {/* Compact performance strip */}
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <Badge variant={selectedTrace.status === "ok" ? "success" : "danger"}>
                {selectedTrace.status}
              </Badge>
              <Badge variant="brand">{selectedTrace.intent ?? "unknown"}</Badge>
              <Badge variant="outline" className="font-mono tabular-nums">
                Total: {selectedTrace.total_duration_ms} ms
              </Badge>
              <Badge variant="outline" className="tabular-nums">
                Stages: {steps.length}
              </Badge>
              {selectedTrace.rag && (
                <Badge variant="outline" className="tabular-nums">
                  Chunks: {selectedChunkCount}/{ragCandidates.length} selected
                </Badge>
              )}
              {slowestStep && (
                <Badge variant="warning" className="font-mono tabular-nums">
                  Slowest: {slowestStep.name} ({slowestStep.duration_ms} ms)
                </Badge>
              )}
              <Badge variant="outline" className="font-mono text-[10px]">
                #{selectedTrace.trace_id}
              </Badge>
            </div>

            {/* Dominant Animated Pipeline Canvas */}
            <Card className="border-slate-200 bg-slate-950 text-white shadow-lg">
              <CardHeader className="flex-row flex-wrap items-center justify-between gap-3 border-slate-800">
                <div className="min-w-0">
                  <CardTitle className="text-white">
                    Execution Pipeline Canvas
                  </CardTitle>
                  <p className="mt-0.5 truncate text-xs text-slate-400">
                    Query: &ldquo;{selectedTrace.user_message}&rdquo;
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-1.5">
                  <select
                    aria-label="Playback speed"
                    value={speed}
                    onChange={(e) => setSpeed(Number(e.target.value))}
                    className="h-8 rounded-lg border border-slate-700 bg-slate-900 px-2 text-[11px] font-medium text-slate-200"
                  >
                    <option value={0.5}>0.5x</option>
                    <option value={1}>1x</option>
                    <option value={2}>2x</option>
                  </select>
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={selectedStepIdx <= 0}
                    onClick={() => {
                      setPlaying(false);
                      setSelectedStepIdx((p) => Math.max(0, p - 1));
                    }}
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    size="sm"
                    variant="primary"
                    onClick={() => setPlaying((p) => !p)}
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
                  >
                    <ChevronRight className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="text-slate-300 hover:bg-slate-800 hover:text-white"
                    onClick={() => {
                      setPlaying(false);
                      setSelectedStepIdx(0);
                    }}
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </CardHeader>

              <CardContent className="overflow-x-auto py-8">
                <div className="flex items-center min-w-max px-2">
                  {steps.map((step, idx) => {
                    const isActive = idx === selectedStepIdx;
                    const isPast = idx < selectedStepIdx;
                    const isError = step.status === "error";
                    return (
                      <div
                        key={`canvas-${step.name}-${idx}`}
                        className="flex items-center"
                      >
                        <button
                          type="button"
                          onClick={() => {
                            setPlaying(false);
                            setSelectedStepIdx(idx);
                          }}
                          className={cn(
                            "flex w-44 flex-col items-start rounded-xl border px-3.5 py-3 text-left transition-all duration-200",
                            isError
                              ? "border-rose-500 bg-rose-950/70 text-rose-100"
                              : isActive
                                ? "border-teal-400 bg-teal-950/80 text-white shadow-[0_0_20px_rgba(45,212,191,0.3)] scale-[1.03]"
                                : isPast
                                  ? "border-emerald-500/60 bg-emerald-950/40 text-emerald-100"
                                  : "border-slate-700 bg-slate-900 text-slate-300 hover:border-slate-500"
                          )}
                        >
                          <div className="flex w-full items-center justify-between">
                            <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                              {step.stage ?? "step"} #{idx + 1}
                            </span>
                            {isError ? (
                              <XCircle className="h-3.5 w-3.5 text-rose-400" />
                            ) : isActive ? (
                              <span className="h-2 w-2 rounded-full bg-teal-400 animate-ping" />
                            ) : isPast ? (
                              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                            ) : (
                              <span className="h-2 w-2 rounded-full bg-slate-600" />
                            )}
                          </div>
                          <span className="mt-1.5 w-full truncate text-xs font-semibold">
                            {step.name}
                          </span>
                          <span className="mt-1 font-mono text-[10px] tabular-nums text-teal-300">
                            {step.duration_ms} ms
                          </span>
                        </button>

                        {idx < steps.length - 1 && (
                          <svg
                            width="44"
                            height="18"
                            viewBox="0 0 44 18"
                            className="shrink-0"
                            aria-hidden="true"
                          >
                            <line
                              x1="0"
                              y1="9"
                              x2="34"
                              y2="9"
                              stroke={
                                idx < selectedStepIdx
                                  ? "#2dd4bf"
                                  : idx === selectedStepIdx
                                    ? "#38bdf8"
                                    : "#334155"
                              }
                              strokeWidth="2"
                              className={
                                idx === selectedStepIdx || idx < selectedStepIdx
                                  ? "cf-edge-animated"
                                  : ""
                              }
                            />
                            <polygon
                              points="34,4 43,9 34,14"
                              fill={
                                idx < selectedStepIdx
                                  ? "#2dd4bf"
                                  : idx === selectedStepIdx
                                    ? "#38bdf8"
                                    : "#334155"
                              }
                            />
                          </svg>
                        )}
                      </div>
                    );
                  })}
                </div>
              </CardContent>
            </Card>

            {/* Visual RAG Chunk Flow Tiles (Only for RAG traces) */}
            {selectedTrace.rag && (
              <Card>
                <CardHeader className="flex-row flex-wrap items-center justify-between gap-2">
                  <CardTitle className="flex items-center gap-2">
                    <FileText className="h-4 w-4 text-violet-600" />
                    RAG Chunk Flow — {selectedTrace.rag.retrieval_method} (
                    {selectedTrace.rag.embedding_model})
                  </CardTitle>
                  <div className="flex items-center gap-2 text-[11px]">
                    <Badge variant="outline">
                      BM25/RRF:{" "}
                      {selectedTrace.rag.hybrid_used
                        ? "Executed"
                        : "Not executed"}
                    </Badge>
                    <Badge variant="outline">
                      Reranker:{" "}
                      {selectedTrace.rag.reranker_model ?? "Not executed"}
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                    {ragCandidates.map((c) => {
                      const selected = c.status === "selected";
                      const expanded = expandedChunkId === c.chunk_id;
                      return (
                        <button
                          key={c.chunk_id}
                          type="button"
                          onClick={() =>
                            setExpandedChunkId(expanded ? null : c.chunk_id)
                          }
                          className={cn(
                            "rounded-xl border p-3.5 text-left transition-all",
                            selected
                              ? "border-emerald-300 bg-emerald-50/70"
                              : "border-slate-200 bg-slate-50 opacity-75"
                          )}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-semibold text-slate-900">
                              #{c.rank} {c.document_id} · p.{c.page_number ?? "?"}
                            </span>
                            <Badge variant={selected ? "success" : "neutral"}>
                              {selected ? "Selected" : "Rejected"}
                            </Badge>
                          </div>
                          <p className="mt-1 font-mono text-[10px] text-slate-500">
                            score: {c.vector_score ?? "—"} · {c.chunk_id}
                          </p>
                          <p
                            className={cn(
                              "mt-2 text-xs leading-relaxed text-slate-700",
                              expanded ? "whitespace-pre-wrap" : "line-clamp-3"
                            )}
                          >
                            {c.text}
                          </p>
                        </button>
                      );
                    })}
                  </div>

                  {contextPreview && (
                    <div className="rounded-xl border border-teal-200 bg-teal-50/40 p-3.5">
                      <div className="mb-1.5 flex items-center justify-between">
                        <span className="text-xs font-semibold text-teal-900">
                          Context Passed → Ollama ({selectedTrace.rag.context_size_chars ?? contextPreview.length} chars)
                        </span>
                        <button
                          type="button"
                          onClick={() => void handleCopyContext(contextPreview)}
                          className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:underline"
                        >
                          {copiedContext ? (
                            <>
                              <Check className="h-3.5 w-3.5" />
                              Copied
                            </>
                          ) : (
                            <>
                              <Copy className="h-3.5 w-3.5" />
                              Copy
                            </>
                          )}
                        </button>
                      </div>
                      <pre className="max-h-40 overflow-auto whitespace-pre-wrap rounded-lg bg-white p-2.5 font-mono text-[11px] text-slate-700 border border-teal-100">
                        {contextPreview}
                      </pre>
                    </div>
                  )}
                </CardContent>
              </Card>
            )}

            {/* Selected Stage Detail + Final Response + MCP */}
            <div className="grid gap-5 lg:grid-cols-3">
              <Card className="lg:col-span-2">
                <CardHeader className="flex-row items-center justify-between">
                  <div>
                    <CardTitle>
                      {activeStep
                        ? `Stage #${selectedStepIdx + 1}: ${activeStep.name}`
                        : "Stage Details"}
                    </CardTitle>
                    {activeStep && (
                      <p className="mt-0.5 text-xs text-slate-500">
                        {formatDateTime(activeStep.timestamp)} ·{" "}
                        {activeStep.duration_ms} ms
                      </p>
                    )}
                  </div>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => setShowRawJson((p) => !p)}
                  >
                    {showRawJson ? "Hide JSON" : "Raw JSON"}
                  </Button>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  {activeStep?.error && (
                    <Alert variant="error" title="Stage error">
                      {activeStep.error}
                    </Alert>
                  )}
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                      <p className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                        Input
                      </p>
                      <pre className="max-h-44 overflow-auto whitespace-pre-wrap font-mono text-[11px] text-slate-700">
                        {activeStep?.input_summary != null
                          ? JSON.stringify(activeStep.input_summary, null, 2)
                          : "—"}
                      </pre>
                    </div>
                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                      <p className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                        Output
                      </p>
                      <pre className="max-h-44 overflow-auto whitespace-pre-wrap font-mono text-[11px] text-slate-700">
                        {activeStep?.output_summary != null
                          ? JSON.stringify(activeStep.output_summary, null, 2)
                          : "—"}
                      </pre>
                    </div>
                  </div>
                  {showRawJson && activeStep && (
                    <pre className="max-h-56 overflow-auto rounded-lg bg-slate-950 p-3 font-mono text-[11px] text-slate-100">
                      {JSON.stringify(activeStep, null, 2)}
                    </pre>
                  )}
                  {selectedTrace.response && (
                    <div className="rounded-lg border border-emerald-200 bg-emerald-50/50 p-3">
                      <p className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-emerald-800">
                        Final Assistant Answer
                      </p>
                      <p className="whitespace-pre-wrap leading-relaxed text-slate-800">
                        {selectedTrace.response}
                      </p>
                    </div>
                  )}
                </CardContent>
              </Card>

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
                      No MCP tools were invoked for this query.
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
        </div>
      )}
    </div>
  );
}
