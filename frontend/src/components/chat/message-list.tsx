"use client";

import { useEffect, useRef } from "react";
import { Loader2, MessageSquareText, Sparkles } from "lucide-react";
import { ScrollArea } from "@/components/ui/scroll-area";
import { MessageItem } from "@/components/chat/message-item";
import type { ChatMessage } from "@/types/chat";

const QUICK_PROMPTS = [
  "Hệ thống hiện có những tài liệu nào?",
  "Tóm tắt nội dung chính trong các tài liệu hiện có",
  "Liệt kê các điểm quan trọng cần lưu ý",
];

interface MessageListProps {
  messages: ChatMessage[];
  isLoading?: boolean;
  onSelectPrompt: (prompt: string) => void;
}

export function MessageList({
  messages,
  isLoading = false,
  onSelectPrompt,
}: MessageListProps) {
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const isStreaming = messages.some((msg) => msg.isStreaming);

  useEffect(() => {
    if (isLoading) return;
    bottomRef.current?.scrollIntoView({
      behavior: isStreaming ? "auto" : "smooth",
    });
  }, [messages, isStreaming, isLoading]);

  return (
    <ScrollArea className="min-h-0 flex-1">
      <div className="mx-auto flex max-w-4xl flex-col gap-4 px-4 py-6">
        {isLoading ? (
          <div className="space-y-4 py-4">
            <div className="flex items-center justify-center gap-2 text-xs text-muted-foreground">
              <Loader2 className="size-4 animate-spin text-emerald-600" />
              <span>Đang tải lịch sử hội thoại...</span>
            </div>
            <div className="flex justify-end">
              <div className="h-11 w-56 animate-pulse rounded-2xl rounded-br-sm bg-green-100/80" />
            </div>
            <div className="flex items-start gap-2.5">
              <div className="size-8 shrink-0 animate-pulse rounded-full bg-green-200/80" />
              <div className="h-24 w-3/4 animate-pulse rounded-2xl rounded-tl-sm border border-green-100 bg-white/80" />
            </div>
            <div className="flex justify-end">
              <div className="h-10 w-44 animate-pulse rounded-2xl rounded-br-sm bg-green-100/70" />
            </div>
          </div>
        ) : messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-14 text-center">
            <div className="mb-4 flex size-14 items-center justify-center rounded-2xl bg-gradient-to-br from-green-600 to-emerald-500 text-white shadow-md">
              <MessageSquareText className="size-7" />
            </div>
            <h2 className="text-lg font-semibold text-foreground">
              Trợ lý AI Agent sẵn sàng hỗ trợ
            </h2>
            <p className="mt-1 max-w-md text-sm text-muted-foreground">
              Agent tự động lập kế hoạch tra cứu kho tài liệu và lưu giữ lịch
              sử hội thoại dài hạn để bạn tiếp tục bất kỳ lúc nào.
            </p>

            <div className="mt-6 flex flex-wrap justify-center gap-2">
              {QUICK_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => onSelectPrompt(prompt)}
                  className="inline-flex items-center gap-1.5 rounded-full border border-green-200 bg-white px-3.5 py-2 text-xs font-medium text-green-900 shadow-xs transition-all hover:border-green-400 hover:bg-green-50 hover:text-green-700"
                >
                  <Sparkles className="size-3.5 text-emerald-600" />
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((message) => (
            <MessageItem key={message.id} message={message} />
          ))
        )}
        <div ref={bottomRef} />
      </div>
    </ScrollArea>
  );
}
