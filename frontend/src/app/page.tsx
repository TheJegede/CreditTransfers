export default function Home() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center p-8">
      <div className="max-w-2xl text-center space-y-6">
        <h1 className="text-4xl font-bold tracking-tight text-gray-900">
          Transfer Credit AI
        </h1>
        <p className="text-lg text-gray-600">
          AI-powered transfer credit evaluation — reducing 4–12 week decisions to under 24 hours.
        </p>
        <div className="flex gap-4 justify-center">
          <a
            href="/evaluator"
            className="px-6 py-3 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700 transition-colors"
          >
            Evaluator Dashboard →
          </a>
          <a
            href="/student"
            className="px-6 py-3 bg-white text-gray-700 border border-gray-300 rounded-lg font-medium hover:bg-gray-50 transition-colors"
          >
            Student Portal →
          </a>
        </div>
        <p className="text-sm text-gray-400">Phase 0 — Foundation &amp; Data complete. Phase 1 (Ingestion &amp; OCR) in progress.</p>
      </div>
    </main>
  );
}
