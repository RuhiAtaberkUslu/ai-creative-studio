import { Suspense } from "react";
import { HealthPanel } from "@/components/health-panel";
import { ProviderStatusCard } from "@/components/provider-status";
import { PageHeader, Skeleton } from "@/components/ui";
import { StudioSidebar } from "@/components/studio-sidebar";

export default function AdminPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/admin" />
      <main className="flex-1 p-8">
        <PageHeader
          title="Yönetici"
          subtitle="Teknik durum: sağlayıcılar, servis sağlığı ve sistem ayarları. Normal
            kullanıcı akışında buraya gerek yok."
        />
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Suspense fallback={<Skeleton className="h-40" />}>
            <HealthPanel />
          </Suspense>
          <Suspense fallback={<Skeleton className="h-40" />}>
            <ProviderStatusCard />
          </Suspense>
        </div>
      </main>
    </div>
  );
}
