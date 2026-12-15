import { guard } from "@/components/guard";
import Link from "next/link";
import DateForm from "@/components/DateForm";
import { api, paragraphKey, provisionHref, type Hit } from "@/lib/api";

type Resp = { query: string; terms: string; on: string; hits: Hit[]; has_more: boolean };

async function SearchPage({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const { q, on, page } = await searchParams;
  if (!q || q.length < 2) return <p className="text-zinc-500">Sisesta vähemalt kaks tähte.</p>;
  const pg = Math.max(0, Number(page ?? 0) || 0);
  const r = await api<Resp>("/search", { q, on, limit: "20", offset: String(pg * 20) });
  const qs = (p: number) => new URLSearchParams({ q, ...(on ? { on } : {}), page: String(p) }).toString();
  return (
    <>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-semibold">„{q}“</h1>
        <DateForm on={on ?? r.on} extra={{ q }} />
      </div>
      <p className="mb-4 text-xs text-zinc-500">Otsitud lemmad: {r.terms || "–"}</p>
      {r.hits.length === 0 && <p>Tulemusi ei leitud.</p>}
      <ul className="space-y-4">
        {r.hits.map((h) => (
          <li key={h.slug + h.cite_key}>
            <Link href={provisionHref(h.slug, paragraphKey(h.cite_key), on)} className="font-medium hover:underline">
              {h.abbreviation ?? h.act_title} {h.paragraph_no ?? h.display_no} {h.paragraph_title}
            </Link>
            <span className="ml-2 text-xs text-zinc-500">{h.cite_key}</span>
            {h.stale && <span className="ml-2 text-xs text-amber-600">võib olla aegunud</span>}
            <p className="law-text mt-1 text-sm text-zinc-600 dark:text-zinc-400">{h.excerpt}</p>
          </li>
        ))}
      </ul>
      <nav className="mt-6 flex gap-4 text-sm">
        {pg > 0 && <Link href={`/search?${qs(pg - 1)}`}>← Eelmised</Link>}
        {r.has_more && <Link href={`/search?${qs(pg + 1)}`}>Järgmised →</Link>}
      </nav>
    </>
  );
}

export default async function Page(props: Parameters<typeof SearchPage>[0]) {
  return guard(() => SearchPage(props));
}
