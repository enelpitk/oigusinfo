import { guard } from "@/components/guard";
import Link from "next/link";
import DateForm from "@/components/DateForm";
import LinkedText from "@/components/LinkedText";
import { api, fmtDate, provisionHref, type Node, type ProvisionResponse, type Version } from "@/lib/api";

async function ProvisionPage({ params, searchParams }: {
  params: Promise<{ slug: string; key: string[] }>; searchParams: Promise<{ on?: string }>;
}) {
  const { slug, key } = await params;
  const { on } = await searchParams;
  const cite = key.map(decodeURIComponent).join("/");
  const [r, versions] = await Promise.all([
    api<ProvisionResponse>(`/acts/${slug}/provisions/${cite}`, { on }),
    api<Version[]>(`/acts/${slug}/versions`),
  ]);
  const refsBy = new Map<string, ProvisionResponse["references"]>();
  for (const x of r.references) refsBy.set(x.from, [...(refsBy.get(x.from) ?? []), x]);
  const notesBy = new Map<number, ProvisionResponse["amendments"]>();
  for (const a of r.amendments) notesBy.set(a.provision_id, [...(notesBy.get(a.provision_id) ?? []), a]);

  const depth = new Map<number, number>([[r.provision.id, 0]]);
  const rows = [r.provision, ...r.children].map((n) => {
    const d = n.parent_id != null && depth.has(n.parent_id) ? depth.get(n.parent_id)! + 1 : 0;
    depth.set(n.id, d);
    return { n, d };
  });
  const effOn = on ?? new Date().toISOString().slice(0, 10);

  const renderNode = ({ n, d }: { n: Node; d: number }) => (
    <div key={n.id} style={{ marginLeft: `${Math.max(d - 1, 0) * 1.5}rem` }} className="mt-2">
      {n.kind !== "paragrahv" && (
        <p className={`law-text ${n.is_repealed ? "text-zinc-400" : ""}`}>
          <span className="mr-2 text-zinc-500">{n.display_no}</span>
          {n.body_text ? <LinkedText text={n.body_text} refs={refsBy.get(n.cite_key) ?? []} on={on} /> : n.is_repealed ? "Kehtetu" : null}
        </p>
      )}
      {(notesBy.get(n.id) ?? []).map((a, i) => (
        <p key={i} className="text-xs text-zinc-500">
          [{a.amending_ref ?? a.note_text}{a.in_force_on ? ` – jõust. ${fmtDate(a.in_force_on)}` : ""}]
        </p>
      ))}
    </div>
  );

  return (
    <>
      <nav className="mb-3 text-xs text-zinc-500">
        <Link href={`/acts/${slug}${on ? `?on=${on}` : ""}`} className="hover:underline">{slug}</Link>
        {r.breadcrumbs.map((b) => <span key={b.cite_key}> › {b.display_no} {b.title}</span>)}
      </nav>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-semibold">{r.provision.display_no} {r.provision.title}</h1>
        <DateForm on={effOn} />
      </div>
      <p className="mb-3 text-xs text-zinc-500">
        Redaktsioon {fmtDate(r.version.valid_from)} – {r.version.valid_to ? fmtDate(r.version.valid_to) : "tähtajatu"} · {r.version.rt_ref}
        {versions.length > 1 && (
          <> · <details className="inline"><summary className="inline cursor-pointer underline">võrdle teise redaktsiooniga</summary>
            <ul className="mt-1">{versions.map((v) => (
              <li key={v.global_id}><Link className="underline" href={`${provisionHref(slug, cite)}?on=${v.valid_from}`}>{fmtDate(v.valid_from)}</Link></li>
            ))}</ul></details></>
        )}
      </p>
      {r.version.stale && <p className="mb-3 rounded bg-amber-100 px-3 py-2 text-sm text-amber-900">Valitud kuupäeval kehtiv redaktsioon pole imporditud; näidatud on viimane imporditud.</p>}
      <article>{rows.map(renderNode)}</article>

      {r.referenced_by.length > 0 && (
        <section className="mt-8">
          <h2 className="mb-2 text-sm font-semibold">Viidatud sätetes ({r.referenced_by.length})</h2>
          <ul className="space-y-2 text-sm">
            {r.referenced_by.map((x, i) => (
              <li key={i}>
                <Link className="font-medium hover:underline" href={provisionHref(x.slug, x.from_key.split("/")[0], on)}>
                  {x.abbreviation ?? x.slug} {x.from_key}
                </Link>
                <span className="ml-2 text-zinc-500">{x.raw_text}</span>
                <p className="text-xs text-zinc-500">{x.excerpt}</p>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

export default async function Page(props: Parameters<typeof ProvisionPage>[0]) {
  return guard(() => ProvisionPage(props));
}
