/**
 * Types of the D1 web contract (interface I-6), generated from
 * packages/contracts/openapi/gateway-d1.yaml with `npm run gen:api`. Do not edit by hand.
 */
import type { components } from "../../../../packages/contracts/generated/gateway-d1";

type S = components["schemas"];

export type ErrorCode = S["ErrorCode"];
export type ErrorResponse = S["ErrorResponse"];
export type CategoryCounts = S["CategoryCounts"];
export type PrivacyDecision = S["PrivacyDecision"];
export type ChatCompletionRequest = S["ChatCompletionRequest"];
export type ChatCompletionResponse = S["ChatCompletionResponse"];
export type ChatMessage = S["ChatMessage"];
export type ModelList = S["ModelList"];
export type Model = S["Model"];
export type PrivacyPreviewRequest = S["PrivacyPreviewRequest"];
export type PrivacyPreviewResponse = S["PrivacyPreviewResponse"];
export type Me = S["Me"];
export type LoginRequest = S["LoginRequest"];
export type LoginResponse = S["LoginResponse"];
export type Policy = S["Policy"];
export type PolicyList = S["PolicyList"];
export type PolicySummary = S["PolicySummary"];
export type PolicyDefinition = S["PolicyDefinition"];
export type PolicyRule = S["PolicyRule"];
export type PolicyEntity = S["PolicyEntity"];
export type PolicyCreateRequest = S["PolicyCreateRequest"];
export type PolicyActivation = S["PolicyActivation"];
export type AuditEvent = S["AuditEvent"];
export type AuditEventList = S["AuditEventList"];
export type UsageReport = S["UsageReport"];
export type UsageRow = S["UsageRow"];
export type ServiceAccount = S["ServiceAccount"];
export type ServiceAccountList = S["ServiceAccountList"];
export type ApiKey = S["ApiKey"];
export type ApiKeyList = S["ApiKeyList"];
export type ApiKeyCreated = S["ApiKeyCreated"];
export type ApiKeyCreateRequest = S["ApiKeyCreateRequest"];
export type ProviderConfig = S["ProviderConfig"];
export type ProviderConfigList = S["ProviderConfigList"];
export type ProviderConfigCreateRequest = S["ProviderConfigCreateRequest"];
export type HealthStatus = S["HealthStatus"];
