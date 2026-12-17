import { EventSourceParserStream } from "eventsource-parser/stream";
import type {
  AgentDonePayload,
  AgentToolCallPayload,
  AgentToolResultPayload,
  ConversationListResponse,
  ConversationMessagesResponse,
  DeleteDocumentResponse,
  DocumentListResponse,
  UploadDocumentResponse,
} from "@/types/chat";

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function parseErrorMessage(
  response: Response,
  fallback: string,
): Promise<string> {
  try {
    const data = (await response.json()) as {
      message?: string;
      detail?: string;
      details?: Array<{ field?: string; message?: string }>;
    };
    const firstDetail = data.details?.[0]?.message;
    return firstDetail || data.message || data.detail || fallback;
  } catch {
    return fallback;
  }
}

export async function listDocuments(
  limit = 50,
  offset = 0,
): Promise<DocumentListResponse> {
  const response = await fetch(
    `${API_BASE_URL}/documents?limit=${limit}&offset=${offset}`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    throw new ApiError(
      await parseErrorMessage(response, "Không thể tải danh sách tài liệu"),
      response.status,
    );
  }
  return (await response.json()) as DocumentListResponse;
}

export async function uploadDocument(
  file: File,
): Promise<UploadDocumentResponse> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_BASE_URL}/documents/upload`, {
    method: "POST",
    body: formData,
  });
  if (!response.ok) {
    throw new ApiError(
      await parseErrorMessage(
        response,
        `Không thể tải lên file "${file.name}"`,
      ),
      response.status,
    );
  }
  return (await response.json()) as UploadDocumentResponse;
}

export async function deleteDocument(
  docId: number,
): Promise<DeleteDocumentResponse> {
  const response = await fetch(`${API_BASE_URL}/documents/${docId}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    throw new ApiError(
      await parseErrorMessage(response, "Không thể xóa tài liệu"),
      response.status,
    );
  }
  return (await response.json()) as DeleteDocumentResponse;
}

export async function listConversations(
  limit = 30,
  offset = 0,
): Promise<ConversationListResponse> {
  const response = await fetch(
    `${API_BASE_URL}/conversations?limit=${limit}&offset=${offset}`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    throw new ApiError(
      await parseErrorMessage(response, "Không thể tải danh sách hội thoại"),
      response.status,
    );
  }
  return (await response.json()) as ConversationListResponse;
}

export async function getConversationMessages(
  conversationId: string,
  limit = 200,
  signal?: AbortSignal,
): Promise<ConversationMessagesResponse> {
  const response = await fetch(
    `${API_BASE_URL}/conversations/${encodeURIComponent(conversationId)}/messages?limit=${limit}`,
    { cache: "no-store", signal },
  );
  if (!response.ok) {
    throw new ApiError(
      await parseErrorMessage(response, "Không thể tải lịch sử tin nhắn"),
      response.status,
    );
  }
  return (await response.json()) as ConversationMessagesResponse;
}

export interface AgentStreamHandlers {
  onToolCall?: (payload: AgentToolCallPayload) => void;
  onToolResult?: (payload: AgentToolResultPayload) => void;
  onToken?: (text: string) => void;
  onDone?: (payload: AgentDonePayload) => void;
  onError?: (message: string) => void;
}

export async function askAgentStream(
  params: {
    question: string;
    conversationId?: string | null;
    maxSteps?: number;
  },
  handlers: AgentStreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const rawSteps = params.maxSteps ?? 5;
  const clampedMaxSteps = Math.max(1, Math.min(10, Math.round(rawSteps)));

  const body: Record<string, unknown> = {
    question: params.question,
    max_steps: clampedMaxSteps,
  };
  if (params.conversationId) {
    body.conversation_id = params.conversationId;
  }

  const response = await fetch(`${API_BASE_URL}/agent/ask/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify(body),
    signal,
  });

  if (!response.ok) {
    throw new ApiError(
      await parseErrorMessage(response, "Không thể gửi câu hỏi tới Agent"),
      response.status,
    );
  }
  if (!response.body) {
    throw new Error("Không nhận được dữ liệu stream từ server");
  }

  const reader = response.body
    .pipeThrough(new TextDecoderStream())
    .pipeThrough(new EventSourceParserStream())
    .getReader();

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      if (!value?.data) continue;

      let payload: Record<string, unknown>;
      try {
        payload = JSON.parse(value.data) as Record<string, unknown>;
      } catch {
        continue;
      }

      switch (value.event) {
        case "tool_call": {
          const step = typeof payload.step === "number" ? payload.step : 1;
          const toolName =
            typeof payload.tool_name === "string" ? payload.tool_name : "";
          const rawArgs = payload.arguments;
          const args =
            rawArgs && typeof rawArgs === "object" && !Array.isArray(rawArgs)
              ? (rawArgs as Record<string, unknown>)
              : {};
          const toolCallId =
            typeof payload.tool_call_id === "string"
              ? payload.tool_call_id
              : "";
          handlers.onToolCall?.({
            step,
            tool_name: toolName,
            arguments: args,
            tool_call_id: toolCallId,
          });
          break;
        }
        case "tool_result": {
          const step = typeof payload.step === "number" ? payload.step : 1;
          const toolName =
            typeof payload.tool_name === "string" ? payload.tool_name : "";
          const outputPreview =
            typeof payload.output_preview === "string"
              ? payload.output_preview
              : "";
          const toolCallId =
            typeof payload.tool_call_id === "string"
              ? payload.tool_call_id
              : "";
          handlers.onToolResult?.({
            step,
            tool_name: toolName,
            output_preview: outputPreview,
            tool_call_id: toolCallId,
          });
          break;
        }
        case "token":
          if (typeof payload.text === "string") {
            handlers.onToken?.(payload.text);
          }
          break;
        case "done":
          handlers.onDone?.({
            conversation_id:
              typeof payload.conversation_id === "string"
                ? payload.conversation_id
                : "",
            answer:
              typeof payload.answer === "string" ? payload.answer : "",
          });
          break;
        case "error":
          handlers.onError?.(
            typeof payload.message === "string"
              ? payload.message
              : "Lỗi khi Agent xử lý câu trả lời",
          );
          break;
      }
    }
  } finally {
    reader.releaseLock();
  }
}
