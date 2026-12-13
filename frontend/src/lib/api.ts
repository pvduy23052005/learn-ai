import { EventSourceParserStream } from "eventsource-parser/stream";
import type {
  DeleteDocumentResponse,
  DocumentListResponse,
  SearchSource,
  UploadDocumentResponse,
} from "@/types/chat";

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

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
    throw new Error(
      await parseErrorMessage(response, "Không thể tải danh sách tài liệu"),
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
    throw new Error(
      await parseErrorMessage(
        response,
        `Không thể tải lên file "${file.name}"`,
      ),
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
    throw new Error(
      await parseErrorMessage(response, "Không thể xóa tài liệu"),
    );
  }
  return (await response.json()) as DeleteDocumentResponse;
}

export interface AskStreamHandlers {
  onSources?: (sources: SearchSource[]) => void;
  onToken?: (text: string) => void;
  onDone?: (answer: string) => void;
  onError?: (message: string) => void;
}

export async function askDocumentsStream(
  params: { question: string; docId?: number | null; limit?: number },
  handlers: AskStreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const body: Record<string, unknown> = { question: params.question };
  if (params.docId && params.docId >= 1) body.doc_id = params.docId;
  if (params.limit && params.limit >= 1) body.limit = params.limit;

  const response = await fetch(`${API_BASE_URL}/documents/ask/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify(body),
    signal,
  });

  if (!response.ok) {
    throw new Error(
      await parseErrorMessage(response, "Không thể gửi câu hỏi tới server"),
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
        case "sources":
          handlers.onSources?.((payload.sources as SearchSource[]) ?? []);
          break;
        case "token":
          if (typeof payload.text === "string") {
            handlers.onToken?.(payload.text);
          }
          break;
        case "done":
          handlers.onDone?.(
            typeof payload.answer === "string" ? payload.answer : "",
          );
          break;
        case "error":
          handlers.onError?.(
            typeof payload.message === "string"
              ? payload.message
              : "Lỗi khi tạo câu trả lời",
          );
          break;
      }
    }
  } finally {
    reader.releaseLock();
  }
}
