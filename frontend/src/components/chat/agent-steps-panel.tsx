"use client";

import { useState } from "react";
import {
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Loader2,
  Wrench,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { AgentToolStep } from "@/types/chat";

interface AgentStepsPanelProps {
  steps: AgentToolStep[];
  isStreaming?: boolean;
}

const TOOL_LABELS: Record<string, string> = {
  search_documents: "Tìm kiếm tài liệu",
  list_documents: "Liệt kê tài liệu",
  get_document_detail: "Đọc chi tiết tài liệu",
};

function getFriendlyToolLabel(toolName: string): string {
  return TOOL_LABELS[toolName] ?? toolName;
}

function formatArguments(args: Record<string, unknown>): string {
  try {
    return JSON.stringify(args, null, 2);
  } catch {
    return String(args);
  }
}

export function AgentStepsPanel({
  steps,
  isStreaming = false,
}: AgentStepsPanelProps) {
  const [manualOpen, setManualOpen] = useState<boolean | null>(null);

  if (steps.length === 0) return null;

  const runningStep = [...steps]
    .reverse()
    .find((step) => step.status === "running");
  const hasRunning = Boolean(runningStep) && isStreaming;
  const isOpen = manualOpen ?? hasRunning;

  const summaryText = hasRunning && runningStep
    ? `Bước ${runningStep.step} · Đang ${getFriendlyToolLabel(runningStep.toolName).toLowerCase()}...`
    : `Đã thực hiện ${steps.length} bước tra cứu`;

  return (
    <div className="mb-2.5 overflow-hidden rounded-xl border border-green-200/90 bg-green-50/55">
      <button
        type="button"
        onClick={() => setManualOpen((prev) => !(prev ?? hasRunning))}
        aria-expanded={isOpen}
        className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-xs transition-colors hover:bg-green-100/60"
      >
        <div className="flex min-w-0 items-center gap-2">
          {hasRunning ? (
            <Loader2 className="size-3.5 shrink-0 animate-spin text-emerald-600" />
          ) : (
            <CheckCircle2 className="size-3.5 shrink-0 text-green-600" />
          )}
          <span className="truncate font-medium text-green-950">
            {summaryText}
          </span>
        </div>

        <span className="flex shrink-0 items-center gap-1 text-[11px] text-green-700">
          <span>{isOpen ? "Thu gọn" : "Chi tiết"}</span>
          {isOpen ? (
            <ChevronDown className="size-3.5" />
          ) : (
            <ChevronRight className="size-3.5" />
          )}
        </span>
      </button>

      {isOpen && (
        <div className="space-y-2 border-t border-green-200/70 bg-white/80 p-2.5">
          {steps.map((step) => {
            const stepRunning = step.status === "running" && isStreaming;
            const hasArgs = Object.keys(step.arguments).length > 0;
            return (
              <div
                key={step.id}
                className="rounded-lg border border-green-100 bg-green-50/40 p-2.5 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-1.5">
                  <div className="flex items-center gap-1.5">
                    <Badge
                      variant="secondary"
                      className="border border-green-200 bg-white px-1.5 py-0 text-[10px] font-semibold text-green-700"
                    >
                      Bước {step.step}
                    </Badge>
                    <span className="font-medium text-foreground">
                      {getFriendlyToolLabel(step.toolName)}
                    </span>
                    <code className="rounded bg-green-100/80 px-1.5 py-0.5 font-mono text-[10px] text-green-900">
                      {step.toolName}
                    </code>
                  </div>

                  <span
                    className={cn(
                      "inline-flex items-center gap-1 text-[11px]",
                      stepRunning ? "text-emerald-600" : "text-green-700",
                    )}
                  >
                    {stepRunning ? (
                      <>
                        <Loader2 className="size-3 animate-spin" />
                        <span>Đang chạy</span>
                      </>
                    ) : (
                      <>
                        <Wrench className="size-3" />
                        <span>Xong</span>
                      </>
                    )}
                  </span>
                </div>

                {hasArgs && (
                  <div className="mt-2">
                    <div className="mb-1 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
                      Tham số
                    </div>
                    <pre className="max-h-24 overflow-auto rounded-md border border-green-100 bg-white px-2 py-1.5 font-mono text-[11px] text-green-950">
                      {formatArguments(step.arguments)}
                    </pre>
                  </div>
                )}

                {step.outputPreview && (
                  <div className="mt-2">
                    <div className="mb-1 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
                      Kết quả xem trước
                    </div>
                    <pre className="max-h-36 overflow-auto whitespace-pre-wrap break-words rounded-md border border-green-100 bg-white px-2 py-1.5 font-mono text-[11px] text-foreground/90">
                      {step.outputPreview}
                    </pre>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
