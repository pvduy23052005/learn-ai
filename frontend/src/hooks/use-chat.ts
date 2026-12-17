"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";
import {
  ApiError,
  askAgentStream,
  deleteDocument,
  getConversationMessages,
  listConversations,
  listDocuments,
  uploadDocument,
} from "@/lib/api";
import type {
  AgentToolStep,
  ChatMessage,
  ConversationSummary,
  DocumentSummary,
  PersistedMessage,
} from "@/types/chat";

const CONVERSATION_PAGE_SIZE = 30;
const MESSAGES_LIMIT = 200;
const STORAGE_KEY = "agent_active_conversation_id";

function createMessageId(): string {
  return typeof crypto !== "undefined" && crypto.randomUUID
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
}

function getErrorText(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback;
}

function clampMaxSteps(steps: number): number {
  if (!Number.isFinite(steps)) return 5;
  return Math.max(1, Math.min(10, Math.round(steps)));
}

function mapPersistedMessage(msg: PersistedMessage, index: number): ChatMessage {
  return {
    id: msg.id !== null ? `persisted-${msg.id}` : `persisted-idx-${index}`,
    role: msg.role === "user" ? "user" : "assistant",
    content: msg.content,
    createdAt: msg.created_at ?? new Date().toISOString(),
  };
}

function syncActiveConversationPersistence(id: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (id) {
      window.localStorage.setItem(STORAGE_KEY, id);
    } else {
      window.localStorage.removeItem(STORAGE_KEY);
    }

    const url = new URL(window.location.href);
    if (id) {
      url.searchParams.set("conversation", id);
    } else {
      url.searchParams.delete("conversation");
    }
    const nextUrl = `${url.pathname}${url.search}${url.hash}`;
    window.history.replaceState(null, "", nextUrl);
  } catch {
    // Ignore storage/history access issues in restricted contexts
  }
}

function readInitialConversationId(): string | null {
  if (typeof window === "undefined") return null;
  try {
    const fromUrl = new URLSearchParams(window.location.search)
      .get("conversation")
      ?.trim();
    if (fromUrl) return fromUrl;
    const fromStorage = window.localStorage.getItem(STORAGE_KEY)?.trim();
    return fromStorage || null;
  } catch {
    return null;
  }
}

export function useChat() {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [isLoadingConversations, setIsLoadingConversations] = useState(true);
  const [isLoadingMoreConversations, setIsLoadingMoreConversations] =
    useState(false);
  const [hasMoreConversations, setHasMoreConversations] = useState(false);

  const [activeConversationId, setActiveConversationId] = useState<
    string | null
  >(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoadingMessages, setIsLoadingMessages] = useState(false);
  const [isStreaming, setIsStreaming] = useState(false);
  const [maxSteps, setMaxStepsState] = useState(5);

  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const [isLoadingDocs, setIsLoadingDocs] = useState(true);

  const abortRef = useRef<AbortController | null>(null);
  const messagesAbortRef = useRef<AbortController | null>(null);
  const loadSeqRef = useRef(0);
  const isMountedRef = useRef(true);

  const setMaxSteps = useCallback((steps: number) => {
    setMaxStepsState(clampMaxSteps(steps));
  }, []);

  const refreshConversations = useCallback(async () => {
    setIsLoadingConversations(true);
    try {
      const data = await listConversations(CONVERSATION_PAGE_SIZE, 0);
      if (!isMountedRef.current) return;
      setConversations(data.conversations);
      setHasMoreConversations(
        data.conversations.length === CONVERSATION_PAGE_SIZE,
      );
    } catch (error) {
      if (isMountedRef.current) {
        toast.error(
          getErrorText(error, "Không thể tải danh sách lịch sử hội thoại"),
        );
      }
    } finally {
      if (isMountedRef.current) {
        setIsLoadingConversations(false);
      }
    }
  }, []);

  const loadMoreConversations = useCallback(async () => {
    if (isLoadingMoreConversations || !hasMoreConversations) return;
    setIsLoadingMoreConversations(true);
    try {
      const data = await listConversations(
        CONVERSATION_PAGE_SIZE,
        conversations.length,
      );
      if (!isMountedRef.current) return;
      setConversations((prev) => {
        const seen = new Set(prev.map((c) => c.id));
        const next = [...prev];
        for (const item of data.conversations) {
          if (!seen.has(item.id)) {
            seen.add(item.id);
            next.push(item);
          }
        }
        return next;
      });
      setHasMoreConversations(
        data.conversations.length === CONVERSATION_PAGE_SIZE,
      );
    } catch (error) {
      if (isMountedRef.current) {
        toast.error(getErrorText(error, "Không thể tải thêm hội thoại"));
      }
    } finally {
      if (isMountedRef.current) {
        setIsLoadingMoreConversations(false);
      }
    }
  }, [
    conversations.length,
    hasMoreConversations,
    isLoadingMoreConversations,
  ]);

  const loadConversationMessages = useCallback(
    async (
      conversationId: string,
      options: { silent404?: boolean } = {},
    ) => {
      messagesAbortRef.current?.abort();
      const controller = new AbortController();
      messagesAbortRef.current = controller;
      const seq = ++loadSeqRef.current;

      setActiveConversationId(conversationId);
      syncActiveConversationPersistence(conversationId);
      setIsLoadingMessages(true);
      setMessages([]);

      try {
        const res = await getConversationMessages(
          conversationId,
          MESSAGES_LIMIT,
          controller.signal,
        );
        if (!isMountedRef.current || loadSeqRef.current !== seq) return;
        setMessages(res.messages.map(mapPersistedMessage));
      } catch (error) {
        if (error instanceof DOMException && error.name === "AbortError") {
          return;
        }
        if (!isMountedRef.current || loadSeqRef.current !== seq) return;

        if (error instanceof ApiError && error.status === 404) {
          setActiveConversationId(null);
          setMessages([]);
          syncActiveConversationPersistence(null);
          if (!options.silent404) {
            toast.error("Hội thoại không còn tồn tại");
          }
          return;
        }

        toast.error(
          getErrorText(error, "Không thể tải lịch sử tin nhắn của hội thoại"),
        );
      } finally {
        if (isMountedRef.current && loadSeqRef.current === seq) {
          setIsLoadingMessages(false);
          if (messagesAbortRef.current === controller) {
            messagesAbortRef.current = null;
          }
        }
      }
    },
    [],
  );

  useEffect(() => {
    isMountedRef.current = true;
    let active = true;

    const initialConversationId = readInitialConversationId();

    (async () => {
      const [docsResult, convsResult] = await Promise.allSettled([
        listDocuments(),
        listConversations(CONVERSATION_PAGE_SIZE, 0),
      ]);

      if (!active) return;

      if (docsResult.status === "fulfilled") {
        setDocuments(docsResult.value.documents);
      } else {
        toast.error(
          getErrorText(
            docsResult.reason,
            "Không kết nối được backend để tải danh sách tài liệu",
          ),
        );
      }
      setIsLoadingDocs(false);

      if (convsResult.status === "fulfilled") {
        setConversations(convsResult.value.conversations);
        setHasMoreConversations(
          convsResult.value.conversations.length === CONVERSATION_PAGE_SIZE,
        );
      } else {
        toast.error(
          getErrorText(
            convsResult.reason,
            "Không thể tải danh sách lịch sử hội thoại",
          ),
        );
      }
      setIsLoadingConversations(false);

      if (initialConversationId && active) {
        await loadConversationMessages(initialConversationId, {
          silent404: true,
        });
      }
    })();

    return () => {
      active = false;
      isMountedRef.current = false;
      abortRef.current?.abort();
      abortRef.current = null;
      messagesAbortRef.current?.abort();
      messagesAbortRef.current = null;
    };
  }, [loadConversationMessages]);

  const selectConversation = useCallback(
    async (conversationId: string) => {
      if (!conversationId) return;
      const currentStream = abortRef.current;
      abortRef.current = null;
      currentStream?.abort();
      setIsStreaming(false);

      await loadConversationMessages(conversationId, { silent404: false });
    },
    [loadConversationMessages],
  );

  const startNewConversation = useCallback(() => {
    const currentStream = abortRef.current;
    abortRef.current = null;
    currentStream?.abort();

    messagesAbortRef.current?.abort();
    messagesAbortRef.current = null;
    loadSeqRef.current += 1;

    setActiveConversationId(null);
    setMessages([]);
    setIsStreaming(false);
    setIsLoadingMessages(false);
    syncActiveConversationPersistence(null);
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
          if (isMountedRef.current) {
            setDocuments(latest.documents);
          }
        } catch {
          if (isMountedRef.current) {
            setDocuments((prev) => {
              const byId = new Map(prev.map((doc) => [doc.id, doc]));
              uploaded.forEach((doc) => byId.set(doc.id, doc));
              return Array.from(byId.values());
            });
          }
        }
      }
    } finally {
      if (isMountedRef.current) {
        setIsUploading(false);
      }
    }
  }, []);

  const removeDocument = useCallback(async (docId: number) => {
    try {
      const res = await deleteDocument(docId);
      setDocuments((prev) => prev.filter((doc) => doc.id !== docId));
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

      messagesAbortRef.current?.abort();
      messagesAbortRef.current = null;
      loadSeqRef.current += 1;
      setIsLoadingMessages(false);

      const targetConversationId = activeConversationId;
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
        steps: [],
        createdAt: new Date().toISOString(),
        isStreaming: true,
      };

      setMessages((prev) => [...prev, userMsg, assistantMsg]);
      setIsStreaming(true);

      let completed = false;

      try {
        await askAgentStream(
          {
            question,
            conversationId: targetConversationId,
            maxSteps,
          },
          {
            onToolCall: (payload) => {
              if (abortRef.current !== controller) return;
              updateAssistantMessage(assistantId, (msg) => {
                const currentSteps = msg.steps ?? [];
                const nextStep: AgentToolStep = {
                  id:
                    payload.tool_call_id ||
                    `${payload.step}-${payload.tool_name}-${currentSteps.length}`,
                  step: payload.step,
                  toolName: payload.tool_name,
                  arguments: payload.arguments,
                  status: "running",
                };
                return {
                  ...msg,
                  steps: [...currentSteps, nextStep],
                };
              });
            },
            onToolResult: (payload) => {
              if (abortRef.current !== controller) return;
              updateAssistantMessage(assistantId, (msg) => {
                const currentSteps = msg.steps ?? [];
                if (currentSteps.length === 0) return msg;

                let matchIndex = -1;
                if (payload.tool_call_id) {
                  matchIndex = currentSteps.findIndex(
                    (s) => s.id === payload.tool_call_id,
                  );
                }
                if (matchIndex === -1) {
                  for (let i = currentSteps.length - 1; i >= 0; i -= 1) {
                    const s = currentSteps[i];
                    if (
                      s.status === "running" &&
                      s.step === payload.step &&
                      s.toolName === payload.tool_name
                    ) {
                      matchIndex = i;
                      break;
                    }
                  }
                }
                if (matchIndex === -1) return msg;

                const updatedSteps = currentSteps.map((s, idx) =>
                  idx === matchIndex
                    ? {
                        ...s,
                        outputPreview: payload.output_preview,
                        status: "completed" as const,
                      }
                    : s,
                );
                return { ...msg, steps: updatedSteps };
              });
            },
            onToken: (text) => {
              if (abortRef.current !== controller) return;
              updateAssistantMessage(assistantId, (msg) => ({
                ...msg,
                content: msg.content + text,
              }));
            },
            onDone: (payload) => {
              if (abortRef.current !== controller) return;
              completed = true;
              updateAssistantMessage(assistantId, (msg) => ({
                ...msg,
                content: payload.answer || msg.content,
                steps: msg.steps?.map((s) =>
                  s.status === "running"
                    ? { ...s, status: "completed" as const }
                    : s,
                ),
                isStreaming: false,
              }));

              const resolvedId = payload.conversation_id || targetConversationId;
              if (resolvedId) {
                setActiveConversationId(resolvedId);
                syncActiveConversationPersistence(resolvedId);

                const nowIso = new Date().toISOString();
                setConversations((prev) => {
                  const existing = prev.find((c) => c.id === resolvedId);
                  const upserted: ConversationSummary = existing
                    ? { ...existing, updated_at: nowIso }
                    : {
                        id: resolvedId,
                        title: question.slice(0, 80),
                        created_at: nowIso,
                        updated_at: nowIso,
                      };
                  return [
                    upserted,
                    ...prev.filter((c) => c.id !== resolvedId),
                  ];
                });

                void listConversations(CONVERSATION_PAGE_SIZE, 0)
                  .then((data) => {
                    if (!isMountedRef.current) return;
                    setConversations(data.conversations);
                    setHasMoreConversations(
                      data.conversations.length === CONVERSATION_PAGE_SIZE,
                    );
                  })
                  .catch(() => {
                    // Optimistic item already placed in list
                  });
              }
            },
            onError: (message) => {
              if (abortRef.current !== controller) return;
              completed = true;
              updateAssistantMessage(assistantId, (msg) => ({
                ...msg,
                content: msg.content ? `${msg.content}\n\n${message}` : message,
                steps: msg.steps?.map((s) =>
                  s.status === "running"
                    ? { ...s, status: "completed" as const }
                    : s,
                ),
                isError: true,
                isStreaming: false,
              }));
              toast.error(message);
            },
          },
          controller.signal,
        );

        if (
          abortRef.current === controller &&
          !completed &&
          !controller.signal.aborted
        ) {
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
        if (abortRef.current !== controller) {
          return;
        }
        if (error instanceof DOMException && error.name === "AbortError") {
          setMessages((prev) =>
            prev
              .map((msg) =>
                msg.id === assistantId
                  ? {
                      ...msg,
                      steps: msg.steps?.map((s) =>
                        s.status === "running"
                          ? { ...s, status: "completed" as const }
                          : s,
                      ),
                      isStreaming: false,
                    }
                  : msg,
              )
              .filter(
                (msg) =>
                  !(
                    msg.id === assistantId &&
                    !msg.content &&
                    !msg.steps?.length
                  ),
              ),
          );
          return;
        }

        const errMsg = getErrorText(error, "Không thể nhận câu trả lời từ Agent");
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
    [activeConversationId, maxSteps, updateAssistantMessage],
  );

  const stopStreaming = useCallback(() => {
    abortRef.current?.abort();
  }, []);

  const activeConversation = useMemo(
    () => conversations.find((c) => c.id === activeConversationId) ?? null,
    [conversations, activeConversationId],
  );

  return {
    conversations,
    activeConversationId,
    activeConversation,
    isLoadingConversations,
    isLoadingMoreConversations,
    hasMoreConversations,
    messages,
    isLoadingMessages,
    isStreaming,
    maxSteps,
    setMaxSteps,
    documents,
    isUploading,
    isLoadingDocs,
    selectConversation,
    startNewConversation,
    refreshConversations,
    loadMoreConversations,
    uploadFiles,
    removeDocument,
    sendMessage,
    stopStreaming,
  };
}
