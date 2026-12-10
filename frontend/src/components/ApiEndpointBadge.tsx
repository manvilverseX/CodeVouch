'use client';

import { useEffect, useState } from 'react';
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
    <span className="inline-flex w-fit items-center rounded-full border border-slate-700 bg-slate-900 px-3 py-1 text-xs font-mono text-slate-300">
      API: {apiBaseUrl || 'Resolving…'}
    </span>
  );
}

export default ApiEndpointBadge;
