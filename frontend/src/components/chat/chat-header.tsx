"use client";

import { Flame, RotateCcw } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

interface ChatHeaderProps {
  documentCount: number;
  canClear: boolean;
  onClearChat: () => void;
}

export function ChatHeader({
  documentCount,
  canClear,
  onClearChat,
}: ChatHeaderProps) {
  return (
    <header className="sticky top-0 z-10 border-b border-orange-200/80 bg-white/95 backdrop-blur-sm">
      <div className="mx-auto flex max-w-4xl items-center justify-between gap-3 px-4 py-3">
        <div className="flex items-center gap-3">
          <div className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-red-600 to-orange-500 text-white shadow-sm">
            <Flame className="size-5" />
          </div>
          <div>
            <h1 className="text-base font-semibold tracking-tight text-foreground">
              Trợ lý AI Tài liệu
            </h1>
            <p className="text-xs text-muted-foreground">
              Tải tài liệu lên và đặt câu hỏi trực tiếp
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Badge
            variant="secondary"
            className="border border-orange-200 bg-orange-50 text-orange-800"
          >
            {documentCount} tài liệu
          </Badge>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onClearChat}
            disabled={!canClear}
            className="border-orange-200 text-red-700 hover:bg-orange-50 hover:text-red-800"
          >
            <RotateCcw className="size-3.5" />
            <span className="hidden sm:inline">Hội thoại mới</span>
          </Button>
        </div>
      </div>
    </header>
  );
}
