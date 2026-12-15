export default function DateForm({ on, extra }: { on?: string; extra?: Record<string, string> }) {
  return (
    <form className="flex items-center gap-2 text-sm" method="get">
      {Object.entries(extra ?? {}).map(([k, v]) => (
        <input key={k} type="hidden" name={k} value={v} />
      ))}
      <label htmlFor="on" className="text-zinc-500">Kehtiv kuupäeval</label>
      <input id="on" type="date" name="on" defaultValue={on} className="rounded border border-zinc-300 bg-transparent px-2 py-1 dark:border-zinc-700" />
      <button className="rounded bg-zinc-800 px-3 py-1 text-white dark:bg-zinc-200 dark:text-zinc-900">Näita</button>
    </form>
  );
}
