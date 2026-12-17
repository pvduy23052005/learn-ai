"use client";

import { useState, type ComponentPropsWithoutRef } from "react";
import { AlertCircle, Bot, Check, Copy, User } from "lucide-react";
import ReactMarkdown, { type ExtraProps } from "react-markdown";
import remarkGfm from "remark-gfm";
import { AgentStepsPanel } from "@/components/chat/agent-steps-panel";
import { cn } from "@/lib/utils";
import type { ChatMessage } from "@/types/chat";

const TIME_FORMATTER = new Intl.DateTimeFormat("vi-VN", {
  hour: "2-digit",
  minute: "2-digit",
});

function formatMessageTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return TIME_FORMATTER.format(date);
}

function SafeLink({
  href,
  children,
  ...props
}: ComponentPropsWithoutRef<"a"> & ExtraProps) {
  const safeHref =
    href && /^(https?:|mailto:)/i.test(href.trim()) ? href.trim() : undefined;

  if (!safeHref) {
    return <span>{children}</span>;
  }

  const anchorProps = { ...props };
  delete anchorProps.node;

  return (
    <a
      href={safeHref}
      target="_blank"
      rel="noopener noreferrer"
      className="font-medium text-green-700 underline underline-offset-2 hover:text-emerald-600"
      {...anchorProps}
    >
      {children}
    </a>
  );
}

export function MessageItem({ message }: { message: ChatMessage }) {
  const [copied, setCopied] = useState(false);
  const isUser = message.role === "user";
  const timeLabel = formatMessageTime(message.createdAt);

  if (isUser) {
    return (
      <div className="flex flex-col items-end gap-1">
        <div className="flex w-full items-end justify-end gap-2.5">
          <div className="max-w-[82%] rounded-2xl rounded-br-sm bg-gradient-to-br from-green-600 to-emerald-500 px-4 py-2.5 text-sm leading-relaxed text-white shadow-sm whitespace-pre-wrap break-words">
            {message.content}
          </div>
          <div className="flex size-8 shrink-0 items-center justify-center rounded-full border border-green-200 bg-green-50 text-green-700">
            <User className="size-4" />
          </div>
        </div>
        {timeLabel && (
          <span className="pr-11 text-[10px] text-muted-foreground">
            {timeLabel}
          </span>
        )}
      </div>
    );
  }

  const hasSteps = Boolean(message.steps && message.steps.length > 0);
  const hasRunningStep = Boolean(
    message.steps?.some((step) => step.status === "running"),
  );
  const showTypingDots =
    message.isStreaming && !message.content && !hasRunningStep;
  const canCopy = !message.isStreaming && Boolean(message.content.trim());

  const handleCopy = async () => {
    if (!canCopy) return;
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Ignore clipboard write failure in unsupported environments
    }
  };

  return (
    <div className="flex items-start gap-2.5">
      <div className="flex size-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-green-600 to-emerald-500 text-white shadow-xs">
        <Bot className="size-4" />
      </div>

      <div className="min-w-0 max-w-[85%]">
        <div
          className={cn(
            "rounded-2xl rounded-tl-sm border px-4 py-3 shadow-xs",
            message.isError
              ? "border-red-300 bg-red-50/80 text-red-900"
              : "border-green-200/90 bg-white text-foreground",
          )}
        >
          {hasSteps && message.steps && (
            <AgentStepsPanel
              steps={message.steps}
              isStreaming={message.isStreaming}
            />
          )}

          {showTypingDots ? (
            <div
              className="flex items-center gap-1.5 py-1"
              aria-label="Agent đang suy nghĩ"
            >
              <span className="size-2 animate-bounce rounded-full bg-green-600 [animation-delay:-0.3s]" />
              <span className="size-2 animate-bounce rounded-full bg-emerald-500 [animation-delay:-0.15s]" />
              <span className="size-2 animate-bounce rounded-full bg-green-400" />
            </div>
          ) : (
            (message.content || message.isError) && (
              <div className="chat-markdown text-sm leading-relaxed break-words">
                {message.isError && (
                  <div className="mb-1 flex items-center gap-1.5 font-medium text-red-700">
                    <AlertCircle className="size-4 shrink-0" />
                    <span>Đã xảy ra lỗi</span>
                  </div>
                )}
                <ReactMarkdown
                  remarkPlugins={[remarkGfm]}
                  components={{ a: SafeLink }}
                >
                  {message.content}
                </ReactMarkdown>
                {message.isStreaming && (
                  <span className="ml-1 inline-block size-2 animate-pulse rounded-full bg-emerald-500 align-middle" />
                )}
              </div>
            )
          )}
        </div>

        {(timeLabel || canCopy) && (
          <div className="mt-1 flex items-center gap-2 pl-1 text-[10px] text-muted-foreground">
            {timeLabel && <span>{timeLabel}</span>}
            {canCopy && (
              <button
                type="button"
                onClick={handleCopy}
                className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] text-muted-foreground transition-colors hover:bg-green-50 hover:text-green-900"
              >
                {copied ? (
                  <>
                    <Check className="size-3 text-emerald-600" />
                    <span className="text-emerald-700">Đã sao chép</span>
                  </>
                ) : (
                  <>
                    <Copy className="size-3" />
                    <span>Sao chép</span>
                  </>
                )}
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
