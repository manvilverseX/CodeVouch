import { getApiBaseUrl } from '@/lib/api-config';
import type {
  ApiOperations,
  AuditTrailResponse,
  ChangeListResponse,
  ChangeReviewRequest,
  ChangeReviewResponse,
  CreateRunRequest,
  ErrorEnvelope,
  HTTPValidationError,
  RunExecuteRequest,
  RunExecuteResponse,
  RunResponse,
} from '@/lib/api-types';

export type GetRunAuditParams = NonNullable<
  ApiOperations['get_run_audit_api_runs__run_id__audit_get']['parameters']['query']
>;

/**
 * Structured error thrown by API client helpers for non-2xx or malformed responses.
 * Preserves HTTP status alongside C9 ErrorEnvelope fields or FastAPI HTTPValidationError details.
 */
export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly retryable: boolean;
  readonly attempt: number;
  readonly envelope?: ErrorEnvelope;
  readonly validationDetail?: HTTPValidationError['detail'];

  constructor(options: {
    status: number;
    code: string;
    message: string;
    retryable?: boolean;
    attempt?: number;
    envelope?: ErrorEnvelope;
    validationDetail?: HTTPValidationError['detail'];
  }) {
    super(options.message);
    this.name = 'ApiClientError';
    this.status = options.status;
    this.code = options.code;
    this.retryable = options.retryable ?? false;
    this.attempt = options.attempt ?? 1;
    this.envelope = options.envelope;
    this.validationDetail = options.validationDetail;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function isErrorEnvelope(value: unknown): value is ErrorEnvelope {
  if (!isRecord(value) || !isRecord(value.error)) {
    return false;
  }
  return typeof value.error.code === 'string' && typeof value.error.message === 'string';
}

function isHttpValidationError(value: unknown): value is HTTPValidationError {
  return isRecord(value) && Array.isArray(value.detail);
}

function formatValidationDetail(detail: NonNullable<HTTPValidationError['detail']>): string {
  if (detail.length === 0) {
    return 'Request validation failed.';
  }
  return detail
    .map((item) => {
      const location = Array.isArray(item.loc) && item.loc.length > 0 ? item.loc.join('.') : 'body';
      return `${location}: ${item.msg}`;
    })
    .join('; ');
}

function parseJsonSafely(rawText: string): { ok: true; data: unknown } | { ok: false } {
  if (!rawText.trim()) {
    return { ok: false };
  }
  try {
    return { ok: true, data: JSON.parse(rawText) as unknown };
  } catch {
    return { ok: false };
  }
}

function buildApiError(status: number, statusText: string, rawText: string, parsed: unknown): ApiClientError {
  if (isErrorEnvelope(parsed)) {
    const { code, message, retryable, attempt } = parsed.error;
    return new ApiClientError({
      status,
      code,
      message,
      retryable: typeof retryable === 'boolean' ? retryable : false,
      attempt: typeof attempt === 'number' ? attempt : 1,
      envelope: parsed,
    });
  }

  if (isHttpValidationError(parsed)) {
    const detail = parsed.detail ?? [];
    return new ApiClientError({
      status,
      code: 'HTTP_VALIDATION_ERROR',
      message: formatValidationDetail(detail),
      retryable: false,
      attempt: 1,
      validationDetail: detail,
    });
  }

  const fallbackText = rawText.trim() || statusText || 'Request failed';
  return new ApiClientError({
    status,
    code: `HTTP_${status}`,
    message: `HTTP ${status}: ${fallbackText}`,
    retryable: status === 429 || status >= 500,
    attempt: 1,
  });
}

function buildUrl(path: string, query?: Record<string, string | number | null | undefined>): string {
  const baseUrl = getApiBaseUrl().replace(/\/+$/, '');
  const search = new URLSearchParams();

  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined && value !== null) {
        search.set(key, String(value));
      }
    }
  }

  const queryString = search.toString();
  return queryString ? `${baseUrl}${path}?${queryString}` : `${baseUrl}${path}`;
}

async function requestJson<TResponse>(
  path: string,
  options: {
    method: 'GET' | 'POST';
    body?: unknown;
    hasBody?: boolean;
    query?: Record<string, string | number | null | undefined>;
  },
): Promise<TResponse> {
  const headers: Record<string, string> = {
    Accept: 'application/json',
  };

  const init: RequestInit = {
    method: options.method,
    headers,
  };

  if (options.hasBody) {
    headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(options.body);
  }

  const response = await fetch(buildUrl(path, options.query), init);
  const rawText = await response.text();
  const parsedResult = parseJsonSafely(rawText);

  if (!response.ok) {
    throw buildApiError(
      response.status,
      response.statusText,
      rawText,
      parsedResult.ok ? parsedResult.data : undefined,
    );
  }

  if (!parsedResult.ok) {
    throw new ApiClientError({
      status: response.status,
      code: 'INVALID_JSON_RESPONSE',
      message: `Expected JSON response from ${path} (HTTP ${response.status}).`,
      retryable: false,
      attempt: 1,
    });
  }

  return parsedResult.data as TResponse;
}

/**
 * Create a new modernization run for a pinned COBOL module (`POST /api/runs`).
 */
export function createRun(payload: CreateRunRequest): Promise<RunResponse> {
  return requestJson<RunResponse>('/api/runs', {
    method: 'POST',
    body: payload,
    hasBody: true,
  });
}

/**
 * Execute Stages 1–3 for an existing run (`POST /api/runs/{run_id}/execute`).
 */
export function executeRun(
  runId: string,
  payload?: RunExecuteRequest | null,
): Promise<RunExecuteResponse> {
  return requestJson<RunExecuteResponse>(`/api/runs/${encodeURIComponent(runId)}/execute`, {
    method: 'POST',
    body: payload,
    hasBody: payload !== undefined,
  });
}

/**
 * List reviewable change units for a run (`GET /api/runs/{run_id}/changes`).
 */
export function listRunChanges(runId: string): Promise<ChangeListResponse> {
  return requestJson<ChangeListResponse>(`/api/runs/${encodeURIComponent(runId)}/changes`, {
    method: 'GET',
  });
}

/**
 * Submit an accept, edit, or reject decision for a change unit (`POST /api/runs/{run_id}/changes/{change_id}/review`).
 */
export function reviewChange(
  runId: string,
  changeId: string,
  payload: ChangeReviewRequest,
): Promise<ChangeReviewResponse> {
  return requestJson<ChangeReviewResponse>(
    `/api/runs/${encodeURIComponent(runId)}/changes/${encodeURIComponent(changeId)}/review`,
    {
      method: 'POST',
      body: payload,
      hasBody: true,
    },
  );
}

/**
 * Fetch and verify the cryptographic audit chain for a run (`GET /api/runs/{run_id}/audit`).
 */
export function getRunAudit(runId: string, params?: GetRunAuditParams): Promise<AuditTrailResponse> {
  return requestJson<AuditTrailResponse>(`/api/runs/${encodeURIComponent(runId)}/audit`, {
    method: 'GET',
    query: params,
  });
}
