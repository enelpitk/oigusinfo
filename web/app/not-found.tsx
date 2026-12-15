import Link from "next/link";
export default function NotFound() {
  return <p>Lehte ei leitud või valitud kuupäeval pole redaktsiooni imporditud. <Link className="underline" href="/">Avalehele</Link></p>;
}
