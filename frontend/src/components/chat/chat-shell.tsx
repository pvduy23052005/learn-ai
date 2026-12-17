"use client";

import { useRef, useState } from "react";
import { ChatComposer } from "@/components/chat/chat-composer";
import { ChatHeader } from "@/components/chat/chat-header";
import { ConversationSidebar } from "@/components/chat/conversation-sidebar";
import { DocumentBar } from "@/components/chat/document-bar";
import { MessageList } from "@/components/chat/message-list";
import { useChat } from "@/hooks/use-chat";
import type { DocumentSummary } from "@/types/chat";

export function ChatShell() {
  const {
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
  } = useChat();

  const [isSidebarDesktopOpen, setIsSidebarDesktopOpen] = useState(true);
  const [isSidebarMobileOpen, setIsSidebarMobileOpen] = useState(false);
  const [showDocuments, setShowDocuments] = useState(true);
  const [draft, setDraft] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  const handleToggleSidebar = () => {
    if (
      typeof window !== "undefined" &&
      window.matchMedia("(min-width: 1024px)").matches
    ) {
      setIsSidebarDesktopOpen((prev) => !prev);
    } else {
      setIsSidebarMobileOpen((prev) => !prev);
    }
  };

  const handleMentionDoc = (doc: DocumentSummary) => {
    const mention = `trong tài liệu "${doc.filename}" (doc_id=${doc.id})`;
    setDraft((prev) => {
      const trimmedEnd = prev.trimEnd();
      if (!trimmedEnd) return `${mention}: `;
      return `${trimmedEnd} ${mention} `;
    });
    textareaRef.current?.focus();
  };

  const conversationStatusLabel = activeConversationId
    ? `Đang nối tiếp hội thoại · #${activeConversationId.slice(0, 8)}`
    : "Hội thoại mới · Tự động lưu vào lịch sử";

  return (
    <div className="flex h-dvh overflow-hidden bg-background">
      <ConversationSidebar
        conversations={conversations}
        activeConversationId={activeConversationId}
        isLoading={isLoadingConversations}
        isLoadingMore={isLoadingMoreConversations}
        hasMore={hasMoreConversations}
        isOpenDesktop={isSidebarDesktopOpen}
        isOpenMobile={isSidebarMobileOpen}
        onCloseMobile={() => setIsSidebarMobileOpen(false)}
        onSelectConversation={(id) => {
          void selectConversation(id);
        }}
        onNewConversation={startNewConversation}
        onRefresh={() => {
          void refreshConversations();
        }}
        onLoadMore={() => {
          void loadMoreConversations();
        }}
      />

      <div className="flex min-w-0 flex-1 flex-col bg-gradient-to-b from-emerald-50/45 via-white to-green-50/35">
        <ChatHeader
          conversationTitle={activeConversation?.title ?? null}
          hasActiveConversation={Boolean(activeConversationId)}
          documentCount={documents.length}
          showDocuments={showDocuments}
          canStartNew={
            Boolean(activeConversationId) || messages.length > 0 || isStreaming
          }
          onToggleSidebar={handleToggleSidebar}
          onToggleDocuments={() => setShowDocuments((prev) => !prev)}
          onNewConversation={startNewConversation}
        />

        {showDocuments && (
          <DocumentBar
            documents={documents}
            isLoading={isLoadingDocs}
            onMentionDoc={handleMentionDoc}
            onRemoveDoc={removeDocument}
          />
        )}

        <MessageList
          messages={messages}
          isLoading={isLoadingMessages}
          onSelectPrompt={sendMessage}
        />

        <ChatComposer
          draft={draft}
          onDraftChange={setDraft}
          textareaRef={textareaRef}
          isStreaming={isStreaming}
          isUploading={isUploading}
          maxSteps={maxSteps}
          onMaxStepsChange={setMaxSteps}
          conversationStatusLabel={conversationStatusLabel}
          onSend={sendMessage}
          onStop={stopStreaming}
          onUploadFiles={uploadFiles}
        />
      </div>
    </div>
  );
}
