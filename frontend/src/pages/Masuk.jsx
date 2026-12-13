import { useState } from 'react'
import { api } from '../api.js'
import { useJudulHalaman } from '../hooks/useJudulHalaman.js'

// Halaman masuk. Akun dibuat pengelola lewat terminal: python -m app.akun tambah <username>
export default function Masuk({ onMasuk }) {
  useJudulHalaman('Masuk')
  const [username, setUsername] = useState('')
  const [sandi, setSandi] = useState('')
  const [error, setError] = useState('')
  const [proses, setProses] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setError('')
    setProses(true)
    try {
      onMasuk(await api.masuk(username, sandi))
    } catch (err) {
      setError(err.message)
      setSandi('')
      setProses(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center px-4">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-lg border border-slate-200 bg-white p-6">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Notulen Rapat</h1>
          <p className="text-sm text-slate-500">Masuk untuk membuka rekaman, notulen, dan chatbot.</p>
        </div>
        <label className="block text-sm">
          Username
          <input
            name="username"
            autoComplete="username"
            autoCapitalize="none"
            autoFocus
            required
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            className="mt-1 w-full rounded border border-slate-300 px-3 py-2"
          />
        </label>
        <label className="block text-sm">
          Sandi
          <input
            name="sandi"
            type="password"
            autoComplete="current-password"
            required
            value={sandi}
            onChange={(e) => setSandi(e.target.value)}
            className="mt-1 w-full rounded border border-slate-300 px-3 py-2"
          />
        </label>
        {error && (
          <p role="alert" className="text-sm text-red-700">
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={proses}
          className="w-full rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {proses ? 'Memeriksa...' : 'Masuk'}
        </button>
        <p className="text-xs text-slate-400">Belum punya akun? Minta pengelola aplikasi membuatkannya.</p>
      </form>
    </main>
  )
}
