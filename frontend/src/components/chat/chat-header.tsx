"use client";

import {
  Database,
  FileText,
  Leaf,
  PanelLeft,
  Plus,
  Sparkles,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface ChatHeaderProps {
  conversationTitle: string | null;
  hasActiveConversation: boolean;
  documentCount: number;
  showDocuments: boolean;
  canStartNew: boolean;
  onToggleSidebar: () => void;
  onToggleDocuments: () => void;
  onNewConversation: () => void;
}

export function ChatHeader({
  conversationTitle,
  hasActiveConversation,
  documentCount,
  showDocuments,
  canStartNew,
  onToggleSidebar,
  onToggleDocuments,
  onNewConversation,
}: ChatHeaderProps) {
  const displayTitle = conversationTitle?.trim() || "Trợ lý AI Agent";

  return (
    <header className="sticky top-0 z-10 border-b border-green-200/80 bg-white/95 backdrop-blur-sm">
      <div className="mx-auto flex max-w-4xl items-center justify-between gap-3 px-4 py-3">
        <div className="flex min-w-0 items-center gap-2.5">
          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={onToggleSidebar}
            aria-label="Đóng hoặc mở thanh lịch sử hội thoại"
            className="shrink-0 rounded-xl text-green-800 hover:bg-green-50 hover:text-green-700"
          >
            <PanelLeft className="size-4" />
          </Button>

          <div className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-green-600 to-emerald-500 text-white shadow-sm">
            <Leaf className="size-4.5" />
          </div>

          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h1 className="truncate text-sm font-semibold tracking-tight text-foreground sm:text-base">
                {displayTitle}
              </h1>
              <Badge
                variant="secondary"
                className={cn(
                  "hidden shrink-0 border text-[10px] sm:inline-flex",
                  hasActiveConversation
                    ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                    : "border-green-200 bg-green-50 text-green-800",
                )}
              >
                {hasActiveConversation ? (
                  <>
                    <Database className="size-3" />
                    <span>Đã lưu</span>
                  </>
                ) : (
                  <>
                    <Sparkles className="size-3" />
                    <span>Hội thoại mới</span>
                  </>
                )}
              </Badge>
            </div>
            <p className="truncate text-xs text-muted-foreground">
              Agent ReAct tự tra cứu tài liệu và ghi nhớ ngữ cảnh dài hạn
            </p>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <button
            type="button"
            onClick={onToggleDocuments}
            aria-pressed={showDocuments}
            title="Ẩn/hiện thanh tài liệu"
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium transition-colors",
              showDocuments
                ? "border-green-300 bg-green-50 text-green-900 hover:bg-green-100/80"
                : "border-green-200 bg-white text-muted-foreground hover:bg-green-50 hover:text-green-900",
            )}
          >
            <FileText className="size-3.5 text-green-600" />
            <span>{documentCount} tài liệu</span>
          </button>

          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onNewConversation}
            disabled={!canStartNew}
            className="border-green-200 text-green-700 hover:bg-green-50 hover:text-green-800"
          >
            <Plus className="size-3.5" />
            <span className="hidden sm:inline">Hội thoại mới</span>
          </Button>
        </div>
      </div>
    </header>
  );
}
