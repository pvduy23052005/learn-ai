"use client";

import { FileText, Loader2, X } from "lucide-react";
import { cn } from "@/lib/utils";
import type { DocumentSummary } from "@/types/chat";

interface DocumentBarProps {
  documents: DocumentSummary[];
  selectedDocId: number | null;
  isLoading: boolean;
  onSelectDoc: (docId: number | null) => void;
  onRemoveDoc: (docId: number) => void;
}

export function DocumentBar({
  documents,
  selectedDocId,
  isLoading,
  onSelectDoc,
  onRemoveDoc,
}: DocumentBarProps) {
  return (
    <div className="border-b border-orange-100 bg-white/85">
      <div className="mx-auto flex max-w-4xl items-center gap-2 overflow-x-auto px-4 py-2">
        <button
          type="button"
          onClick={() => onSelectDoc(null)}
          className={cn(
            "shrink-0 rounded-full px-3 py-1 text-xs font-medium transition-all",
            selectedDocId === null
              ? "bg-gradient-to-r from-red-600 to-orange-500 text-white shadow-xs"
              : "border border-orange-200 bg-white text-orange-900 hover:bg-orange-50",
          )}
        >
          Tất cả tài liệu
        </button>

        {isLoading && (
          <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
            <Loader2 className="size-3.5 animate-spin text-orange-500" />
            Đang tải...
          </span>
        )}

        {!isLoading && documents.length === 0 && (
          <span className="rounded-full border border-dashed border-orange-200 bg-orange-50/70 px-3 py-1 text-xs text-orange-800">
            Chưa có tài liệu — hãy tải file lên để bắt đầu hỏi đáp
          </span>
        )}

        {documents.map((doc) => {
          const active = selectedDocId === doc.id;
          return (
            <div
              key={doc.id}
              className={cn(
                "flex shrink-0 items-center gap-1 rounded-full border pl-2.5 pr-1 py-0.5 text-xs transition-all",
                active
                  ? "border-red-500 bg-red-50 text-red-900 shadow-xs"
                  : "border-orange-200 bg-white text-foreground hover:border-orange-300 hover:bg-orange-50/60",
              )}
            >
              <button
                type="button"
                onClick={() => onSelectDoc(active ? null : doc.id)}
                title={`${doc.filename} (${doc.total_chunks} đoạn)`}
                className="flex items-center gap-1.5 py-0.5 font-medium"
              >
                <FileText
                  className={cn(
                    "size-3.5 shrink-0",
                    active ? "text-red-600" : "text-orange-500",
                  )}
                />
                <span className="max-w-40 truncate">{doc.filename}</span>
                <span className="text-[11px] text-muted-foreground">
                  ({doc.total_chunks})
                </span>
              </button>
              <button
                type="button"
                onClick={() => onRemoveDoc(doc.id)}
                aria-label={`Xóa ${doc.filename}`}
                className="rounded-full p-1 text-muted-foreground transition-colors hover:bg-red-100 hover:text-red-700"
              >
                <X className="size-3" />
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}
