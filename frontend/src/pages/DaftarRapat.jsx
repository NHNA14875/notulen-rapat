import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, formatMenit, LABEL_JENIS } from '../api.js'
import { LencanaStatus } from '../components/StatusRapat.jsx'

function hariIni() {
  return new Date().toISOString().slice(0, 10)
}

function FormUnggah({ onSelesai }) {
  const [judul, setJudul] = useState('')
  const [tanggal, setTanggal] = useState(hariIni())
  const [jenis, setJenis] = useState('organisasi')
  const [file, setFile] = useState(null)
  const [kirim, setKirim] = useState(false)
  const [error, setError] = useState('')

  async function submit(e) {
    e.preventDefault()
    if (!file) return setError('Pilih file rekaman dulu.')
    setKirim(true)
    setError('')
    const fd = new FormData()
    fd.append('judul', judul)
    fd.append('tanggal', tanggal)
    fd.append('jenis', jenis)
    fd.append('file', file)
    try {
      await api.unggah(fd)
      setJudul('')
      setFile(null)
      e.target.reset()
      onSelesai()
    } catch (err) {
      setError(err.message)
    } finally {
      setKirim(false)
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3 rounded-lg border border-slate-200 bg-white p-4">
      <h2 className="font-semibold">Unggah rekaman rapat</h2>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="block text-sm sm:col-span-2">
          Judul rapat
          <input
            required
            value={judul}
            onChange={(e) => setJudul(e.target.value)}
            className="mt-1 w-full rounded border border-slate-300 px-3 py-2"
            placeholder="Contoh: Rapat persiapan seminar"
          />
        </label>
        <label className="block text-sm">
          Tanggal
          <input
            type="date"
            required
            value={tanggal}
            onChange={(e) => setTanggal(e.target.value)}
            className="mt-1 w-full rounded border border-slate-300 px-3 py-2"
          />
        </label>
        <label className="block text-sm">
          Jenis rapat
          <select
            value={jenis}
            onChange={(e) => setJenis(e.target.value)}
            className="mt-1 w-full rounded border border-slate-300 px-3 py-2"
          >
            {Object.entries(LABEL_JENIS).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm sm:col-span-2">
          File rekaman (mp3, wav, m4a, webm)
          <input
            type="file"
            accept=".mp3,.wav,.m4a,.webm,audio/*"
            onChange={(e) => setFile(e.target.files[0] || null)}
            className="mt-1 block w-full text-sm"
          />
        </label>
      </div>
      {error && <p className="text-sm text-red-700">{error}</p>}
      <button
        disabled={kirim}
        className="rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
      >
        {kirim ? 'Mengunggah...' : 'Unggah dan proses'}
      </button>
    </form>
  )
}

export default function DaftarRapat() {
  const [rapat, setRapat] = useState([])
  const [error, setError] = useState('')

  const muat = useCallback(() => {
    api
      .daftarRapat()
      .then((d) => {
        setRapat(d)
        setError('')
      })
      .catch((e) => setError(e.message))
  }, [])

  useEffect(() => {
    muat()
  }, [muat])

  // Perbarui otomatis selama masih ada rapat yang diproses
  const adaProses = rapat.some((r) => ['menunggu', 'transkripsi', 'menyusun_notulen'].includes(r.status))
  useEffect(() => {
    if (!adaProses) return
    const t = setInterval(muat, 2000)
    return () => clearInterval(t)
  }, [adaProses, muat])

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_380px]">
      <section>
        <h1 className="mb-3 text-xl font-semibold">Daftar rapat</h1>
        {error && <p className="mb-3 text-sm text-red-700">Gagal memuat: {error}</p>}
        {rapat.length === 0 ? (
          <p className="text-sm text-slate-500">Belum ada rapat. Unggah rekaman pertama di samping.</p>
        ) : (
          <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white">
            {rapat.map((r) => (
              <li key={r.id}>
                <Link to={`/rapat/${r.id}`} className="flex flex-wrap items-center gap-3 px-4 py-3 hover:bg-slate-50">
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-medium">{r.judul}</p>
                    <p className="text-xs text-slate-500">
                      {r.tanggal} · {LABEL_JENIS[r.jenis] || r.jenis}
                      {r.durasi_detik > 0 && ` · ${formatMenit(r.durasi_detik)}`}
                      {r.bahasa && ` · bahasa: ${r.bahasa}`}
                    </p>
                  </div>
                  {['transkripsi', 'menyusun_notulen'].includes(r.status) && (
                    <span className="text-xs text-slate-500">{Math.round(r.progres)}%</span>
                  )}
                  <LencanaStatus status={r.status} />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
      <aside>
        <FormUnggah onSelesai={muat} />
      </aside>
    </div>
  )
}
