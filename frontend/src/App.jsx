import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'
import ChatSemua from './pages/ChatSemua.jsx'
import DaftarRapat from './pages/DaftarRapat.jsx'
import DetailRapat from './pages/DetailRapat.jsx'

export default function App() {
  return (
    <BrowserRouter>
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center gap-6 px-4 py-3">
          <Link to="/" className="font-semibold text-slate-900">
            Notulen Rapat
          </Link>
          <nav className="flex gap-4 text-sm text-slate-600">
            <Link to="/" className="hover:text-slate-900">
              Daftar rapat
            </Link>
            <Link to="/chat" className="hover:text-slate-900">
              Tanya semua rapat
            </Link>
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6">
        <Routes>
          <Route path="/" element={<DaftarRapat />} />
          <Route path="/rapat/:id" element={<DetailRapat />} />
          <Route path="/chat" element={<ChatSemua />} />
        </Routes>
      </main>
    </BrowserRouter>
  )
}
