import { getApiBaseUrl } from '@/lib/api-config';
import type {
  ApiOperations,
  AuditTrailResponse,
  ChangeListResponse,
  ChangeReviewRequest,
  ChangeReviewResponse,
  CreateRunRequest,
  ErrorEnvelope,
  FaultMode,
  HealthResponse,
  HTTPValidationError,
  RunExecuteRequest,
  RunExecuteResponse,
  RunResponse,
} from '@/lib/api-types';

export type GetRunAuditParams = NonNullable<
  ApiOperations['get_run_audit_api_runs__run_id__audit_get']['parameters']['query']
>;

/** Long enough for a public host to wake a sleeping server. */
const READ_TIMEOUT_MS = 60_000;

export interface ApiRequestOptions {
  /** Optional C12 fault injection mode sent via `X-CodeVouch-Fault` header. */
  faultMode?: FaultMode | null;
  /** The visitor's own Gemini key, sent via `X-Gemini-Api-Key`. Never put it in a URL. */
  apiKey?: string;
}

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
    faultMode?: FaultMode | null;
    apiKey?: string;
  },
): Promise<TResponse> {
  const headers: Record<string, string> = {
    Accept: 'application/json',
  };

  if (options.faultMode) {
    headers['X-CodeVouch-Fault'] = options.faultMode;
  }

  if (options.apiKey) {
    headers['X-Gemini-Api-Key'] = options.apiKey;
  }

  const init: RequestInit = {
    method: options.method,
    headers,
    // Reads answer quickly. Posts can run the whole pipeline, so they are left to finish.
    signal: options.method === 'GET' ? AbortSignal.timeout(READ_TIMEOUT_MS) : undefined,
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
 * Check backend service health (`GET /api/health`).
 */
export function getHealth(options?: ApiRequestOptions): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/api/health', {
    method: 'GET',
    faultMode: options?.faultMode,
  });
}

/** Ask whether a Gemini key works (`POST /api/gemini-key/check`). Resolves if it does, throws if not. */
export async function checkGeminiKey(apiKey: string): Promise<void> {
  await requestJson('/api/gemini-key/check', { method: 'POST', apiKey });
}

/**
 * List all runs currently recorded in the backend (`GET /api/runs`).
 */
export function listRuns(options?: ApiRequestOptions): Promise<RunResponse[]> {
  return requestJson<RunResponse[]>('/api/runs', {
    method: 'GET',
    faultMode: options?.faultMode,
  });
}

/** One saved run (`GET /api/runs/{run_id}`). */
export function getRun(runId: string): Promise<RunResponse> {
  return requestJson<RunResponse>(`/api/runs/${encodeURIComponent(runId)}`, { method: 'GET' });
}

/**
 * Create a new modernization run for a pinned COBOL module (`POST /api/runs`).
 */
export function createRun(
  payload: CreateRunRequest,
  options?: ApiRequestOptions,
): Promise<RunResponse> {
  return requestJson<RunResponse>('/api/runs', {
    method: 'POST',
    body: payload,
    hasBody: true,
    faultMode: options?.faultMode,
  });
}

/**
 * Execute Stages 1–3 for an existing run (`POST /api/runs/{run_id}/execute`).
 */
export function executeRun(
  runId: string,
  payload?: RunExecuteRequest | null,
  options?: ApiRequestOptions,
): Promise<RunExecuteResponse> {
  return requestJson<RunExecuteResponse>(`/api/runs/${encodeURIComponent(runId)}/execute`, {
    method: 'POST',
    body: payload,
    hasBody: payload !== undefined,
    faultMode: options?.faultMode,
    apiKey: options?.apiKey,
  });
}

/**
 * List reviewable change units for a run (`GET /api/runs/{run_id}/changes`).
 */
export function listRunChanges(
  runId: string,
  options?: ApiRequestOptions,
): Promise<ChangeListResponse> {
  return requestJson<ChangeListResponse>(`/api/runs/${encodeURIComponent(runId)}/changes`, {
    method: 'GET',
    faultMode: options?.faultMode,
  });
}

/**
 * Submit an accept, edit, or reject decision for a change unit (`POST /api/runs/{run_id}/changes/{change_id}/review`).
 */
export function reviewChange(
  runId: string,
  changeId: string,
  payload: ChangeReviewRequest,
  options?: ApiRequestOptions,
): Promise<ChangeReviewResponse> {
  return requestJson<ChangeReviewResponse>(
    `/api/runs/${encodeURIComponent(runId)}/changes/${encodeURIComponent(changeId)}/review`,
    {
      method: 'POST',
      body: payload,
      hasBody: true,
      faultMode: options?.faultMode,
    },
  );
}

/**
 * Fetch and verify the cryptographic audit chain for a run (`GET /api/runs/{run_id}/audit`).
 */
export function getRunAudit(
  runId: string,
  params?: GetRunAuditParams,
  options?: ApiRequestOptions,
): Promise<AuditTrailResponse> {
  return requestJson<AuditTrailResponse>(`/api/runs/${encodeURIComponent(runId)}/audit`, {
    method: 'GET',
    query: params,
    faultMode: options?.faultMode,
  });
}

/**
 * Exercise C12 fault-recovery middleware in APP_ENV=dev|demo (`POST /api/runs/{run_id}/fault-probe`).
 */
export function probeFaultRecovery(
  runId: string,
  options?: ApiRequestOptions,
): Promise<unknown> {
  return requestJson<unknown>(`/api/runs/${encodeURIComponent(runId)}/fault-probe`, {
    method: 'POST',
    faultMode: options?.faultMode,
  });
}

export interface ManualCheckRecord {
  n: number;
  module: string;
  case_id: string;
  reviewer: string;
  duration_s: number;
  matched_expected: boolean;
}

export async function listManualChecks(): Promise<ManualCheckRecord[]> {
  try {
    return await requestJson<ManualCheckRecord[]>('/api/manual-checks', { method: 'GET' });
  } catch {
    return [];
  }
}
