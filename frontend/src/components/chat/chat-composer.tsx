"use client";

import { type KeyboardEvent, type RefObject } from "react";
import {
  Loader2,
  Paperclip,
  SendHorizontal,
  SlidersHorizontal,
  Square,
  UploadCloud,
} from "lucide-react";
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
const MAX_STEP_OPTIONS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10] as const;

interface ChatComposerProps {
  draft: string;
  onDraftChange: (value: string) => void;
  textareaRef?: RefObject<HTMLTextAreaElement | null>;
  isStreaming: boolean;
  isUploading: boolean;
  maxSteps: number;
  onMaxStepsChange: (steps: number) => void;
  conversationStatusLabel: string;
  onSend: (question: string) => void;
  onStop: () => void;
  onUploadFiles: (files: File[]) => void;
}

export function ChatComposer({
  draft,
  onDraftChange,
  textareaRef,
  isStreaming,
  isUploading,
  maxSteps,
  onMaxStepsChange,
  conversationStatusLabel,
  onSend,
  onStop,
  onUploadFiles,
}: ChatComposerProps) {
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
    const trimmed = draft.trim();
    if (!trimmed || isStreaming) return;
    onDraftChange("");
    onSend(trimmed);
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      handleSubmit();
    }
  };

  return (
    <div className="border-t border-green-200/80 bg-white/95 backdrop-blur-sm">
      <div className="mx-auto max-w-4xl px-4 py-3">
        <div
          {...getRootProps()}
          className={cn(
            "relative flex items-end gap-2 rounded-2xl border bg-white p-2 shadow-xs transition-all",
            isDragActive
              ? "border-dashed border-green-500 bg-green-50/70 ring-2 ring-green-300"
              : "border-green-200 focus-within:border-green-500 focus-within:ring-2 focus-within:ring-green-200",
          )}
        >
          <input {...getInputProps()} aria-label="Tải tài liệu lên" />

          {isDragActive && (
            <div className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center gap-2 rounded-2xl bg-green-50/90 text-sm font-medium text-green-800">
              <UploadCloud className="size-5 text-emerald-600" />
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
                  className="shrink-0 rounded-xl text-green-700 hover:bg-green-50 hover:text-green-800"
                >
                  {isUploading ? (
                    <Loader2 className="size-4 animate-spin text-green-600" />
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
            ref={textareaRef}
            value={draft}
            onChange={(e) => onDraftChange(e.target.value)}
            onKeyDown={handleKeyDown}
            maxLength={2000}
            placeholder="Nhập câu hỏi cho Agent hoặc kéo thả tài liệu vào đây..."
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
              disabled={!draft.trim()}
              onClick={handleSubmit}
              aria-label="Gửi câu hỏi"
              className="shrink-0 rounded-xl bg-gradient-to-r from-green-600 to-emerald-500 text-white shadow-xs hover:from-green-700 hover:to-emerald-600"
            >
              <SendHorizontal className="size-4" />
            </Button>
          )}
        </div>

        <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2 px-1 text-[11px] text-muted-foreground">
          <span className="truncate">{conversationStatusLabel}</span>

          <div className="flex items-center gap-3">
            <label className="inline-flex items-center gap-1.5 text-[11px] text-green-900">
              <SlidersHorizontal className="size-3 text-emerald-600" />
              <span>Số bước Agent:</span>
              <select
                value={maxSteps}
                disabled={isStreaming}
                onChange={(e) => onMaxStepsChange(Number(e.target.value))}
                aria-label="Số bước Agent"
                className="rounded-md border border-green-200 bg-green-50/70 px-1.5 py-0.5 text-[11px] font-medium text-green-800 outline-none transition-colors focus:border-green-500 disabled:opacity-50"
              >
                {MAX_STEP_OPTIONS.map((step) => (
                  <option key={step} value={step}>
                    {step}
                  </option>
                ))}
              </select>
            </label>

            <span className="hidden sm:inline">
              Enter để gửi · Shift+Enter xuống dòng
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
