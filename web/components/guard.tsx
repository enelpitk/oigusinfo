import { ApiError } from "@/lib/api";

/** Kui API ei vasta või annab vea, näita selget teadet (täpne põhjus on serveri logis, rida "[api] ..."). */
export async function guard(render: () => Promise<React.ReactNode>) {
  try {
    return await render();
  } catch (e) {
    if (!(e instanceof ApiError)) throw e; // sh notFound()
    return (
      <div className="rounded border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
        <p className="font-semibold">Andmeid ei õnnestunud laadida.</p>
        <p className="mt-1">
          {e.status === 0
            ? "API ei vasta. Kontrolli, et api teenus töötab ja et web'i muutuja API_URL osutab sellele."
            : `API vastas veaga (${e.status}). Vaata api teenuse logi.`}
        </p>
      </div>
    );
  }
}
