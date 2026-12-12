import { useEffect, useRef, useState } from 'react'
import { api, formatMenit } from '../api.js'

function Sumber({ s, tampilkanJudul, onSumber }) {
  return (
    <li className="text-xs">
      <button
        type="button"
        onClick={() => onSumber(s)}
        className="rounded bg-white px-1.5 py-0.5 font-medium text-blue-700 shadow-sm ring-1 ring-slate-200 hover:bg-blue-50"
        title="Putar rekaman dari menit ini"
      >
        ▶ {tampilkanJudul ? `${s.judul} · ` : ''}menit {formatMenit(s.detik)}
      </button>
      {s.status !== 'terbukti' && <span className="ml-1 text-red-700">(kutipan tidak terverifikasi)</span>}
      <p className="mt-0.5 text-slate-500 italic">“{s.kutipan}”</p>
    </li>
  )
}

function Jawaban({ h, tampilkanJudul, onSumber }) {
  return (
    <div className="max-w-[90%] space-y-2 rounded-lg rounded-tl-none bg-slate-100 px-3 py-2 text-sm">
      <p className="whitespace-pre-line">{h.jawaban}</p>
      {h.tanpa_sumber && (
        <p className="text-xs text-red-700">
          Peringatan: jawaban ini tidak didukung kutipan rekaman yang terverifikasi. Periksa sendiri di rekaman.
        </p>
      )}
      {h.sumber?.length > 0 && (
        <ul className="space-y-1.5 border-t border-slate-200 pt-2">
          {h.sumber.map((s, i) => (
            <Sumber key={i} s={s} tampilkanJudul={tampilkanJudul} onSumber={onSumber} />
          ))}
        </ul>
      )}
      {h.waktu_tampil_detik != null && (
        <p className="text-[11px] text-slate-400">Dijawab dalam {h.waktu_tampil_detik.toFixed(1)} detik</p>
      )}
    </div>
  )
}

/**
 * Chat tanya jawab. rapatId = null → mencari di semua rapat.
 * Waktu dari tombol kirim sampai jawaban tampil diukur di browser dan dilaporkan ke server (RQ2).
 */
export default function ChatPanel({ rapatId = null, onSumber, kelasTinggi = 'h-[60vh]' }) {
  const [riwayat, setRiwayat] = useState([])
  const [teks, setTeks] = useState('')
  const [menunggu, setMenunggu] = useState(false)
  const [detikTunggu, setDetikTunggu] = useState(0)
  const [error, setError] = useState('')
  const ukur = useRef(null) // { id, t0 } jawaban yang waktunya belum dilaporkan
  const bawah = useRef(null)

  useEffect(() => {
    api
      .riwayatChat(rapatId)
      .then(setRiwayat)
      .catch(() => {})
  }, [rapatId])

  // Setelah jawaban baru benar-benar digambar di layar: catat waktunya
  useEffect(() => {
    bawah.current?.scrollIntoView({ block: 'nearest' })
    if (!ukur.current) return
    const { id, t0 } = ukur.current
    ukur.current = null
    requestAnimationFrame(() => {
      const detik = (performance.now() - t0) / 1000
      api.laporWaktuChat(id, detik).catch(() => {})
      setRiwayat((r) => r.map((x) => (x.id === id ? { ...x, waktu_tampil_detik: detik } : x)))
    })
  }, [riwayat])

  useEffect(() => {
    if (!menunggu) return
    const mulai = Date.now()
    const t = setInterval(() => setDetikTunggu(Math.floor((Date.now() - mulai) / 1000)), 500)
    return () => {
      clearInterval(t)
      setDetikTunggu(0)
    }
  }, [menunggu])

  async function kirim(e) {
    e.preventDefault()
    const q = teks.trim()
    if (!q || menunggu) return
    const t0 = performance.now()
    setTeks('')
    setError('')
    setMenunggu(true)
    setRiwayat((r) => [...r, { sementara: true, pertanyaan: q }])
    try {
      const h = await api.tanya(q, rapatId)
      ukur.current = { id: h.id, t0 }
      setRiwayat((r) => [...r.filter((x) => !x.sementara), h])
    } catch (err) {
      setError(err.message)
      setTeks(q)
      setRiwayat((r) => r.filter((x) => !x.sementara))
    } finally {
      setMenunggu(false)
    }
  }

  return (
    <div className="flex flex-col">
      <div className={`${kelasTinggi} space-y-3 overflow-y-auto p-3`}>
        {riwayat.length === 0 && (
          <p className="text-sm text-slate-500">
            Tanyakan apa saja tentang {rapatId == null ? 'semua rapat' : 'rapat ini'}, misalnya “Apa saja keputusan
            rapat?” atau “Siapa yang bertugas menyiapkan konsumsi?”. Jawaban selalu menyertakan menit rekaman.
          </p>
        )}
        {riwayat.map((h, i) => (
          <div key={h.id ?? `s${i}`} className="space-y-2">
            <div className="flex justify-end">
              <p className="max-w-[85%] rounded-lg rounded-tr-none bg-blue-600 px-3 py-2 text-sm text-white">
                {h.pertanyaan}
              </p>
            </div>
            {h.sementara ? (
              <p className="text-sm text-slate-500">Mencari di rekaman... {detikTunggu > 0 && `(${detikTunggu} detik)`}</p>
            ) : (
              <Jawaban h={h} tampilkanJudul={rapatId == null} onSumber={onSumber} />
            )}
          </div>
        ))}
        <div ref={bawah} />
      </div>
      {error && <p className="px-3 text-sm text-red-700">{error}</p>}
      <form onSubmit={kirim} className="flex gap-2 border-t border-slate-200 p-3">
        <input
          value={teks}
          onChange={(e) => setTeks(e.target.value)}
          placeholder="Tulis pertanyaan..."
          className="min-w-0 flex-1 rounded border border-slate-300 px-3 py-2 text-sm"
        />
        <button
          disabled={menunggu || !teks.trim()}
          className="rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          Kirim
        </button>
      </form>
    </div>
  )
}
