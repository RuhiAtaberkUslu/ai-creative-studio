/**
 * Sunucu tarafında API taban adresini çözer.
 *
 * Konteyner içinde web, API'ye servis adıyla (http://api:8000) ulaşır;
 * tarayıcı için NEXT_PUBLIC_API_BASE_URL kullanılır.
 */
export function getServerApiBaseUrl(): string {
  return (
    process.env.API_INTERNAL_URL ??
    process.env.NEXT_PUBLIC_API_BASE_URL ??
    "http://localhost:8000"
  );
}

export function getPublicApiBaseUrl(): string {
  return process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

/** Sunucu bileşenlerinden API'ye GET isteği. */
export async function serverGet<T>(path: string): Promise<T> {
  const res = await fetch(`${getServerApiBaseUrl()}${path}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new ApiError(`API isteği başarısız: ${path}`, res.status);
  }
  return (await res.json()) as T;
}

/** Medya içeriğinin tarayıcıdan erişilebilir URL'i. */
export function mediaContentUrl(mediaId: string): string {
  return `${getPublicApiBaseUrl()}/api/v1/media/${mediaId}/content`;
}
