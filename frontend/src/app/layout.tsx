import type { Metadata } from "next";
import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import "./globals.css";

export const metadata: Metadata = {
  title: "Trợ lý AI Agent",
  description:
    "Chatbot AI Agent ReAct lưu lịch sử hội thoại dài hạn với Next.js & FastAPI",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="vi" className="h-full antialiased">
      <body className="min-h-full flex flex-col bg-background text-foreground">
        <TooltipProvider>
          {children}
          <Toaster richColors position="top-right" theme="light" />
        </TooltipProvider>
      </body>
    </html>
  );
}
