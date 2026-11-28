export const API_BASE = import.meta.env.VITE_BACKEND_URL || "http://localhost:8080";

export type ApiResult = { ok: boolean; error?: string; [k: string]: any };

async function parse(r: Response): Promise<ApiResult> {
  let body: any = null;
  try {
    body = await r.json();
  } catch {
    body = null;
  }
  if (!r.ok) return { ok: false, error: body?.error || `${r.status} ${r.statusText}` };
  return Array.isArray(body) ? { ok: true, data: body } : { ok: true, ...(body ?? {}) };
}

export async function apiGet(path: string): Promise<ApiResult> {
  try {
    return await parse(await fetch(`${API_BASE}${path}`));
  } catch (e: any) {
    return { ok: false, error: `backend unreachable (${e?.message ?? e})` };
  }
}

export async function apiPost(path: string, body: unknown): Promise<ApiResult> {
  try {
    return await parse(
      await fetch(`${API_BASE}${path}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      })
    );
  } catch (e: any) {
    return { ok: false, error: `backend unreachable (${e?.message ?? e})` };
  }
}
