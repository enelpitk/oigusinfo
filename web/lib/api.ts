import { notFound } from "next/navigation";
import { connection } from "next/server";

const API_URL = process.env.API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export async function api<T>(path: string, params: Record<string, string | undefined> = {}): Promise<T> {
  const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v) as [string, string][]);
  const url = `${API_URL}${path}${qs.size ? `?${qs}` : ""}`;
  await connection(); // alati päringu ajal renderdada, mitte ehitamisel (API pole seal kättesaadav)
  let res: Response;
  try {
    res = await fetch(url, { cache: "no-store" });
  } catch (e) {
    if ((e as { digest?: string })?.digest === "DYNAMIC_SERVER_USAGE") throw e; // Next.js sisemine signaal, mitte viga
    // Võrguviga (API_URL vale, api teenus maas, port ei klapi). Põhjus serveri logisse, mitte kasutajale.
    console.error(`[api] päring ebaõnnestus: ${API_URL}${path}`, e);
    throw new ApiError(0, "API ei vasta");
  }
  if (res.status === 404) notFound();
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {}
    console.error(`[api] ${res.status} ${API_URL}${path}: ${detail}`);
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

export type Version = {
  id: number;
  global_id: string;
  valid_from: string;
  valid_to: string | null;
  rt_ref: string | null;
  is_future: boolean;
  stale: boolean;
};
export type Act = { slug: string; title: string; abbreviation: string | null; doc_type: string; issuer: string | null; versions_imported: number };
export type ActDetail = Omit<Act, "versions_imported"> & { version: Version; on: string; original_ref: string | null; adopted_on: string | null };
export type TocItem = { kind: string; cite_key: string; display_no: string | null; title: string | null; is_repealed: boolean; depth: number };
export type Node = {
  id: number; parent_id: number | null; kind: string; cite_key: string; display_no: string | null; title: string | null;
  body_text: string | null; body_html: string | null; is_repealed: boolean;
};
export type Ref = {
  from: string; span: [number, number]; text: string; act_hint: string | null; target_key: string | null;
  target: { slug: string; cite_key: string } | null; confidence: number;
};
export type ProvisionResponse = {
  act: string; version: Version;
  breadcrumbs: { kind: string; cite_key: string; display_no: string | null; title: string | null }[];
  provision: Node; children: Node[];
  amendments: { provision_id: number; amending_ref: string | null; amending_rt_id: string | null; in_force_on: string | null; note_text: string | null }[];
  references: Ref[];
  referenced_by: { slug: string; abbreviation: string | null; from_key: string; raw_text: string; excerpt: string | null }[];
};
export type Hit = {
  slug: string; act_title: string; abbreviation: string | null; kind: string; cite_key: string; display_no: string | null;
  paragraph_title: string | null; paragraph_no: string | null; excerpt: string | null; stale: boolean;
};

export function provisionHref(slug: string, key: string, on?: string) {
  const path = key.split("/").map(encodeURIComponent).join("/");
  return `/acts/${slug}/${path}${on ? `?on=${on}` : ""}`;
}

/** Sätte võtmest ('p48_1/l2/pt3') paragrahvi võti ('p48_1'); otsingutulemuse lingiks. */
export function paragraphKey(key: string) {
  return key.split("/")[0];
}

export const fmtDate = (d: string | null) => (d ? d.split("-").reverse().join(".") : "");
