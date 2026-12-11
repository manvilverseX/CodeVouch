'use client';

import { useEffect, useState } from 'react';
import { Server } from 'lucide-react';
import { getApiBaseUrl } from '@/lib/api-config';

/**
 * Displays the resolved browser API base URL on the client without leaking
 * the SSR-only internal Docker hostname into hydrated browser UI.
 */
export function ApiEndpointBadge() {
  const [apiBaseUrl, setApiBaseUrl] = useState<string>('');

  useEffect(() => {
    setApiBaseUrl(getApiBaseUrl());
  }, []);

  return (
    <span
      title="Resolved backend API endpoint"
      className="inline-flex w-fit items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 font-mono text-[11px] font-medium text-slate-600"
    >
      <Server className="h-3 w-3 text-slate-400" />
      <span>{apiBaseUrl || 'Resolving API…'}</span>
    </span>
  );
}

export default ApiEndpointBadge;
