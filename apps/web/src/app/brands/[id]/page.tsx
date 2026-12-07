import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { connection } from "next/server";
import { AssetManager, type BrandAsset } from "@/components/asset-manager";
import { BrandReferenceExtractor } from "@/components/brand-reference-extractor";
import { BrandVoiceEditor } from "@/components/brand-voice-editor";
import {
  GuidelineEditor,
  type Guideline,
} from "@/components/guideline-editor";
import { StudioSidebar } from "@/components/studio-sidebar";
import { ApiError, serverGet } from "@/lib/api";

type Brand = {
  id: string;
  name: string;
  slug: string;
  is_active: boolean;
  created_at: string;
};

async function BrandDetail({ id }: { id: string }) {
  await connection();

  let brand: Brand;
  let guideline: Guideline;
  let assets: BrandAsset[];

  try {
    [brand, guideline, assets] = await Promise.all([
      serverGet<Brand>(`/api/v1/brands/${id}`),
      serverGet<Guideline>(`/api/v1/brands/${id}/guideline`),
      serverGet<BrandAsset[]>(`/api/v1/brands/${id}/assets`),
    ]);
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) notFound();
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        Marka yüklenemedi. API çalışıyor mu?
      </p>
    );
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">{brand.name}</h1>
        <p className="mt-1 text-sm text-muted">
          /{brand.slug} · {brand.is_active ? "aktif" : "pasif"}
        </p>
      </header>

      <BrandReferenceExtractor brandId={brand.id} />
      <BrandVoiceEditor brandId={brand.id} />
      <GuidelineEditor brandId={brand.id} initial={guideline} />
      <AssetManager brandId={brand.id} assets={assets} />
    </div>
  );
}

export default async function BrandPage(props: PageProps<"/brands/[id]">) {
  const { id } = await props.params;

  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/brands" />
      <main className="flex-1 p-8">
        <Link href="/brands" className="text-sm text-muted hover:underline">
          ← Markalar
        </Link>
        <div className="mt-2">
        <Suspense
          fallback={<div className="h-64 animate-pulse rounded-xl bg-surface" />}
        >
          <BrandDetail id={id} />
        </Suspense>
        </div>
      </main>
    </div>
  );
}
