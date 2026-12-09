import type { components, operations, paths } from '@/types/api';

export type ApiPaths = paths;
export type ApiOperations = operations;
export type ApiSchemas = components['schemas'];

// System
export type AppEnv = ApiSchemas['AppEnv'];
export type HealthResponse = ApiSchemas['HealthResponse'];

// Errors
export type ErrorDetail = ApiSchemas['ErrorDetail'];
export type ErrorEnvelope = ApiSchemas['ErrorEnvelope'];
export type HTTPValidationError = ApiSchemas['HTTPValidationError'];
export type ValidationError = ApiSchemas['ValidationError'];

// Runs & Stage Execution
export type FaultMode = ApiSchemas['FaultMode'];
export type RunStatus = ApiSchemas['RunStatus'];
export type CreateRunRequest = ApiSchemas['CreateRunRequest'];
export type RunExecuteRequest = ApiSchemas['RunExecuteRequest'];
export type RunExecuteResponse = ApiSchemas['RunExecuteResponse'];
export type RunResponse = ApiSchemas['RunResponse'];
export type TokenLedgerEntry = ApiSchemas['TokenLedgerEntry'];

// Stage 1: Extracted Rules
export type RuleCategory = ApiSchemas['RuleCategory'];
export type SourceLineRange = ApiSchemas['SourceLineRange'];
export type SourceLocation = ApiSchemas['SourceLocation'];
export type ExtractedRule = ApiSchemas['ExtractedRule'];

// Stage 2: Fixtures & Parity
export type FixtureOrigin = ApiSchemas['FixtureOrigin'];
export type FixtureSplit = ApiSchemas['FixtureSplit'];
export type CanonicalFixture = ApiSchemas['CanonicalFixture'];
export type DiffKind = ApiSchemas['DiffKind'];
export type FieldDiff = ApiSchemas['FieldDiff'];
export type OutputChannel = ApiSchemas['OutputChannel'];
export type ParityVerdict = ApiSchemas['ParityVerdict'];
export type ParityResult = ApiSchemas['ParityResult'];

// Stage 3: Changes & Review
export type ChangeReviewState = ApiSchemas['ChangeReviewState'];
export type ReviewAction = ApiSchemas['ReviewAction'];
export type ChangeUnit = ApiSchemas['ChangeUnit'];
export type ChangeListResponse = ApiSchemas['ChangeListResponse'];
export type ChangeReviewRequest = ApiSchemas['ChangeReviewRequest'];
export type ChangeReviewResponse = ApiSchemas['ChangeReviewResponse'];

// Audit
export type AuditEvent = ApiSchemas['AuditEvent'];
export type AuditTrailResponse = ApiSchemas['AuditTrailResponse'];
