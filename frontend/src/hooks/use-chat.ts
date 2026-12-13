"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import {
  askDocumentsStream,
  deleteDocument,
  listDocuments,
  uploadDocument,
} from "@/lib/api";
import type { ChatMessage, DocumentSummary } from "@/types/chat";

function createMessageId(): string {
  return typeof crypto !== "undefined" && crypto.randomUUID
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
}

function getErrorText(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback;
}

export function useChat() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<number | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [isLoadingDocs, setIsLoadingDocs] = useState(true);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    let active = true;

    (async () => {
      try {
        const data = await listDocuments();
        if (active) setDocuments(data.documents);
      } catch (error) {
        if (active) {
          toast.error(
            getErrorText(
              error,
              "Không kết nối được backend để tải danh sách tài liệu",
            ),
          );
        }
      } finally {
        if (active) setIsLoadingDocs(false);
      }
    })();

    return () => {
      active = false;
      abortRef.current?.abort();
      abortRef.current = null;
    };
  }, []);

  const uploadFiles = useCallback(async (files: File[]) => {
    if (!files.length) return;
    setIsUploading(true);
    try {
      const results = await Promise.allSettled(files.map(uploadDocument));
      const uploaded: DocumentSummary[] = [];

      results.forEach((result, index) => {
        if (result.status === "fulfilled") {
          uploaded.push({
            id: result.value.id,
            filename: result.value.filename,
            content_type: result.value.content_type,
            size: result.value.size,
            version: result.value.version,
            total_chunks: result.value.total_chunks,
          });
        } else {
          toast.error(
            getErrorText(
              result.reason,
              `Tải file "${files[index].name}" thất bại`,
            ),
          );
        }
      });

      if (uploaded.length > 0) {
        toast.success(
          uploaded.length === 1
            ? `Đã tải lên "${uploaded[0].filename}" (${uploaded[0].total_chunks} đoạn)`
            : `Đã tải lên thành công ${uploaded.length} tài liệu`,
        );

        try {
          const latest = await listDocuments();
          setDocuments(latest.documents);
        } catch {
          setDocuments((prev) => {
            const byId = new Map(prev.map((doc) => [doc.id, doc]));
            uploaded.forEach((doc) => byId.set(doc.id, doc));
            return Array.from(byId.values());
          });
        }
      }
    } finally {
      setIsUploading(false);
    }
  }, []);

  const removeDocument = useCallback(async (docId: number) => {
    try {
      const res = await deleteDocument(docId);
      setDocuments((prev) => prev.filter((doc) => doc.id !== docId));
      setSelectedDocId((prev) => (prev === docId ? null : prev));
      toast.success(`Đã xóa tài liệu "${res.filename}"`);
    } catch (error) {
      toast.error(getErrorText(error, "Không thể xóa tài liệu"));
    }
  }, []);

  const updateAssistantMessage = useCallback(
    (id: string, updater: (msg: ChatMessage) => ChatMessage) => {
      setMessages((prev) =>
        prev.map((msg) => (msg.id === id ? updater(msg) : msg)),
      );
    },
    [],
  );

  const sendMessage = useCallback(
    async (rawQuestion: string) => {
      const question = rawQuestion.trim();
      if (!question || abortRef.current) return;

      const controller = new AbortController();
      abortRef.current = controller;

      const userMsg: ChatMessage = {
        id: createMessageId(),
        role: "user",
        content: question,
        createdAt: new Date().toISOString(),
      };
      const assistantId = createMessageId();
      const assistantMsg: ChatMessage = {
        id: assistantId,
        role: "assistant",
        content: "",
        createdAt: new Date().toISOString(),
        isStreaming: true,
      };

      setMessages((prev) => [...prev, userMsg, assistantMsg]);
      setIsStreaming(true);

      let completed = false;

      try {
        await askDocumentsStream(
          { question, docId: selectedDocId },
          {
            onSources: (sources) => {
              updateAssistantMessage(assistantId, (msg) => ({
                ...msg,
                sources,
              }));
            },
            onToken: (text) => {
              updateAssistantMessage(assistantId, (msg) => ({
                ...msg,
                content: msg.content + text,
              }));
            },
            onDone: (answer) => {
              completed = true;
              updateAssistantMessage(assistantId, (msg) => ({
                ...msg,
                content: answer || msg.content,
                isStreaming: false,
              }));
            },
            onError: (message) => {
              completed = true;
              updateAssistantMessage(assistantId, (msg) => ({
                ...msg,
                content: message,
                isError: true,
                isStreaming: false,
              }));
              toast.error(message);
            },
          },
          controller.signal,
        );

        if (!completed && !controller.signal.aborted) {
          const fallbackErr =
            "Kết nối stream bị ngắt trước khi hoàn tất câu trả lời";
          updateAssistantMessage(assistantId, (msg) => ({
            ...msg,
            content: msg.content || fallbackErr,
            isError: !msg.content,
            isStreaming: false,
          }));
          toast.error(fallbackErr);
        }
      } catch (error) {
        if (error instanceof DOMException && error.name === "AbortError") {
          setMessages((prev) =>
            prev
              .map((msg) =>
                msg.id === assistantId ? { ...msg, isStreaming: false } : msg,
              )
              .filter(
                (msg) =>
                  !(
                    msg.id === assistantId &&
                    !msg.content &&
                    !msg.sources?.length
                  ),
              ),
          );
          return;
        }

        const errMsg = getErrorText(error, "Không thể nhận câu trả lời");
        updateAssistantMessage(assistantId, (msg) => ({
          ...msg,
          content: errMsg,
          isError: true,
          isStreaming: false,
        }));
        toast.error(errMsg);
      } finally {
        if (abortRef.current === controller) {
          abortRef.current = null;
          setIsStreaming(false);
        }
      }
    },
    [selectedDocId, updateAssistantMessage],
  );

  const stopStreaming = useCallback(() => {
    abortRef.current?.abort();
  }, []);

  const clearChat = useCallback(() => {
    const current = abortRef.current;
    abortRef.current = null;
    current?.abort();
    setMessages([]);
    setIsStreaming(false);
  }, []);

  return {
    messages,
    documents,
    selectedDocId,
    setSelectedDocId,
    isStreaming,
    isUploading,
    isLoadingDocs,
    uploadFiles,
    removeDocument,
    sendMessage,
    stopStreaming,
    clearChat,
  };
}
