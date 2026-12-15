import { guard } from "@/components/guard";
import Link from "next/link";
import { api, type Act } from "@/lib/api";

async function Home() {
  const acts = await api<Act[]>("/acts", { limit: "200" });
  return (
    <>
      <h1 className="mb-4 text-xl font-semibold">Seadused</h1>
      {acts.length === 0 && <p className="text-zinc-500">Andmebaas on tühi. Impordi akt: <code>python -m lawdb.cli import-act --group-id 153569</code></p>}
      <ul className="divide-y divide-zinc-200 dark:divide-zinc-800">
        {acts.map((a) => (
          <li key={a.slug} className="py-2">
            <Link href={`/acts/${a.slug}`} className="font-medium hover:underline">{a.title}</Link>
            {a.abbreviation && <span className="ml-2 text-sm text-zinc-500">{a.abbreviation}</span>}
            <span className="ml-2 text-xs text-zinc-400">{a.versions_imported} redaktsiooni</span>
          </li>
        ))}
      </ul>
    </>
  );
}

export default async function Page() {
  return guard(() => Home());
}
