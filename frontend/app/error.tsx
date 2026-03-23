"use client";

export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <main style={{ padding: 32, fontFamily: '"Iowan Old Style", serif' }}>
      <h1>Dashboard error</h1>
      <p>{error.message}</p>
      <button onClick={reset}>Retry</button>
    </main>
  );
}
