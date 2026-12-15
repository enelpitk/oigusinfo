import type { Metadata } from "next";
import Link from "next/link";
import { Geist, Source_Serif_4 } from "next/font/google";
import "./globals.css";

const sans = Geist({ variable: "--font-sans", subsets: ["latin", "latin-ext"] });
const serif = Source_Serif_4({ variable: "--font-serif", subsets: ["latin", "latin-ext"] });

export const metadata: Metadata = { title: "Õigusinfo", description: "Eesti seadused redaktsioonide kaupa" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="et" className={`${sans.variable} ${serif.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col">
        <header className="border-b border-zinc-200 dark:border-zinc-800">
          <div className="mx-auto flex max-w-4xl items-center gap-4 px-4 py-3">
            <Link href="/" className="font-semibold tracking-tight">Õigusinfo</Link>
            <form action="/search" className="flex-1">
              <input name="q" placeholder="Otsi seadustest…" aria-label="Otsing" minLength={2}
                className="w-full rounded border border-zinc-300 bg-transparent px-3 py-1.5 text-sm dark:border-zinc-700" />
            </form>
          </div>
        </header>
        <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-6">{children}</main>
        <footer className="mx-auto w-full max-w-4xl px-4 py-6 text-xs text-zinc-500">
          Allikas: Riigi Teataja. Ametlik on ainult Riigi Teatajas avaldatud tekst.
        </footer>
      </body>
    </html>
  );
}
