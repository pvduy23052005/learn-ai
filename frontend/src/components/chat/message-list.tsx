"use client";

import { useEffect, useRef } from "react";
import { MessageSquareText, Sparkles } from "lucide-react";
import { ScrollArea } from "@/components/ui/scroll-area";
import { MessageItem } from "@/components/chat/message-item";
import type { ChatMessage } from "@/types/chat";

const QUICK_PROMPTS = [
  "Tóm tắt nội dung chính của tài liệu vừa tải lên",
  "Liệt kê các điểm quan trọng cần lưu ý",
  "Giải thích các thuật ngữ chính trong tài liệu",
];

interface MessageListProps {
  messages: ChatMessage[];
  onSelectPrompt: (prompt: string) => void;
}

export function MessageList({ messages, onSelectPrompt }: MessageListProps) {
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const isStreaming = messages.some((msg) => msg.isStreaming);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({
      behavior: isStreaming ? "auto" : "smooth",
    });
  }, [messages, isStreaming]);

  return (
    <ScrollArea className="min-h-0 flex-1">
      <div className="mx-auto flex max-w-4xl flex-col gap-4 px-4 py-6">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-14 text-center">
            <div className="mb-4 flex size-14 items-center justify-center rounded-2xl bg-gradient-to-br from-red-600 to-orange-500 text-white shadow-md">
              <MessageSquareText className="size-7" />
            </div>
            <h2 className="text-lg font-semibold text-foreground">
              Sẵn sàng trả lời câu hỏi của bạn
            </h2>
            <p className="mt-1 max-w-md text-sm text-muted-foreground">
              Tải lên file PDF, DOCX, TXT hoặc Markdown bằng nút đính kèm hoặc
              kéo thả vào khung nhập bên dưới.
            </p>

            <div className="mt-6 flex flex-wrap justify-center gap-2">
              {QUICK_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => onSelectPrompt(prompt)}
                  className="inline-flex items-center gap-1.5 rounded-full border border-orange-200 bg-white px-3.5 py-2 text-xs font-medium text-orange-900 shadow-xs transition-all hover:border-red-400 hover:bg-orange-50 hover:text-red-700"
                >
                  <Sparkles className="size-3.5 text-orange-500" />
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
