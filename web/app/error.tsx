"use client";
export default function Error({ error }: { error: Error }) {
  return (
    <div>
      <h1 className="text-lg font-semibold">Midagi läks valesti</h1>
      <p className="mt-2 text-sm text-zinc-600">{error.message}</p>
    </div>
  );
}
