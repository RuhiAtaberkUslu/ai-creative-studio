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
