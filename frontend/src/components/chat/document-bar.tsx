"use client";

import { Bot, FileText, Loader2, X } from "lucide-react";
import type { DocumentSummary } from "@/types/chat";

interface DocumentBarProps {
  documents: DocumentSummary[];
  isLoading: boolean;
  onMentionDoc: (doc: DocumentSummary) => void;
  onRemoveDoc: (docId: number) => void;
}

export function DocumentBar({
  documents,
  isLoading,
  onMentionDoc,
  onRemoveDoc,
}: DocumentBarProps) {
  return (
    <div className="border-b border-green-100 bg-white/85">
      <div className="mx-auto flex max-w-4xl items-center gap-2 overflow-x-auto px-4 py-2">
        <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full bg-gradient-to-r from-green-600 to-emerald-500 px-3 py-1 text-xs font-medium text-white shadow-xs">
          <Bot className="size-3.5" />
          <span>Kho tài liệu (Agent tự tra cứu)</span>
        </span>

        {isLoading && (
          <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
            <Loader2 className="size-3.5 animate-spin text-emerald-600" />
            Đang tải...
          </span>
        )}

        {!isLoading && documents.length === 0 && (
          <span className="rounded-full border border-dashed border-green-200 bg-green-50/70 px-3 py-1 text-xs text-green-800">
            Chưa có tài liệu — hãy tải file lên để Agent tra cứu
          </span>
        )}

        {documents.map((doc) => (
          <div
            key={doc.id}
            className="flex shrink-0 items-center gap-1 rounded-full border border-green-200 bg-white py-0.5 pr-1 pl-2.5 text-xs text-foreground transition-all hover:border-green-300 hover:bg-green-50/60"
          >
            <button
              type="button"
              onClick={() => onMentionDoc(doc)}
              title={`Chèn tham chiếu tới ${doc.filename} (doc_id=${doc.id}, ${doc.total_chunks} đoạn, v${doc.version})`}
              className="flex items-center gap-1.5 py-0.5 font-medium"
            >
              <FileText className="size-3.5 shrink-0 text-emerald-600" />
              <span className="text-[11px] font-semibold text-green-700">
                #{doc.id}
              </span>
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
        ))}
      </div>
    </div>
  );
}
