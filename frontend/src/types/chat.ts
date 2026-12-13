export interface SearchSource {
  doc_id: number;
  filename: string;
  section: string;
  chunk_index: number;
  content: string;
  content_hash: string;
  score: number;
}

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

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: SearchSource[];
  createdAt: string;
  isStreaming?: boolean;
  isError?: boolean;
}
