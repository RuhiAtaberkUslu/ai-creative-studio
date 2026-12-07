import { Suspense } from "react";
import { HealthPanel } from "@/components/health-panel";
import { ProviderStatusCard } from "@/components/provider-status";
import { StudioSidebar } from "@/components/studio-sidebar";

export default function AdminPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/admin" />
      <main className="flex-1 p-8">
        <header className="mb-6">
          <h1 className="text-2xl font-semibold">Yönetici</h1>
          <p className="mt-1 text-sm text-muted">
            Teknik durum: sağlayıcılar, servis sağlığı ve sistem ayarları. Normal
            kullanıcı akışında buraya gerek yok.
          </p>
        </header>
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Suspense fallback={<div className="h-40 animate-pulse rounded-xl bg-surface" />}>
            <HealthPanel />
          </Suspense>
          <Suspense fallback={<div className="h-40 animate-pulse rounded-xl bg-surface" />}>
            <ProviderStatusCard />
          </Suspense>
        </div>
      </main>
    </div>
  );
}
