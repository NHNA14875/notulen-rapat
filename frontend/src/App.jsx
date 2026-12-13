import { BrowserRouter, Link, NavLink, Route, Routes } from 'react-router-dom'
import { useJudulHalaman } from './hooks/useJudulHalaman.js'
import ChatSemua from './pages/ChatSemua.jsx'
import DaftarRapat from './pages/DaftarRapat.jsx'
import DetailRapat from './pages/DetailRapat.jsx'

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
