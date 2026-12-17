export interface DocumentSummary {
  id: number;
  filename: string;
  content_type: string | null;
  size: number;
  version: number;
  total_chunks: number;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface DocumentListResponse {
  total_documents: number;
  documents: DocumentSummary[];
}

export interface UploadDocumentResponse {
  id: number;
  filename: string;
  content_type: string | null;
  size: number;
  version: number;
  total_chunks: number;
  new_chunks_count: number;
  skipped_chunks_count: number;
  embedded_chunks_count: number;
  saved_vectors_count: number;
  vector_size: number;
}

export interface DeleteDocumentResponse {
  id: number;
  filename: string;
  deleted: boolean;
}

export interface ConversationSummary {
  id: string;
  title: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface ConversationListResponse {
  conversations: ConversationSummary[];
}

export interface PersistedMessage {
  id: number | null;
  role: string;
  content: string;
  created_at: string | null;
}

export interface ConversationMessagesResponse {
  conversation_id: string;
  messages: PersistedMessage[];
}

export interface AgentToolCallPayload {
  step: number;
  tool_name: string;
  arguments: Record<string, unknown>;
  tool_call_id?: string;
}

export interface AgentToolResultPayload {
  step: number;
  tool_name: string;
  output_preview: string;
  tool_call_id?: string;
}

export interface AgentDonePayload {
  conversation_id: string;
  answer: string;
}

export interface AgentToolStep {
  id: string;
  step: number;
  toolName: string;
  arguments: Record<string, unknown>;
  outputPreview?: string;
  status: "running" | "completed";
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  steps?: AgentToolStep[];
  createdAt: string;
  isStreaming?: boolean;
  isError?: boolean;
}
