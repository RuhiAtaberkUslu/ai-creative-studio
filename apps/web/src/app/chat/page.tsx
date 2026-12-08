import { ChatRoom } from "@/components/chat-room";
import { StudioSidebar } from "@/components/studio-sidebar";

export default function ChatPage() {
  return (
    <div className="flex h-screen">
      <StudioSidebar active="/chat" />
      <main className="flex min-h-0 flex-1 flex-col p-4 sm:p-6">
        <div className="min-h-0 flex-1">
          <ChatRoom />
        </div>
      </main>
    </div>
  );
}
