import { Clock, Play, Send, TriangleAlert } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api, formatMenit } from '../api.js'
import { Gelombang, KeadaanKosong, KotakPesan } from './Dasar.jsx'

function Sumber({ s, tampilkanJudul, onSumber }) {
  const menit = formatMenit(s.detik)
  return (
    <li className="space-y-1">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
        <button
          type="button"
          onClick={() => onSumber(s)}
          aria-label={`Sumber: ${tampilkanJudul ? `${s.judul}, ` : ''}menit ${menit}`}
          title="Putar rekaman dari menit ini"
          className="inline-flex max-w-full items-start gap-1.5 rounded-xl bg-white px-2.5 py-1 text-left text-ket font-semibold text-ungu shadow-sm ring-1 ring-ungu/30 hover:bg-ungu hover:text-white"
        >
          <Play aria-hidden className="mt-[3px] size-3 shrink-0 fill-current" />
          {/* Menit lebih dulu agar tidak pernah terpotong; judul rapat boleh membungkus ke baris berikutnya */}
          <span className="min-w-0 break-words">
            <span className="whitespace-nowrap">menit {menit}</span>
            {tampilkanJudul && <span className="font-medium"> · {s.judul}</span>}
          </span>
        </button>
        {s.status !== 'terbukti' && <span className="text-ket font-semibold text-merah">(kutipan tidak terverifikasi)</span>}
      </div>
      <p className="border-l-2 border-ungu/40 pl-2.5 text-ket break-words text-ungu-tua italic">“{s.kutipan}”</p>
    </li>
  )
}

function Jawaban({ h, tampilkanJudul, onSumber }) {
  return (
    <div className="flex items-start gap-2">
      <span aria-hidden className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-full bg-ungu-gelap">
        <Gelombang varian="logo" gelap className="h-3.5" />
      </span>
      <div
        data-jawaban
        className="max-w-[calc(100%-2.5rem)] min-w-0 space-y-3 rounded-2xl rounded-tl-md bg-lavender px-4 py-3 text-isi sm:max-w-[88%]"
      >
        <p className="break-words whitespace-pre-line">{h.jawaban}</p>
        {h.tanpa_sumber && (
          <KotakPesan nada="galat" ikon={TriangleAlert}>
            <p>
              <b>Peringatan: tanpa sumber.</b> Jawaban ini tidak didukung kutipan rekaman yang terverifikasi. Periksa sendiri di
              rekaman.
            </p>
          </KotakPesan>
        )}
        {h.sumber?.length > 0 && (
          <div className="space-y-2 border-t border-lavender-garis pt-2.5">
            <p className="text-[12px] font-semibold tracking-wide text-ungu-tua uppercase">Sumber</p>
            <ul className="space-y-2.5">
              {h.sumber.map((s, i) => (
                <Sumber key={i} s={s} tampilkanJudul={tampilkanJudul} onSumber={onSumber} />
              ))}
            </ul>
          </div>
        )}
        {h.waktu_tampil_detik != null && (
          <p className="inline-flex items-center gap-1 text-[12px] text-ungu-tua">
            <Clock aria-hidden className="size-3.5" />
            Dijawab dalam {h.waktu_tampil_detik.toFixed(1)} detik
          </p>
        )}
      </div>
    </div>
  )
}

/**
 * Chat tanya jawab. rapatId = null → mencari di semua rapat.
 * Waktu dari tombol kirim sampai jawaban tampil diukur di browser dan dilaporkan ke server (RQ2).
 */
export default function ChatPanel({ rapatId = null, onSumber, kelasTinggi = 'h-[60vh]', kelasAkar = '' }) {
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
    <div className={`flex flex-col ${kelasAkar}`}>
      <div className={`${kelasTinggi} space-y-5 overflow-x-hidden overflow-y-auto bg-white p-3 sm:p-4`}>
        {riwayat.length === 0 && (
          <KeadaanKosong judul="Belum ada pertanyaan" className="py-6">
            Tanyakan apa saja tentang {rapatId == null ? 'semua rapat' : 'rapat ini'}, misalnya “Apa saja keputusan
            rapat?” atau “Siapa yang bertugas menyiapkan konsumsi?”. Jawaban selalu menyertakan menit rekaman.
          </KeadaanKosong>
        )}
        {riwayat.map((h, i) => (
          <div key={h.id ?? `s${i}`} className="space-y-3">
            <div className="flex justify-end">
              <p className="max-w-[88%] rounded-2xl rounded-tr-md bg-ungu px-4 py-2.5 text-isi break-words text-white">
                {h.pertanyaan}
              </p>
            </div>
            {h.sementara ? (
              <div className="flex items-center gap-2" role="status">
                <span aria-hidden className="grid size-8 shrink-0 place-items-center rounded-full bg-ungu-gelap">
                  <Gelombang varian="logo" gelap animasi className="h-3.5" />
                </span>
                <p className="inline-flex items-center gap-2 rounded-2xl rounded-tl-md bg-lavender px-4 py-2.5 text-isi text-ungu-tua">
                  <Gelombang varian="progres" animasi className="h-4" />
                  Mencari di rekaman... {detikTunggu > 0 && `(${detikTunggu} detik)`}
                </p>
              </div>
            ) : (
              <Jawaban h={h} tampilkanJudul={rapatId == null} onSumber={onSumber} />
            )}
          </div>
        ))}
        <div ref={bawah} />
      </div>
      {error && (
        <div className="px-3 pb-1 sm:px-4">
          <KotakPesan nada="galat" role="alert">
            {error}
          </KotakPesan>
        </div>
      )}
      <form onSubmit={kirim} className="flex gap-2 border-t border-lavender-garis bg-latar p-3 sm:p-4">
        <input
          value={teks}
          onChange={(e) => setTeks(e.target.value)}
          placeholder="Tulis pertanyaan..."
          aria-label="Pertanyaan"
          className="min-w-0 flex-1 rounded-full border border-ungu-tua/50 bg-white px-4 py-2.5 text-isi placeholder:text-ungu-tua/60 focus:border-ungu focus:ring-2 focus:ring-ungu/25 focus:outline-none"
        />
        <button
          type="submit"
          disabled={menunggu || !teks.trim()}
          className="inline-flex shrink-0 items-center gap-2 rounded-full bg-ungu px-4 py-2.5 text-isi font-semibold text-white shadow-sm hover:bg-ungu-gelap disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:bg-ungu"
        >
          <Send aria-hidden className="size-4" />
          <span className="sr-only sm:not-sr-only">Kirim</span>
        </button>
      </form>
    </div>
  )
}
