import { ProduceForm } from "@/components/produce-form";
import { StudioSidebar } from "@/components/studio-sidebar";

export default function ProducePage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/produce" />
      <main className="flex-1 p-8">
        <ProduceForm />
      </main>
    </div>
  );
}
