import { isRecord } from '../utils/guards';
import { API_ROOT } from './paths';

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

const detailOf = (body: unknown): string | null => {
  if (!isRecord(body) || !('detail' in body)) return null;
  // FastAPI sends a list instead of a string for a request that fails validation.
  return typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
};

const request = async <T>(path: string, init?: RequestInit): Promise<T> => {
  let response: Response;
  try {
    response = await fetch(new URL(API_ROOT + path, window.location.origin), init);
  } catch (error) {
    if (init?.signal?.aborted) throw error;
    throw new ApiError('The server does not answer. Is the backend running?', 0);
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(
      detailOf(body) ?? `The server answered with error ${response.status}.`,
      response.status,
    );
  }
  // The one cast: checking every response would take a validator for each type in types.ts.
  // eslint-disable-next-line @typescript-eslint/consistent-type-assertions
  return body as T; // the backend validates its responses against the models in types.ts
};

const send = <T>(method: 'POST' | 'PUT', path: string, body: object): Promise<T> => {
  return request<T>(path, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
};

export const get = <T>(path: string, signal?: AbortSignal): Promise<T> => {
  return request<T>(path, { signal });
};

export const post = <T>(path: string, body: object = {}): Promise<T> => {
  return send<T>('POST', path, body);
};

export const put = <T>(path: string, body: object): Promise<T> => {
  return send<T>('PUT', path, body);
};

export const remove = async (path: string): Promise<void> => {
  await request<null>(path, { method: 'DELETE' });
};

export const errorText = (error: unknown): string => {
  return error instanceof Error ? error.message : String(error);
};
