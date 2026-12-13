"use client";

import { useState, type KeyboardEvent } from "react";
import { Loader2, Paperclip, SendHorizontal, Square, UploadCloud } from "lucide-react";
import { useDropzone, type FileRejection } from "react-dropzone";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

const MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024;

interface ChatComposerProps {
  isStreaming: boolean;
  isUploading: boolean;
  activeScopeLabel: string;
  onSend: (question: string) => void;
  onStop: () => void;
  onUploadFiles: (files: File[]) => void;
}

export function ChatComposer({
  isStreaming,
  isUploading,
  activeScopeLabel,
  onSend,
  onStop,
  onUploadFiles,
}: ChatComposerProps) {
  const [input, setInput] = useState("");

  const handleDropRejected = (rejections: FileRejection[]) => {
    rejections.forEach((rejection) => {
      const isTooLarge = rejection.errors.some(
        (err) => err.code === "file-too-large",
      );
      toast.error(
        isTooLarge
          ? `File "${rejection.file.name}" vượt quá giới hạn 20MB`
          : `Không thể tải file "${rejection.file.name}"`,
      );
    });
  };

  const { getRootProps, getInputProps, open, isDragActive } = useDropzone({
    noClick: true,
    noKeyboard: true,
    multiple: true,
    maxSize: MAX_FILE_SIZE_BYTES,
    disabled: isUploading,
    onDropAccepted: onUploadFiles,
    onDropRejected: handleDropRejected,
  });

  const handleSubmit = () => {
    const trimmed = input.trim();
    if (!trimmed || isStreaming) return;
    setInput("");
    onSend(trimmed);
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      handleSubmit();
    }
  };

  return (
    <div className="border-t border-orange-200/80 bg-white/95 backdrop-blur-sm">
      <div className="mx-auto max-w-4xl px-4 py-3">
        <div
          {...getRootProps()}
          className={cn(
            "relative flex items-end gap-2 rounded-2xl border bg-white p-2 shadow-xs transition-all",
            isDragActive
              ? "border-dashed border-red-500 bg-orange-50/70 ring-2 ring-orange-300"
              : "border-orange-200 focus-within:border-red-400 focus-within:ring-2 focus-within:ring-orange-200",
          )}
        >
          <input {...getInputProps()} aria-label="Tải tài liệu lên" />

          {isDragActive && (
            <div className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center gap-2 rounded-2xl bg-orange-50/90 text-sm font-medium text-red-700">
              <UploadCloud className="size-5 text-orange-600" />
              <span>Thả file tài liệu vào đây để tải lên</span>
            </div>
          )}

          <Tooltip>
            <TooltipTrigger
              render={
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  disabled={isUploading}
                  onClick={open}
                  aria-label="Tải tài liệu lên"
                  className="shrink-0 rounded-xl text-orange-700 hover:bg-orange-50 hover:text-red-700"
                >
                  {isUploading ? (
                    <Loader2 className="size-4 animate-spin text-red-600" />
                  ) : (
                    <Paperclip className="size-4" />
                  )}
                </Button>
              }
            />
            <TooltipContent>
              Tải tài liệu lên (PDF, DOCX, TXT, MD...)
            </TooltipContent>
          </Tooltip>

          <Textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            maxLength={2000}
            placeholder="Nhập câu hỏi hoặc kéo thả file vào đây..."
            rows={1}
            className="max-h-36 min-h-9 flex-1 resize-none border-0 bg-transparent px-1 py-1.5 text-sm shadow-none focus-visible:ring-0"
          />

          {isStreaming ? (
            <Button
              type="button"
              size="icon"
              onClick={onStop}
              aria-label="Dừng trả lời"
              className="shrink-0 rounded-xl bg-red-600 text-white hover:bg-red-700"
            >
              <Square className="size-3.5 fill-current" />
            </Button>
          ) : (
            <Button
              type="button"
              size="icon"
              disabled={!input.trim()}
              onClick={handleSubmit}
              aria-label="Gửi câu hỏi"
              className="shrink-0 rounded-xl bg-gradient-to-r from-red-600 to-orange-500 text-white shadow-xs hover:from-red-700 hover:to-orange-600"
            >
              <SendHorizontal className="size-4" />
            </Button>
          )}
        </div>

        <div className="mt-1.5 flex items-center justify-between px-1 text-[11px] text-muted-foreground">
          <span className="truncate">Phạm vi: {activeScopeLabel}</span>
          <span className="hidden sm:inline">
            Enter để gửi · Shift+Enter xuống dòng
          </span>
        </div>
      </div>
    </div>
  );
}
