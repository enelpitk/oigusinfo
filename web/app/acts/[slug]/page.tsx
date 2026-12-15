import { guard } from "@/components/guard";
import Link from "next/link";
import DateForm from "@/components/DateForm";
import { api, fmtDate, provisionHref, type ActDetail, type TocItem, type Version } from "@/lib/api";

async function ActPage({ params, searchParams }: {
  params: Promise<{ slug: string }>; searchParams: Promise<{ on?: string }>;
}) {
  const { slug } = await params;
  const { on } = await searchParams;
  const [act, toc, versions] = await Promise.all([
    api<ActDetail>(`/acts/${slug}`, { on }),
    api<{ items: TocItem[] }>(`/acts/${slug}/toc`, { on }),
    api<Version[]>(`/acts/${slug}/versions`),
  ]);
  const v = act.version;
  return (
    <>
      <h1 className="text-2xl font-semibold">{act.title} {act.abbreviation && <span className="text-base font-normal text-zinc-500">({act.abbreviation})</span>}</h1>
      <p className="mt-1 text-sm text-zinc-500">
        Redaktsioon {fmtDate(v.valid_from)} – {v.valid_to ? fmtDate(v.valid_to) : "tähtajatu"} · {v.rt_ref} ·{" "}
        <a className="underline" href={`https://www.riigiteataja.ee/akt/${v.global_id}`}>Riigi Teatajas</a>
      </p>
      {v.stale && <p className="mt-2 rounded bg-amber-100 px-3 py-2 text-sm text-amber-900">Valitud kuupäeval kehtiv redaktsioon pole imporditud; näidatud on viimane imporditud.</p>}
      <div className="my-4 flex flex-wrap items-center justify-between gap-3">
        <DateForm on={on ?? act.on} />
        <details className="text-sm">
          <summary className="cursor-pointer text-zinc-500">{versions.length} imporditud redaktsiooni</summary>
          <ul className="mt-1">
            {versions.map((x) => (
              <li key={x.global_id}><Link className="underline" href={`/acts/${slug}?on=${x.valid_from}`}>{fmtDate(x.valid_from)} – {fmtDate(x.valid_to)}</Link></li>
            ))}
          </ul>
        </details>
      </div>
      <nav aria-label="Sisukord">
        {toc.items.map((i) => {
          const container = i.kind !== "paragrahv";
          return (
            <div key={i.cite_key} style={{ paddingLeft: `${Math.min(i.depth, 4) * 1}rem` }}
              className={container ? "mt-3 text-sm font-semibold" : "text-sm"}>
              {container ? (
                <span>{i.display_no} {i.title}</span>
              ) : (
                <Link href={provisionHref(slug, i.cite_key, on)} className={`hover:underline ${i.is_repealed ? "text-zinc-400 line-through" : ""}`}>
                  {i.display_no} {i.title}
                </Link>
              )}
            </div>
          );
        })}
      </nav>
    </>
  );
}

export default async function Page(props: Parameters<typeof ActPage>[0]) {
  return guard(() => ActPage(props));
}
