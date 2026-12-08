import { ChatRoom } from "@/components/chat-room";
import { StudioSidebar } from "@/components/studio-sidebar";

export default function ChatPage() {
  return (
    <div className="flex h-screen">
      <StudioSidebar active="/chat" />
      <main className="flex min-h-0 flex-1 flex-col p-6">
        <div className="mb-4">
          <h1 className="text-xl font-semibold">Asistan</h1>
          <p className="mt-0.5 text-sm text-muted">
            Sohbet et; asistan sistemdeki araçları kullanır. Yaptığın işlemler tüm oturumlara
            yansır.
          </p>
        </div>
        <div className="min-h-0 flex-1">
          <ChatRoom />
        </div>
      </main>
    </div>
  );
}
