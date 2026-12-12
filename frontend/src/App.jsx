import { useEffect, useState } from 'react'

export default function App() {
  const [health, setHealth] = useState(null)

  useEffect(() => {
    fetch('/api/health')
      .then((r) => r.json())
      .then(setHealth)
      .catch(() => setHealth({ status: 'backend tidak terhubung' }))
  }, [])

  return (
    <main className="mx-auto max-w-3xl p-6">
      <h1 className="text-2xl font-semibold">Notulen Rapat Otomatis</h1>
      <p className="mt-2 text-slate-600">Status backend: {health ? health.status : 'memeriksa...'}</p>
    </main>
  )
}
