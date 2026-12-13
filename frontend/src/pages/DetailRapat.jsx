import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, formatDurasi, formatMenit, LABEL_JENIS } from '../api.js'
import ChatPanel from '../components/ChatPanel.jsx'
import NotulenPanel from '../components/NotulenPanel.jsx'
import { LencanaStatus, ProgresRapat } from '../components/StatusRapat.jsx'
import { useJudulHalaman } from '../hooks/useJudulHalaman.js'

const kunciSegmen = (s) => s.urutan ?? s.id

export default function DetailRapat() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [rapat, setRapat] = useState(null)
  const [segmen, setSegmen] = useState([])
  const [notulen, setNotulen] = useState(null)
  const [error, setError] = useState('')
  const [aktif, setAktif] = useState(null)
  const [tab, setTab] = useState('transkrip')
  const [params] = useSearchParams()
  const audioRef = useRef(null)
  const segmenRef = useRef({})
  const daftarSegmenRef = useRef(null)
  const sudahLompatAwal = useRef(false)
  useJudulHalaman(rapat?.judul)

  const muat = useCallback(async () => {
    try {
      const r = await api.rapat(id)
      setRapat(r)
      if (r.waktu_transkripsi_detik > 0) setSegmen(await api.transkrip(id))
      if (r.status === 'selesai' || r.status === 'gagal') {
        setNotulen(await api.notulen(id).catch(() => null))
      }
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

  // Lompat audio ke detik tertentu dan gulir transkrip ke segmen tersebut
  const lompat = useCallback(
    (detik) => {
      const a = audioRef.current
      if (a) {
        const putar = () => {
          a.currentTime = detik
          a.play().catch(() => {}) // bisa ditolak browser bila belum ada interaksi pengguna
        }
        if (a.readyState >= 1) putar()
        else a.addEventListener('loadedmetadata', putar, { once: true })
      }
      const seg = [...segmen].reverse().find((s) => s.mulai_detik <= detik + 0.05) || segmen[0]
      if (seg) {
        setAktif(kunciSegmen(seg))
        // Gulir hanya daftar transkrip (bukan seluruh halaman), agar notulis tetap di poin yang sedang dibaca
        const ul = daftarSegmenRef.current
        const li = segmenRef.current[kunciSegmen(seg)]
        if (ul && li) ul.scrollTo({ top: li.offsetTop - ul.clientHeight / 2 + li.clientHeight / 2, behavior: 'smooth' })
      }
    },
    [segmen],
  )

  // Dibuka dari sumber chat semua rapat: /rapat/:id?t=detik
  useEffect(() => {
    const t = params.get('t')
    if (t == null || sudahLompatAwal.current || segmen.length === 0) return
    sudahLompatAwal.current = true
    lompat(Number(t))
  }, [params, segmen, lompat])

  async function indeksUlang() {
    await api.indeksUlang(id)
    alert('Indeks sedang dibuat ulang. Coba lagi sebentar.')
    setTimeout(muat, 3000)
  }

  async function hapus() {
    if (!confirm('Hapus rapat ini beserta rekaman, transkrip, dan notulennya?')) return
    try {
      await api.hapus(id)
      navigate('/')
    } catch (e) {
      alert(e.message)
    }
  }

  async function ulang() {
    await api.ulang(id)
    muat()
  }

  async function susunUlang() {
    if (!confirm('Susun ulang draf notulen dari transkrip? Draf sekarang akan diganti.')) return
    try {
      await api.susunUlangNotulen(id)
      setNotulen(null)
      muat()
    } catch (e) {
      alert(e.message)
    }
  }

  if (error)
    return (
      <div className="space-y-2">
        <p className="text-red-700">{error}</p>
        <Link to="/" className="text-sm text-blue-700 hover:underline">
          ← Daftar rapat
        </Link>
      </div>
    )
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
            Waktu proses sistem: <b>{formatDurasi(rapat.waktu_transkripsi_detik + rapat.waktu_notulen_detik)}</b>{' '}
            (transkripsi {rapat.waktu_transkripsi_detik.toFixed(1)} detik dengan {rapat.model_stt} {rapat.device_stt}
            {rapat.waktu_notulen_detik > 0 && `; notulen ${rapat.waktu_notulen_detik.toFixed(1)} detik`}).
          </p>
        )}
      </div>

      {segmen.length > 0 && (
        <div className="sticky top-0 z-10 rounded-lg border border-slate-200 bg-white p-2 shadow-sm">
          <audio ref={audioRef} controls src={api.audioUrl(id)} className="w-full" />
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-[3fr_2fr]">
        {notulen ? (
          <NotulenPanel
            rapat={rapat}
            notulen={notulen}
            onBerubah={setNotulen}
            onLompat={lompat}
            audioRef={audioRef}
            onSusunUlang={susunUlang}
          />
        ) : (
          <section className="rounded-lg border border-slate-200 bg-white p-4">
            <h2 className="text-lg font-semibold">Notulen</h2>
            <p className="mt-2 text-sm text-slate-500">
              {sedangProses ? 'Notulen sedang disiapkan...' : 'Notulen belum tersedia.'}
            </p>
          </section>
        )}

        {segmen.length > 0 && (
          <section className="rounded-lg border border-slate-200 bg-white lg:sticky lg:top-20 lg:self-start">
            <div className="flex border-b border-slate-200 text-sm">
              {[
                ['transkrip', 'Transkrip'],
                ['chat', 'Tanya rapat ini'],
              ].map(([k, label]) => (
                <button
                  key={k}
                  onClick={() => setTab(k)}
                  className={`flex-1 px-4 py-2 font-semibold sm:flex-none ${
                    tab === k ? 'border-b-2 border-blue-600 text-blue-700' : 'text-slate-500 hover:text-slate-800'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
            {tab === 'transkrip' ? (
              <ul ref={daftarSegmenRef} className="relative max-h-[60vh] divide-y divide-slate-100 overflow-y-auto lg:max-h-[70vh]">
                {segmen.map((s) => (
                  <li
                    key={s.id}
                    ref={(el) => (segmenRef.current[kunciSegmen(s)] = el)}
                    className={`flex gap-3 px-3 py-2 text-sm sm:px-4 ${aktif === kunciSegmen(s) ? 'bg-yellow-100' : ''}`}
                  >
                    <button
                      onClick={() => lompat(s.mulai_detik)}
                      className="w-12 shrink-0 text-left font-mono text-xs text-blue-700 hover:underline"
                    >
                      {formatMenit(s.mulai_detik)}
                    </button>
                    <span className="flex-1">{s.teks}</span>
                    {s.bahasa && <span className="shrink-0 text-xs text-slate-400">{s.bahasa}</span>}
                  </li>
                ))}
              </ul>
            ) : rapat.diindeks ? (
              <ChatPanel rapatId={rapat.id} onSumber={(s) => lompat(s.detik)} />
            ) : (
              <div className="space-y-2 p-4 text-sm text-slate-600">
                <p>{sedangProses ? 'Indeks chatbot sedang disiapkan...' : 'Indeks chatbot untuk rapat ini belum ada.'}</p>
                {!sedangProses && (
                  <button onClick={indeksUlang} className="rounded border border-slate-300 px-3 py-1.5 hover:bg-slate-50">
                    Indeks ulang
                  </button>
                )}
              </div>
            )}
          </section>
        )}
      </div>
    </div>
  )
}
