import { ControlRoom } from "@/components/control-room";
import { StudioSidebar } from "@/components/studio-sidebar";
import { PageHeader } from "@/components/ui";

export default function AgentPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/agent" />
      <main className="flex-1 p-8">
        <PageHeader
          title="Kontrol Odası"
          subtitle="Ajanın kalıcı stratejisi ve gerekçeli karar günlüğü. Ajan önerir; yayın onaylıdır ve kapalıdır."
        />
        <ControlRoom />
      </main>
    </div>
  );
}
