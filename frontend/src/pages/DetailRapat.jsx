import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, formatMenit, LABEL_JENIS } from '../api.js'
import { LencanaStatus, ProgresRapat } from '../components/StatusRapat.jsx'

export default function DetailRapat() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [rapat, setRapat] = useState(null)
  const [segmen, setSegmen] = useState([])
  const [error, setError] = useState('')

  const muat = useCallback(async () => {
    try {
      const r = await api.rapat(id)
      setRapat(r)
      if (r.status === 'selesai' || r.status === 'menyusun_notulen') setSegmen(await api.transkrip(id))
      setError('')
    } catch (e) {
      setError(e.message)
    }
  }, [id])

  useEffect(() => {
    muat()
  }, [muat])

  const sedangProses = rapat && ['menunggu', 'transkripsi', 'menyusun_notulen'].includes(rapat.status)
  useEffect(() => {
    if (!sedangProses) return
    const t = setInterval(muat, 1500)
    return () => clearInterval(t)
  }, [sedangProses, muat])

  async function hapus() {
    if (!confirm('Hapus rapat ini beserta rekaman dan transkripnya?')) return
    await api.hapus(id)
    navigate('/')
  }

  async function ulang() {
    await api.ulang(id)
    muat()
  }

  if (error) return <p className="text-red-700">{error}</p>
  if (!rapat) return <p className="text-slate-500">Memuat...</p>

  return (
    <div className="space-y-4">
      <Link to="/" className="text-sm text-blue-700 hover:underline">
        ← Daftar rapat
      </Link>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">{rapat.judul}</h1>
          <p className="text-sm text-slate-500">
            {rapat.tanggal} · {LABEL_JENIS[rapat.jenis] || rapat.jenis}
            {rapat.durasi_detik > 0 && ` · durasi ${formatMenit(rapat.durasi_detik)}`}
            {rapat.bahasa && ` · bahasa dominan: ${rapat.bahasa}`}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <LencanaStatus status={rapat.status} />
          {rapat.status === 'gagal' && (
            <button onClick={ulang} className="rounded border border-slate-300 px-3 py-1 text-sm hover:bg-slate-50">
              Proses ulang
            </button>
          )}
          <button onClick={hapus} className="rounded border border-red-300 px-3 py-1 text-sm text-red-700 hover:bg-red-50">
            Hapus
          </button>
        </div>
      </div>

      <div className="rounded-lg border border-slate-200 bg-white p-4">
        <ProgresRapat rapat={rapat} />
        {rapat.waktu_transkripsi_detik > 0 && (
          <p className="mt-2 text-xs text-slate-500">
            Transkripsi: {rapat.waktu_transkripsi_detik.toFixed(1)} detik dengan {rapat.model_stt} ({rapat.device_stt})
          </p>
        )}
      </div>

      {segmen.length > 0 && (
        <section className="rounded-lg border border-slate-200 bg-white">
          <h2 className="border-b border-slate-200 px-4 py-2 font-semibold">Transkrip</h2>
          <audio controls src={api.audioUrl(id)} className="w-full p-3" />
          <ul className="max-h-[60vh] divide-y divide-slate-100 overflow-y-auto">
            {segmen.map((s) => (
              <li key={s.id} className="flex gap-3 px-4 py-2 text-sm">
                <span className="w-14 shrink-0 font-mono text-xs text-slate-500">{formatMenit(s.mulai_detik)}</span>
                <span className="flex-1">{s.teks}</span>
                {s.bahasa && <span className="shrink-0 text-xs text-slate-400">{s.bahasa}</span>}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}
