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
    <main className="di-gelap flex min-h-screen items-center justify-center bg-ungu-gelap px-4 py-10">
      {/* Motif gelombang suara memakai warna padat (tanpa opacity, agar kuning #FFC24D tidak bercampur ungu)
          dan tidak pernah berada di belakang kartu: layar lebar di kolom kiri, HP di bawah kartu. */}
      <div className="grid w-full max-w-sm items-center gap-8 lg:max-w-5xl lg:grid-cols-[minmax(0,1fr)_24rem] lg:gap-16">
        <div className="flex flex-col items-center text-white lg:items-start">
          <Logo ukuran="lg" />
          <p className="mt-6 hidden max-w-md text-[28px] leading-tight font-bold lg:block">
            Notulen rapat dengan bukti di setiap poin.
          </p>
          <p className="mt-3 hidden max-w-md text-isi text-lavender lg:block">
            Setiap keputusan, tugas, dan poin penting disertai kutipan asli dan menit rekamannya.
          </p>
          <Gelombang className="mt-10 hidden h-32 w-auto max-w-full lg:block" />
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
        <Gelombang className="mx-auto h-14 w-auto max-w-full lg:hidden" />
      </div>
    </main>
  )
}
