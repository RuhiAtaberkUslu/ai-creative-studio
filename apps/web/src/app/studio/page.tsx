import { Suspense } from "react";
import { connection } from "next/server";
import { StudioClient } from "@/components/studio-client";
import { StudioSidebar } from "@/components/studio-sidebar";
import { serverGet } from "@/lib/api";

type Template = {
  id: string;
  name: string;
  category: string;
  palette: { primary?: string; primary_dark?: string };
};

async function StudioData() {
  await connection();
  let templates: Template[] = [];
  try {
    templates = await serverGet<Template[]>("/api/v1/templates");
  } catch {
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        Temalar yüklenemedi. API çalışıyor mu?
      </p>
    );
  }

  if (templates.length === 0) {
    return (
      <p className="rounded-xl border border-dashed border-border bg-surface p-8 text-center text-sm text-muted">
        Henüz tema yok. `POST /api/v1/templates/seed` ile varsayılan temaları
        oluşturun.
      </p>
    );
  }

  return <StudioClient templates={templates} />;
}

export default function StudioPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/studio" />
      <main className="flex-1 p-8">
        <header className="mb-6">
          <h1 className="text-2xl font-semibold">Tasarım Stüdyosu</h1>
          <p className="mt-1 text-sm text-muted">
            Tema seç, tur verisiyle gerçek postu oluştur. Tüm metinler ayrı katman
            olarak basılır.
          </p>
        </header>
        <Suspense
          fallback={<div className="h-96 animate-pulse rounded-xl bg-surface" />}
        >
          <StudioData />
        </Suspense>
      </main>
    </div>
  );
}
