import Link from "next/link";
import { provisionHref, type Ref } from "@/lib/api";

/** Kuvab sätte teksti, mille tuvastatud viited on lingid (kui sihtsäte on baasis). Nihked on body_text'i sees. */
export default function LinkedText({ text, refs, on }: { text: string; refs: Ref[]; on?: string }) {
  const parts: React.ReactNode[] = [];
  let pos = 0;
  const seen = new Set<string>();
  for (const r of [...refs].sort((a, b) => a.span[0] - b.span[0])) {
    const id = `${r.span[0]}-${r.span[1]}`;
    if (r.span[0] < pos || seen.has(id) || !r.target) continue; // üks link ühe lõigu kohta (§§ 5 ja 6 jagavad lõigu)
    seen.add(id);
    parts.push(text.slice(pos, r.span[0]));
    parts.push(
      <Link key={id} href={provisionHref(r.target.slug, r.target.cite_key, on)}
        className="text-blue-700 underline decoration-dotted underline-offset-2 hover:decoration-solid dark:text-blue-400"
        title={r.confidence < 0.7 ? "Ligikaudne viide" : undefined}>
        {text.slice(r.span[0], r.span[1])}
      </Link>,
    );
    pos = r.span[1];
  }
  parts.push(text.slice(pos));
  return <>{parts}</>;
}
