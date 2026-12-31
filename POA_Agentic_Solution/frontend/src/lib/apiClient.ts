// Purpose: Typed HTTP client wrapping your FastAPI backend endpoints (/rules/packs, /cases/evaluate, /hitl/queue) with tenant JWT headers.

import { JurisdictionRulePack } from "@/types/contracts";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token =
    typeof window !== "undefined" ? localStorage.getItem("poa_jwt") : null;

  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init.headers ?? {}),
    },
  });

  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`API ${res.status}: ${detail}`);
  }
  return res.json() as Promise<T>;
}

export const apiClient = {
  listRulePacks: () => request<JurisdictionRulePack[]>("/rules/packs"),

  saveDraftRulePack: (pack: JurisdictionRulePack) =>
    request<JurisdictionRulePack>("/rules/packs", {
      method: "POST",
      body: JSON.stringify(pack),
    }),

  publishRulePack: (packId: string) =>
    request<JurisdictionRulePack>(`/rules/packs/${packId}/publish`, {
      method: "POST",
    }),

  runSandbox: (pack: JurisdictionRulePack, sampleCaseId: string) =>
    request<{ passed: boolean; findings: unknown[] }>("/rules/packs/sandbox", {
      method: "POST",
      body: JSON.stringify({ rule_pack: pack, sample_case_id: sampleCaseId }),
    }),
};