"use client";

import type { ComponentPropsWithoutRef } from "react";
import { AlertCircle, BookOpen, Bot, User } from "lucide-react";
import ReactMarkdown, { type ExtraProps } from "react-markdown";
import remarkGfm from "remark-gfm";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { ChatMessage } from "@/types/chat";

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
      className="font-medium text-red-600 underline underline-offset-2 hover:text-orange-600"
      {...anchorProps}
    >
      {children}
    </a>
  );
}

export function MessageItem({ message }: { message: ChatMessage }) {
  const isUser = message.role === "user";

  if (isUser) {
    return (
      <div className="flex items-end justify-end gap-2.5">
        <div className="max-w-[82%] rounded-2xl rounded-br-sm bg-gradient-to-br from-red-600 to-orange-500 px-4 py-2.5 text-sm leading-relaxed text-white shadow-sm whitespace-pre-wrap break-words">
          {message.content}
        </div>
        <div className="flex size-8 shrink-0 items-center justify-center rounded-full border border-orange-200 bg-orange-50 text-red-600">
          <User className="size-4" />
        </div>
      </div>
    );
  }

  const showTypingDots = message.isStreaming && !message.content;

  return (
    <div className="flex items-start gap-2.5">
      <div className="flex size-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-red-600 to-orange-500 text-white shadow-xs">
        <Bot className="size-4" />
      </div>

      <div
        className={cn(
          "max-w-[85%] rounded-2xl rounded-tl-sm border px-4 py-3 shadow-xs",
          message.isError
            ? "border-red-300 bg-red-50/80 text-red-900"
            : "border-orange-200/90 bg-white text-foreground",
        )}
      >
        {showTypingDots ? (
          <div
            className="flex items-center gap-1.5 py-1"
            aria-label="Đang trả lời"
          >
            <span className="size-2 animate-bounce rounded-full bg-red-500 [animation-delay:-0.3s]" />
            <span className="size-2 animate-bounce rounded-full bg-orange-500 [animation-delay:-0.15s]" />
            <span className="size-2 animate-bounce rounded-full bg-red-400" />
          </div>
        ) : (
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
              <span className="ml-1 inline-block size-2 animate-pulse rounded-full bg-orange-500 align-middle" />
            )}
          </div>
        )}

        {message.sources && message.sources.length > 0 && (
          <div className="mt-3 border-t border-orange-100 pt-2.5">
            <div className="mb-1.5 flex items-center gap-1 text-[11px] font-medium text-orange-800">
              <BookOpen className="size-3.5 text-red-600" />
              <span>Nguồn tham khảo</span>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {message.sources.map((src) => (
                <Badge
                  key={`${src.doc_id}-${src.content_hash}-${src.chunk_index}`}
                  variant="secondary"
                  title={src.content}
                  className="border border-orange-200 bg-orange-50/90 text-[11px] font-normal text-orange-900"
                >
                  <span className="max-w-36 truncate font-medium text-red-700">
                    {src.filename}
                  </span>
                  {src.section && (
                    <span className="max-w-28 truncate text-orange-700">
                      · {src.section}
                    </span>
                  )}
                  <span className="text-orange-600">
                    {Math.round(src.score * 100)}%
                  </span>
                </Badge>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
