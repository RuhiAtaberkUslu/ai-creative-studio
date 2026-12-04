import { Suspense } from "react";
import { HealthPanel } from "@/components/health-panel";

type Module = {
  name: string;
  status: "active" | "planned";
};

const MODULES: Module[] = [
  { name: "Dashboard", status: "active" },
  { name: "Brand Intelligence", status: "planned" },
  { name: "Campaign Creator", status: "planned" },
  { name: "AI Design Studio", status: "planned" },
  { name: "AI Motion Studio", status: "planned" },
  { name: "Video Editor", status: "planned" },
  { name: "Catalog Builder", status: "planned" },
  { name: "Template Engine", status: "planned" },
  { name: "Quality Control", status: "planned" },
];

function Sidebar() {
  return (
    <aside className="flex w-64 shrink-0 flex-col border-r border-border bg-surface">
      <div className="border-b border-border px-5 py-4">
        <p className="text-sm font-semibold tracking-wide">AI CREATIVE STUDIO</p>
        <p className="mt-0.5 text-xs text-muted">
          Private Tourism Creative Department
        </p>
      </div>
      <nav className="flex-1 space-y-1 p-3">
        {MODULES.map((module) => (
          <div
            key={module.name}
            className={`flex items-center justify-between rounded-lg px-3 py-2 text-sm ${
              module.status === "active"
                ? "bg-accent text-accent-fg"
                : "text-muted"
            }`}
          >
            <span>{module.name}</span>
            {module.status === "planned" ? (
              <span className="text-[10px] uppercase tracking-wide">yakında</span>
            ) : null}
          </div>
        ))}
      </nav>
      <div className="border-t border-border px-5 py-3 text-xs text-muted">
        PHASE 1 — Foundation
      </div>
    </aside>
  );
}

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
      <Sidebar />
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
