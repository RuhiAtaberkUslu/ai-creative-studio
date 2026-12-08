import { ControlRoom } from "@/components/control-room";
import { StudioSidebar } from "@/components/studio-sidebar";

export default function AgentPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/agent" />
      <main className="flex-1 p-8">
        <header className="mb-6">
          <h1 className="text-2xl font-semibold">Kontrol Odası</h1>
          <p className="mt-1 text-sm text-muted">
            Ajanın kalıcı stratejisi ve gerekçeli karar günlüğü. Ajan önerir; yayın yine
            onaylıdır ve kapalıdır.
          </p>
        </header>
        <ControlRoom />
      </main>
    </div>
  );
}
