import { CalendarDays, ChevronRight, Clock, CloudUpload, FileAudio, Gauge, Languages, Tag, Upload } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, formatMenit, formatTanggal, LABEL_JENIS } from '../api.js'
import { Kartu, KeadaanKosong, Kerangka, KotakPesan, Tombol } from '../components/Dasar.jsx'
import { LencanaStatus } from '../components/StatusRapat.jsx'
import { useJudulHalaman } from '../hooks/useJudulHalaman.js'
import { KELAS_INPUT, KELAS_LABEL } from '../ui.js'

const STATUS_PROSES = ['menunggu', 'transkripsi', 'menyusun_notulen']

function hariIni() {
  return new Date().toISOString().slice(0, 10)
}

function ukuranFile(byte) {
  if (byte >= 1024 * 1024) return `${(byte / (1024 * 1024)).toLocaleString('id-ID', { maximumFractionDigits: 1 })} MB`
  return `${Math.max(1, Math.round(byte / 1024)).toLocaleString('id-ID')} KB`
}

function FormUnggah() {
  const navigate = useNavigate()
  const [judul, setJudul] = useState('')
  const [tanggal, setTanggal] = useState(hariIni())
  const [jenis, setJenis] = useState('organisasi')
  const [file, setFile] = useState(null)
  const [kirim, setKirim] = useState(false)
  const [error, setError] = useState('')
  const [seret, setSeret] = useState(false)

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
      // Langsung ke halaman rapat: progres → notulen → chat
      const r = await api.unggah(fd)
      navigate(`/rapat/${r.id}`)
    } catch (err) {
      setError(err.message)
      setKirim(false)
    }
  }

  function jatuhkan(e) {
    e.preventDefault()
    setSeret(false)
    const f = e.dataTransfer.files?.[0]
    if (f) {
      setFile(f)
      setError('')
    }
  }

  return (
    <Kartu as="form" onSubmit={submit} className="space-y-4 p-4 sm:p-5">
      <h2 className="flex items-center gap-2 text-subjudul">
        <Upload aria-hidden className="size-5 text-ungu" />
        Unggah rekaman rapat
      </h2>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
        <label className={`${KELAS_LABEL} sm:col-span-2 lg:col-span-1 xl:col-span-2`}>
          Judul rapat
          <input
            required
            value={judul}
            onChange={(e) => setJudul(e.target.value)}
            className={KELAS_INPUT}
            placeholder="Contoh: Rapat persiapan seminar"
          />
        </label>
        <label className={KELAS_LABEL}>
          Tanggal
          <input type="date" required value={tanggal} onChange={(e) => setTanggal(e.target.value)} className={KELAS_INPUT} />
        </label>
        <label className={KELAS_LABEL}>
          Jenis rapat
          <select value={jenis} onChange={(e) => setJenis(e.target.value)} className={KELAS_INPUT}>
            {Object.entries(LABEL_JENIS).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <div className="sm:col-span-2 lg:col-span-1 xl:col-span-2">
          <span id="label-file" className={KELAS_LABEL}>
            File rekaman (mp3, wav, m4a, webm)
          </span>
          <label
            onDragOver={(e) => {
              e.preventDefault()
              setSeret(true)
            }}
            onDragLeave={() => setSeret(false)}
            onDrop={jatuhkan}
            className={`mt-1 flex cursor-pointer flex-col items-center gap-1.5 rounded-xl border-2 border-dashed px-4 py-6 text-center transition-colors has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-offset-2 has-[input:focus-visible]:outline-ungu ${
              seret ? 'border-ungu bg-lavender' : 'border-ungu/40 bg-latar hover:border-ungu hover:bg-lavender/60'
            }`}
          >
            <input
              type="file"
              accept=".mp3,.wav,.m4a,.webm,audio/*"
              aria-labelledby="label-file"
              onChange={(e) => {
                setFile(e.target.files[0] || null)
                setError('')
              }}
              className="sr-only"
            />
            {file ? (
              <>
                <FileAudio aria-hidden className="size-7 text-ungu" />
                <span className="max-w-full font-semibold break-all text-ungu-gelap">{file.name}</span>
                <span className="text-ket text-ungu-tua">{ukuranFile(file.size)} · klik untuk mengganti</span>
              </>
            ) : (
              <>
                <CloudUpload aria-hidden className="size-7 text-ungu" />
                <span className="font-semibold text-ungu-gelap">
                  Seret file ke sini atau <span className="text-ungu underline">pilih file</span>
                </span>
                <span className="text-ket text-ungu-tua">Rekaman rapat dengan izin peserta</span>
              </>
            )}
          </label>
        </div>
      </div>
      {error && (
        <KotakPesan nada="galat" role="alert">
          <p>{error}</p>
        </KotakPesan>
      )}
      <Tombol type="submit" disabled={kirim} ikon={Upload} className="w-full sm:w-auto lg:w-full xl:w-auto">
        {kirim ? 'Mengunggah...' : 'Unggah dan proses'}
      </Tombol>
    </Kartu>
  )
}

// Pemakaian token LLM hari ini (untuk menjaga kuota gratis penyedia LLM)
function PemakaianLLM({ segarkan }) {
  const [d, setD] = useState(null)
  useEffect(() => {
    api
      .penggunaanLlm()
      .then(setD)
      .catch(() => setD(null))
  }, [segarkan])
  if (!d) return null
  const angka = (x) => (x || 0).toLocaleString('id-ID')
  const t = d.total
  const batas = d.batas_token_harian
  const persen = batas > 0 ? Math.min(100, (100 * t.token_total) / batas) : 0
  const warna = persen >= 100 ? 'bg-merah' : persen >= 80 ? 'bg-kuning' : 'bg-ungu'
  return (
    <Kartu className="p-4 sm:p-5">
      <h2 className="flex items-center gap-2 text-isi font-bold">
        <Gauge aria-hidden className="size-5 text-ungu" />
        Pemakaian LLM hari ini
      </h2>
      <p className="mt-3 flex flex-wrap items-baseline gap-x-2">
        <span className="text-judul leading-none font-bold">{angka(t.token_total)}</span>
        <span className="text-ket text-ungu-tua">token{batas ? ` dari ${angka(batas)}` : ''}</span>
      </p>
      {batas > 0 && (
        <div
          role="progressbar"
          aria-label="Pemakaian token terhadap batas harian"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(persen)}
          className="mt-3 h-2 overflow-hidden rounded-full bg-lavender"
        >
          <div className={`h-full rounded-full ${warna}`} style={{ width: `${persen}%` }} />
        </div>
      )}
      <p className="mt-2 text-ket text-ungu-tua">
        {angka(t.permintaan)} permintaan
        {batas ? (
          <>
            {' '}
            · sisa <b className="text-ungu-gelap">{angka(d.sisa_token)}</b> token
          </>
        ) : null}
      </p>
      <p className="mt-1 text-ket text-ungu-tua">Penyedia: {d.provider}. Dihitung dari notulen dan chat aplikasi ini.</p>
    </Kartu>
  )
}

function ItemRapat({ r }) {
  const berprogres = ['transkripsi', 'menyusun_notulen'].includes(r.status)
  return (
    <li>
      <Link
        to={`/rapat/${r.id}`}
        className="group flex items-center gap-3 rounded-kartu border border-lavender-garis bg-white p-3 shadow-kartu transition-colors hover:border-ungu/50 hover:bg-lavender/30 sm:gap-4 sm:p-4"
      >
        <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-lavender text-ungu">
          <FileAudio aria-hidden className="size-5" />
        </span>
        <div className="min-w-0 flex-1 sm:flex sm:items-center sm:gap-4">
          <div className="min-w-0 flex-1">
            <p className="line-clamp-2 font-semibold break-words text-ungu-gelap group-hover:text-ungu">{r.judul}</p>
            <p className="mt-0.5 flex flex-wrap gap-x-3 gap-y-0.5 text-ket text-ungu-tua">
              <span className="inline-flex items-center gap-1">
                <CalendarDays aria-hidden className="size-3.5" />
                {formatTanggal(r.tanggal)}
              </span>
              <span className="inline-flex items-center gap-1">
                <Tag aria-hidden className="size-3.5" />
                {LABEL_JENIS[r.jenis] || r.jenis}
              </span>
              {r.durasi_detik > 0 && (
                <span className="inline-flex items-center gap-1">
                  <Clock aria-hidden className="size-3.5" />
                  {formatMenit(r.durasi_detik)}
                </span>
              )}
              {r.bahasa && (
                <span className="inline-flex items-center gap-1">
                  <Languages aria-hidden className="size-3.5" />
                  bahasa: {r.bahasa}
                </span>
              )}
            </p>
            {berprogres && (
              <div className="mt-2 h-1.5 max-w-60 overflow-hidden rounded-full bg-lavender" aria-hidden="true">
                <div className="h-full rounded-full bg-ungu" style={{ width: `${Math.round(r.progres)}%` }} />
              </div>
            )}
          </div>
          <div className="mt-2 flex shrink-0 items-center gap-2 sm:mt-0">
            {berprogres && <span className="text-ket font-semibold text-ungu-tua">{Math.round(r.progres)}%</span>}
            <LencanaStatus status={r.status} />
          </div>
        </div>
        <ChevronRight aria-hidden className="size-5 shrink-0 text-ungu-tua/70 group-hover:text-ungu" />
      </Link>
    </li>
  )
}

function KerangkaDaftar() {
  return (
    <div aria-busy="true">
      <span className="sr-only">Memuat daftar rapat...</span>
      <ul className="space-y-3">
        {[0, 1, 2].map((i) => (
          <li key={i} className="flex items-center gap-4 rounded-kartu border border-lavender-garis bg-white p-4 shadow-kartu">
            <Kerangka className="size-11 rounded-xl" />
            <div className="flex-1 space-y-2">
              <Kerangka className="h-4 w-3/5" />
              <Kerangka className="h-3 w-2/5" />
            </div>
            <Kerangka className="hidden h-6 w-20 rounded-full sm:block" />
          </li>
        ))}
      </ul>
    </div>
  )
}

export default function DaftarRapat() {
  const [rapat, setRapat] = useState(null)
  const [error, setError] = useState('')
  useJudulHalaman('Daftar rapat')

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
  const adaProses = (rapat || []).some((r) => STATUS_PROSES.includes(r.status))
  useEffect(() => {
    if (!adaProses) return
    const t = setInterval(muat, 2000)
    return () => clearInterval(t)
  }, [adaProses, muat])

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_380px] lg:items-start">
      <section className="min-w-0">
        <div className="mb-4">
          <h1 className="text-judul">Daftar rapat</h1>
          <p className="mt-1 text-ungu-tua">Rekaman yang sudah diunggah, dari yang terbaru.</p>
        </div>
        {error && (
          <KotakPesan nada="galat" role="alert" className="mb-4">
            <p>Gagal memuat: {error}</p>
          </KotakPesan>
        )}
        {rapat === null ? (
          !error && <KerangkaDaftar />
        ) : rapat.length === 0 ? (
          <Kartu>
            <KeadaanKosong judul="Belum ada rapat">
              Unggah rekaman pertama lewat formulir unggah. Notulen dan transkrip akan muncul di sini.
            </KeadaanKosong>
          </Kartu>
        ) : (
          <ul className="space-y-3">
            {rapat.map((r) => (
              <ItemRapat key={r.id} r={r} />
            ))}
          </ul>
        )}
      </section>
      <aside className="space-y-4">
        <FormUnggah />
        <PemakaianLLM segarkan={rapat} />
      </aside>
    </div>
  )
}
