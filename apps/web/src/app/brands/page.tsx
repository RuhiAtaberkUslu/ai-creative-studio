import Link from "next/link";
import { Suspense } from "react";
import { connection } from "next/server";
import { BrandCreateForm } from "@/components/brand-create-form";
import { StudioSidebar } from "@/components/studio-sidebar";
import { mediaContentUrl, serverGet } from "@/lib/api";

type BrandListItem = {
  id: string;
  name: string;
  slug: string;
  is_active: boolean;
  has_guideline: boolean;
  primary_logo_id: string | null;
};

function BrandCard({ brand }: { brand: BrandListItem }) {
  return (
    <Link
      href={`/brands/${brand.id}`}
      className="flex items-center gap-4 rounded-xl border border-border bg-surface p-4 transition-colors hover:border-accent/60"
    >
      <div className="flex h-14 w-14 shrink-0 items-center justify-center overflow-hidden rounded-lg border border-border bg-surface-2">
        {brand.primary_logo_id ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={mediaContentUrl(brand.primary_logo_id)}
            alt={`${brand.name} logosu`}
            className="h-full w-full object-contain"
          />
        ) : (
          <span className="text-xs text-muted">logo yok</span>
        )}
      </div>
      <div className="min-w-0">
        <p className="truncate font-medium">{brand.name}</p>
        <p className="truncate text-xs text-muted">/{brand.slug}</p>
        <div className="mt-1 flex gap-2 text-[11px]">
          <span
            className={brand.is_active ? "text-success" : "text-muted"}
          >
            {brand.is_active ? "aktif" : "pasif"}
          </span>
          <span className="text-muted">
            {brand.has_guideline ? "rehber ✓" : "rehber yok"}
          </span>
        </div>
      </div>
    </Link>
  );
}

async function BrandList() {
  await connection();
  let brands: BrandListItem[] = [];
  let error = false;
  try {
    brands = await serverGet<BrandListItem[]>("/api/v1/brands");
  } catch {
    error = true;
  }

  if (error) {
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        Markalar yüklenemedi. API çalışıyor mu?
      </p>
    );
  }

  if (brands.length === 0) {
    return (
      <p className="rounded-xl border border-dashed border-border bg-surface p-8 text-center text-sm text-muted">
        Henüz marka yok. Yukarıdaki formdan ilk markanı oluştur.
      </p>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
      {brands.map((brand) => (
        <BrandCard key={brand.id} brand={brand} />
      ))}
    </div>
  );
}

function ListFallback() {
  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
      {[0, 1, 2].map((i) => (
        <div key={i} className="h-24 animate-pulse rounded-xl bg-surface" />
      ))}
    </div>
  );
}

export default function BrandsPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/brands" />
      <main className="flex-1 p-8">
        <header className="mb-6">
          <h1 className="text-2xl font-semibold">Brand Intelligence</h1>
          <p className="mt-1 text-sm text-muted">
            Sistemin marka hafızası. AI üretimden önce bu bilgileri kullanır.
          </p>
        </header>

        <div className="mb-8 max-w-xl">
          <BrandCreateForm />
        </div>

        <Suspense fallback={<ListFallback />}>
          <BrandList />
        </Suspense>
      </main>
    </div>
  );
}
