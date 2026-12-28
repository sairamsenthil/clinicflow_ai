"use client";

import { ArrowUpRight, Sparkles } from "lucide-react";
import { CHAT_STARTER_PROMPTS, CLINIC_NAME } from "@/lib/constants";

export function ChatEmptyState({
  onSelectPrompt,
}: {
  onSelectPrompt: (prompt: string) => void;
}) {
  return (
    <div className="mx-auto flex h-full max-w-2xl flex-col items-center justify-center px-4 py-10 text-center">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-50 text-teal-700 ring-1 ring-inset ring-teal-200/80 shadow-xs">
        <Sparkles className="h-5 w-5" />
      </div>
      <h2 className="text-xl font-semibold tracking-tight text-slate-900">
        How can I help you today?
      </h2>
      <p className="mt-1.5 max-w-md text-sm text-slate-500">
        I am your AI receptionist for {CLINIC_NAME}. Ask about clinic policies,
        specialists, timings, or appointment scheduling.
      </p>

      <div className="mt-7 grid w-full gap-2.5 sm:grid-cols-2">
        {CHAT_STARTER_PROMPTS.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => onSelectPrompt(item.prompt)}
            className="group flex flex-col items-start rounded-xl border border-slate-200/90 bg-white p-3.5 text-left shadow-xs transition-all duration-150 hover:border-teal-300 hover:bg-teal-50/40"
          >
            <div className="flex w-full items-center justify-between gap-2">
              <span className="text-xs font-semibold text-slate-900 group-hover:text-teal-800">
                {item.label}
              </span>
              <ArrowUpRight className="h-3.5 w-3.5 text-slate-400 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-teal-700" />
            </div>
            <span className="mt-1 text-[11px] leading-relaxed text-slate-500">
              {item.description}
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}
