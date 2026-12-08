import { ChatRoom } from "@/components/chat-room";
import { StudioSidebar } from "@/components/studio-sidebar";

export default function ChatPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/chat" />
      <main className="flex-1 p-8">
        <header className="mb-6">
          <h1 className="text-2xl font-semibold">Asistan</h1>
          <p className="mt-1 text-sm text-muted">
            Sohbet et; asistan sistemdeki araçları kullanır. Göster, onayla, ekle — hepsi
            buradan. Yaptığın işlemler tüm oturumlara yansır.
          </p>
        </header>
        <ChatRoom />
      </main>
    </div>
  );
}
