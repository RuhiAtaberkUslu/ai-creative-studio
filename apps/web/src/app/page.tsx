import { Suspense } from "react";
import { HealthPanel } from "@/components/health-panel";
import { StudioSidebar } from "@/components/studio-sidebar";

function HealthFallback() {
  return (
    <div className="rounded-xl border border-border bg-surface p-5">
      <div className="h-4 w-40 animate-pulse rounded bg-surface-2" />
      <div className="mt-4 space-y-2">
        <div className="h-9 w-full animate-pulse rounded-lg bg-surface-2" />
        <div className="h-9 w-full animate-pulse rounded-lg bg-surface-2" />
      </div>
    </div>
  );
}

export default function Home() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/" />
      <main className="flex-1 p-8">
        <header className="mb-8">
          <h1 className="text-2xl font-semibold">Dashboard</h1>
          <p className="mt-1 text-sm text-muted">
            Hoş geldiniz. Aşağıda sistem altyapısının canlı durumu yer alır.
          </p>
        </header>

        <div className="grid max-w-4xl grid-cols-1 gap-6 md:grid-cols-2">
          <Suspense fallback={<HealthFallback />}>
            <HealthPanel />
          </Suspense>

          <div className="rounded-xl border border-border bg-surface p-5">
            <h3 className="text-sm font-medium">Proje Durumu</h3>
            <p className="mt-2 text-sm text-muted">
              Şu anda <strong className="text-foreground">PHASE 1 — Foundation</strong>{" "}
              geliştiriliyor. Modüller tamamlandıkça gerçek verilerle aktifleşir;
              henüz hazır olmayan modüller &quot;yakında&quot; olarak işaretlidir.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
