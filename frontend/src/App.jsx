import { ArrowLeft, ListChecks, LogOut, MessagesSquare } from 'lucide-react'
import { useEffect, useState } from 'react'
import { BrowserRouter, Link, NavLink, Route, Routes } from 'react-router-dom'
import { api, EVENT_SESI_BERAKHIR } from './api.js'
import { KeadaanKosong, Logo, Memuat, PenyediaToast } from './components/Dasar.jsx'
import { useJudulHalaman } from './hooks/useJudulHalaman.js'
import ChatSemua from './pages/ChatSemua.jsx'
import DaftarRapat from './pages/DaftarRapat.jsx'
import DetailRapat from './pages/DetailRapat.jsx'
import Masuk from './pages/Masuk.jsx'
import { kelasTombol } from './ui.js'

function TidakDitemukan() {
  useJudulHalaman('Halaman tidak ditemukan')
  return (
    <div className="mx-auto max-w-xl pt-6">
      <KeadaanKosong
        tingkat="h1"
        judul="Halaman tidak ditemukan"
        aksi={
          <Link to="/" className={kelasTombol('utama', 'md')}>
            <ArrowLeft aria-hidden />
            Kembali ke daftar rapat
          </Link>
        }
      >
        <p className="text-ket font-semibold tracking-widest text-ungu uppercase">Galat 404</p>
        <p className="mt-1">Alamat yang dibuka tidak ada atau sudah dipindahkan.</p>
      </KeadaanKosong>
    </div>
  )
}

const kelasNav = ({ isActive }) =>
  `inline-flex flex-1 items-center justify-center gap-2 rounded-lg px-3 py-2 text-ket font-semibold transition-colors sm:flex-none ${
    isActive ? 'bg-kuning text-ungu-gelap' : 'text-lavender hover:bg-white/10 hover:text-white'
  }`

function Kepala({ pengguna, onKeluar }) {
  return (
    <header className="di-gelap bg-ungu-gelap text-white">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-3 px-4 py-3 sm:min-h-16">
        <Link to="/" className="rounded-lg" aria-label="Beranda Notulen Berbukti">
          <Logo />
        </Link>
        <nav aria-label="Menu utama" className="order-last flex w-full gap-2 sm:order-none sm:w-auto">
          <NavLink to="/" end className={kelasNav}>
            <ListChecks aria-hidden className="size-4" />
            Daftar rapat
          </NavLink>
          <NavLink to="/chat" className={kelasNav}>
            <MessagesSquare aria-hidden className="size-4" />
            Tanya semua rapat
          </NavLink>
        </nav>
        {pengguna.auth_aktif !== false && (
          <div className="ml-auto flex items-center gap-3 text-ket text-lavender">
            <span title="Akun yang sedang masuk" className="hidden max-w-40 truncate sm:inline">
              {pengguna.username}
            </span>
            <button
              type="button"
              onClick={onKeluar}
              className="inline-flex items-center gap-1.5 rounded-lg border border-white/25 px-3 py-1.5 font-semibold text-white hover:bg-white/10"
            >
              <LogOut aria-hidden className="size-4" />
              Keluar
            </button>
          </div>
        )}
      </div>
    </header>
  )
}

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

  let isi
  if (pengguna === undefined) isi = <Memuat className="min-h-screen" />
  // URL tidak berubah: setelah masuk, halaman yang tadi dibuka langsung tampil
  else if (pengguna === null) isi = <Masuk onMasuk={setPengguna} />
  else
    isi = (
      <BrowserRouter>
        <Kepala pengguna={pengguna} onKeluar={keluar} />
        <main className="mx-auto max-w-6xl px-3 py-5 sm:px-4 sm:py-8">
          <Routes>
            <Route path="/" element={<DaftarRapat />} />
            <Route path="/rapat/:id" element={<DetailRapat />} />
            <Route path="/chat" element={<ChatSemua />} />
            <Route path="*" element={<TidakDitemukan />} />
          </Routes>
        </main>
      </BrowserRouter>
    )
  return <PenyediaToast>{isi}</PenyediaToast>
}
