/**
 * Resolves the backend API base URL for both Next.js server rendering and
 * browser requests.
 */
export function getApiBaseUrl(): string {
  if (typeof window === 'undefined') {
    return process.env.API_INTERNAL_URL || 'http://backend:8000';
  }
  return process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
}
