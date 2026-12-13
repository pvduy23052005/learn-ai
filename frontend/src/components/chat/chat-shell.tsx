"use client";

import { ChatComposer } from "@/components/chat/chat-composer";
import { ChatHeader } from "@/components/chat/chat-header";
import { DocumentBar } from "@/components/chat/document-bar";
import { MessageList } from "@/components/chat/message-list";
import { useChat } from "@/hooks/use-chat";

export function ChatShell() {
  const {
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
  } = useChat();

  const selectedDoc = documents.find((doc) => doc.id === selectedDocId);
  const activeScopeLabel = selectedDoc
    ? selectedDoc.filename
    : "Tất cả tài liệu";

  return (
    <div className="flex h-dvh flex-col bg-gradient-to-b from-orange-50/45 via-white to-red-50/30">
      <ChatHeader
        documentCount={documents.length}
        canClear={messages.length > 0 || isStreaming}
        onClearChat={clearChat}
      />

      <DocumentBar
        documents={documents}
        selectedDocId={selectedDocId}
        isLoading={isLoadingDocs}
        onSelectDoc={setSelectedDocId}
        onRemoveDoc={removeDocument}
      />

      <MessageList messages={messages} onSelectPrompt={sendMessage} />

      <ChatComposer
        isStreaming={isStreaming}
        isUploading={isUploading}
        activeScopeLabel={activeScopeLabel}
        onSend={sendMessage}
        onStop={stopStreaming}
        onUploadFiles={uploadFiles}
      />
    </div>
  );
}
