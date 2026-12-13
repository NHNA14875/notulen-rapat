import { LogIn } from 'lucide-react'
import { useState } from 'react'
import { api } from '../api.js'
import { Gelombang, KotakPesan, Logo, Tombol } from '../components/Dasar.jsx'
import { useJudulHalaman } from '../hooks/useJudulHalaman.js'
import { KELAS_INPUT, KELAS_LABEL } from '../ui.js'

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
    <main className="di-gelap relative flex min-h-screen flex-col items-center justify-center overflow-hidden bg-ungu-gelap px-4 py-10">
      {/* Motif gelombang suara di latar. HP: gelombang utuh di bawah kartu (di tengah layar ia tertutup kartu dan hanya tampak potongan di tepi);
          layar lebar: besar di belakang kartu */}
      <Gelombang className="pointer-events-none absolute bottom-6 left-1/2 h-20 w-[92vw] -translate-x-1/2 opacity-30 sm:top-1/2 sm:bottom-auto sm:h-[46vh] sm:max-h-96 sm:w-[110vw] sm:max-w-none sm:-translate-y-1/2 sm:opacity-25" />
      <div className="relative w-full max-w-sm">
        <div className="mb-6 flex justify-center text-white">
          <Logo ukuran="lg" />
        </div>
        <form onSubmit={submit} className="space-y-4 rounded-2xl bg-white p-6 shadow-melayang sm:p-7">
          <div>
            <h1 className="text-subjudul">Masuk</h1>
            <p className="mt-1 text-isi text-ungu-tua">Masuk untuk membuka rekaman, notulen, dan chatbot.</p>
          </div>
          <label className={KELAS_LABEL}>
            Username
            <input
              name="username"
              autoComplete="username"
              autoCapitalize="none"
              autoFocus
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className={KELAS_INPUT}
            />
          </label>
          <label className={KELAS_LABEL}>
            Sandi
            <input
              name="sandi"
              type="password"
              autoComplete="current-password"
              required
              value={sandi}
              onChange={(e) => setSandi(e.target.value)}
              className={KELAS_INPUT}
            />
          </label>
          {error && (
            <KotakPesan nada="galat" role="alert">
              {error}
            </KotakPesan>
          )}
          <Tombol type="submit" disabled={proses} ikon={LogIn} ukuran="lg" className="w-full">
            {proses ? 'Memeriksa...' : 'Masuk'}
          </Tombol>
          <p className="text-ket text-ungu-tua">Belum punya akun? Minta pengelola aplikasi membuatkannya.</p>
        </form>
      </div>
    </main>
  )
}
