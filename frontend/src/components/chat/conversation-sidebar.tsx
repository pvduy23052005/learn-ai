"use client";

import { useMemo, useState } from "react";
import {
  Database,
  Loader2,
  MessageSquare,
  Plus,
  RefreshCw,
  Search,
  X,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn } from "@/lib/utils";
import type { ConversationSummary } from "@/types/chat";

interface ConversationSidebarProps {
  conversations: ConversationSummary[];
  activeConversationId: string | null;
  isLoading: boolean;
  isLoadingMore: boolean;
  hasMore: boolean;
  isOpenDesktop: boolean;
  isOpenMobile: boolean;
  onCloseMobile: () => void;
  onSelectConversation: (id: string) => void;
  onNewConversation: () => void;
  onRefresh: () => void;
  onLoadMore: () => void;
}

const DATE_TIME_FORMATTER = new Intl.DateTimeFormat("vi-VN", {
  day: "2-digit",
  month: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
});

function formatConversationTimestamp(iso: string | null): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return DATE_TIME_FORMATTER.format(date);
}

export function ConversationSidebar({
  conversations,
  activeConversationId,
  isLoading,
  isLoadingMore,
  hasMore,
  isOpenDesktop,
  isOpenMobile,
  onCloseMobile,
  onSelectConversation,
  onNewConversation,
  onRefresh,
  onLoadMore,
}: ConversationSidebarProps) {
  const [searchQuery, setSearchQuery] = useState("");

  const filteredConversations = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return conversations;
    return conversations.filter((conv) =>
      conv.title.toLowerCase().includes(query),
    );
  }, [conversations, searchQuery]);

  const handleSelect = (id: string) => {
    onSelectConversation(id);
    onCloseMobile();
  };

  const handleNew = () => {
    onNewConversation();
    onCloseMobile();
  };

  const sidebarContent = (
    <div className="flex h-full w-72 flex-col border-r border-sidebar-border bg-sidebar text-sidebar-foreground">
      <div className="flex items-center justify-between gap-2 border-b border-green-100 px-3.5 py-3">
        <div className="flex items-center gap-2">
          <span className="text-sm font-semibold tracking-tight text-foreground">
            Lịch sử hội thoại
          </span>
        </div>
        <div className="flex items-center gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            onClick={onRefresh}
            disabled={isLoading}
            aria-label="Làm mới danh sách hội thoại"
            className="text-green-700 hover:bg-green-50 hover:text-green-800"
          >
            <RefreshCw
              className={cn("size-3.5", isLoading && "animate-spin")}
            />
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            onClick={onCloseMobile}
            aria-label="Đóng thanh lịch sử"
            className="text-muted-foreground hover:bg-green-50 hover:text-foreground lg:hidden"
          >
            <X className="size-4" />
          </Button>
        </div>
      </div>

      <div className="space-y-2.5 border-b border-green-100/80 p-3">
        <Button
          type="button"
          onClick={handleNew}
          className="h-9 w-full justify-start gap-2 rounded-xl bg-gradient-to-r from-green-600 to-emerald-500 text-white shadow-xs hover:from-green-700 hover:to-emerald-600"
        >
          <Plus className="size-4" />
          <span>Hội thoại mới</span>
        </Button>

        <div className="relative">
          <Search className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Tìm theo tiêu đề..."
            aria-label="Tìm kiếm hội thoại"
            className="h-8 w-full rounded-lg border border-green-200 bg-green-50/40 pr-7 pl-8 text-xs text-foreground placeholder:text-muted-foreground outline-none transition-colors focus:border-green-500 focus:bg-white focus:ring-2 focus:ring-green-200"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => setSearchQuery("")}
              aria-label="Xóa từ khóa tìm kiếm"
              className="absolute top-1/2 right-2 -translate-y-1/2 rounded-full p-0.5 text-muted-foreground hover:bg-green-100 hover:text-foreground"
            >
              <X className="size-3" />
            </button>
          )}
        </div>
      </div>

      <ScrollArea className="min-h-0 flex-1">
        <div className="space-y-1 p-2.5">
          {isLoading && conversations.length === 0 ? (
            <div className="space-y-2 px-1 py-1">
              {[0, 1, 2, 3].map((idx) => (
                <div
                  key={idx}
                  className="h-12 animate-pulse rounded-xl border border-green-100 bg-green-50/60"
                />
              ))}
            </div>
          ) : filteredConversations.length === 0 ? (
            <div className="px-3 py-8 text-center text-xs text-muted-foreground">
              {searchQuery.trim()
                ? "Không tìm thấy hội thoại phù hợp"
                : "Chưa có hội thoại nào được lưu"}
            </div>
          ) : (
            filteredConversations.map((conv) => {
              const isActive = conv.id === activeConversationId;
              const timeLabel = formatConversationTimestamp(
                conv.updated_at || conv.created_at,
              );
              return (
                <button
                  key={conv.id}
                  type="button"
                  onClick={() => handleSelect(conv.id)}
                  title={conv.title}
                  className={cn(
                    "group relative flex w-full items-start gap-2.5 rounded-xl border px-3 py-2.5 text-left transition-all",
                    isActive
                      ? "border-green-300 bg-green-50/95 text-green-900 shadow-2xs"
                      : "border-transparent bg-transparent text-foreground hover:border-green-200/80 hover:bg-green-50/50",
                  )}
                >
                  {isActive && (
                    <span
                      aria-hidden="true"
                      className="absolute top-2 bottom-2 left-0 w-1 rounded-r-full bg-gradient-to-b from-green-600 to-emerald-500"
                    />
                  )}
                  <MessageSquare
                    className={cn(
                      "mt-0.5 size-4 shrink-0",
                      isActive
                        ? "text-green-600"
                        : "text-emerald-600/80 group-hover:text-green-600",
                    )}
                  />
                  <div className="min-w-0 flex-1">
                    <p
                      className={cn(
                        "truncate text-xs leading-snug",
                        isActive ? "font-semibold" : "font-medium",
                      )}
                    >
                      {conv.title || "Cuộc trò chuyện mới"}
                    </p>
                    {timeLabel && (
                      <p className="mt-0.5 truncate text-[11px] text-muted-foreground">
                        {timeLabel}
                      </p>
                    )}
                  </div>
                </button>
              );
            })
          )}

          {hasMore && !searchQuery.trim() && (
            <div className="pt-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={onLoadMore}
                disabled={isLoadingMore}
                className="w-full border-green-200 text-xs text-green-900 hover:bg-green-50"
              >
                {isLoadingMore ? (
                  <>
                    <Loader2 className="size-3.5 animate-spin" />
                    <span>Đang tải...</span>
                  </>
                ) : (
                  <span>Tải thêm hội thoại</span>
                )}
              </Button>
            </div>
          )}
        </div>
      </ScrollArea>

      <div className="flex items-center justify-between border-t border-green-100 bg-green-50/40 px-3.5 py-2.5 text-xs">
        <div className="flex items-center gap-1.5 text-muted-foreground">
          <Database className="size-3.5 text-emerald-600" />
          <span>Lưu trữ dài hạn</span>
        </div>
        <Badge
          variant="secondary"
          className="border border-green-200 bg-white text-[11px] text-green-800"
        >
          {conversations.length} hội thoại
        </Badge>
      </div>
    </div>
  );

  return (
    <>
      {isOpenDesktop && (
        <aside className="hidden h-full shrink-0 lg:flex">
          {sidebarContent}
        </aside>
      )}

      {isOpenMobile && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/30 backdrop-blur-[1px]"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-10 flex h-full shadow-xl">
            {sidebarContent}
          </aside>
        </div>
      )}
    </>
  );
}
