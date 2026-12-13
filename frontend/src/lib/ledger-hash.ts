import type { AuditEvent } from '@/lib/api-types';

/** Same hash as `compute_event_hash` in backend/audit/ledger.py (C8). */
const GENESIS = '0'.repeat(64);

function canonicalJson(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(',')}]`;
  if (value && typeof value === 'object') {
    const obj = value as Record<string, unknown>;
    return `{${Object.keys(obj)
      .sort()
      .map((key) => `${JSON.stringify(key)}:${canonicalJson(obj[key])}`)
      .join(',')}}`;
  }
  return JSON.stringify(value ?? null);
}

async function sha256(text: string): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('');
}

/** Browsers expose hashing only on https and localhost. */
export const canHash = () => typeof crypto !== 'undefined' && Boolean(crypto.subtle);

/**
 * Walks the chain from the start, feeding each recomputed hash into the next event, so one
 * altered event changes its own hash and every later one.
 */
export async function recomputeChain(events: AuditEvent[]): Promise<string[]> {
  const out: string[] = [];
  let prev = GENESIS;
  for (const [seq, event] of Array.from(events.entries())) {
    prev = await sha256(
      prev +
        canonicalJson({
          seq,
          run_id: event.run_id ?? '',
          event_type: event.event_type,
          timestamp: event.timestamp.replace(/Z$/, '+00:00'),
          payload: event.payload ?? {},
        }),
    );
    out.push(prev);
  }
  return out;
}
