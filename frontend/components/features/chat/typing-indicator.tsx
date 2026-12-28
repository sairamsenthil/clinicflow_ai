import { Sparkles } from "lucide-react";

export function TypingIndicator() {
  return (
    <div className="flex items-start gap-3">
      <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-teal-50 text-teal-700 ring-1 ring-inset ring-teal-200/80">
        <Sparkles className="h-3.5 w-3.5" />
      </div>
      <div className="inline-flex items-center gap-2 rounded-2xl rounded-tl-sm border border-slate-200/80 bg-white px-4 py-3 shadow-xs">
        <span className="text-xs font-medium text-slate-500">Thinking</span>
        <span className="inline-flex items-center gap-1" aria-hidden="true">
          <span className="cf-typing-dot h-1.5 w-1.5 rounded-full bg-teal-500" />
          <span className="cf-typing-dot h-1.5 w-1.5 rounded-full bg-teal-500" />
          <span className="cf-typing-dot h-1.5 w-1.5 rounded-full bg-teal-500" />
        </span>
      </div>
    </div>
  );
}
