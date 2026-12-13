import { useEffect, useState } from 'react'
import { BrowserRouter, Link, NavLink, Route, Routes } from 'react-router-dom'
import { api, EVENT_SESI_BERAKHIR } from './api.js'
import { useJudulHalaman } from './hooks/useJudulHalaman.js'
import ChatSemua from './pages/ChatSemua.jsx'
import DaftarRapat from './pages/DaftarRapat.jsx'
import DetailRapat from './pages/DetailRapat.jsx'
import Masuk from './pages/Masuk.jsx'

function TidakDitemukan() {
  useJudulHalaman('Halaman tidak ditemukan')
  return (
    <div className="space-y-2">
      <h1 className="text-xl font-semibold">Halaman tidak ditemukan</h1>
      <Link to="/" className="text-sm text-blue-700 hover:underline">
        ← Kembali ke daftar rapat
      </Link>
    </div>
  )
}

const kelasNav = ({ isActive }) => (isActive ? 'font-medium text-slate-900' : 'hover:text-slate-900')

export default function App() {
  // undefined = sedang memeriksa sesi, null = belum masuk, {username, auth_aktif} = boleh masuk.
  // AUTH_AKTIF=false di server → /auth/saya langsung {username: null, auth_aktif: false}: tanpa halaman Masuk.
  const [pengguna, setPengguna] = useState(undefined)

  useEffect(() => {
    api
      .saya()
      .then(setPengguna)
      .catch(() => setPengguna(null))
    const berakhir = () => setPengguna(null)
    window.addEventListener(EVENT_SESI_BERAKHIR, berakhir)
    return () => window.removeEventListener(EVENT_SESI_BERAKHIR, berakhir)
  }, [])

  async function keluar() {
    await api.keluar().catch(() => {})
    setPengguna(null)
  }

  if (pengguna === undefined) return <p className="p-6 text-sm text-slate-500">Memuat...</p>
  // URL tidak berubah: setelah masuk, halaman yang tadi dibuka langsung tampil
  if (pengguna === null) return <Masuk onMasuk={setPengguna} />

  return (
    <BrowserRouter>
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-1 px-4 py-3">
          <Link to="/" className="font-semibold text-slate-900">
            Notulen Rapat
          </Link>
          <nav className="flex gap-4 text-sm text-slate-600">
            <NavLink to="/" end className={kelasNav}>
              Daftar rapat
            </NavLink>
            <NavLink to="/chat" className={kelasNav}>
              Tanya semua rapat
            </NavLink>
          </nav>
          {pengguna.auth_aktif !== false && (
            <div className="ml-auto flex items-center gap-3 text-sm text-slate-600">
              <span title="Akun yang sedang masuk">{pengguna.username}</span>
              <button type="button" onClick={keluar} className="rounded border border-slate-300 px-2 py-1 hover:bg-slate-50">
                Keluar
              </button>
            </div>
          )}
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-3 py-4 sm:px-4 sm:py-6">
        <Routes>
          <Route path="/" element={<DaftarRapat />} />
          <Route path="/rapat/:id" element={<DetailRapat />} />
          <Route path="/chat" element={<ChatSemua />} />
          <Route path="*" element={<TidakDitemukan />} />
        </Routes>
      </main>
    </BrowserRouter>
  )
}
