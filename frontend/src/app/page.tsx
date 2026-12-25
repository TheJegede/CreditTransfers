export default function Home() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center p-8">
      <div className="max-w-2xl text-center space-y-6">
        <h1 className="text-4xl font-bold tracking-tight text-gray-900">Transfer Credit AI</h1>
        <p className="text-lg text-gray-600">
          Reads college transcripts (PESC XML, PDF or scan) into structured course records, as a
          first step towards evaluating transfer credit.
        </p>
        <p className="text-sm text-gray-600">
          Transcript reading works through the API. Course matching, the evaluator dashboard and
          the student portal are planned and not built yet.
        </p>
      </div>
    </main>
  );
}
