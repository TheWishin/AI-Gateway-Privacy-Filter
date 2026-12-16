import { api } from "../../api/client";
import type {
  ChatCompletionRequest,
  ChatCompletionResponse,
  ChatMessage,
  ModelList,
  PrivacyPreviewResponse,
} from "../../api/types";

/** Endpoint calls of the playground. Session cookie and CSRF header are handled by `api`. */
export async function listModels(signal?: AbortSignal): Promise<ModelList> {
  const { data } = await api<ModelList>("GET", "/v1/models", undefined, { signal });
  return data;
}

export async function previewText(
  model: string,
  text: string,
  signal?: AbortSignal,
): Promise<PrivacyPreviewResponse> {
  const { data } = await api<PrivacyPreviewResponse>(
    "POST",
    "/api/v1/privacy/preview",
    { model, text },
    { signal },
  );
  return data;
}

/** Sends the original text; the server checks it again. The preview text is never sent. */
export async function sendChat(
  model: string,
  messages: ChatMessage[],
  signal?: AbortSignal,
): Promise<ChatCompletionResponse> {
  const body: ChatCompletionRequest = { model, messages, stream: false };
  const { data } = await api<ChatCompletionResponse>("POST", "/v1/chat/completions", body, {
    signal,
  });
  return data;
}
