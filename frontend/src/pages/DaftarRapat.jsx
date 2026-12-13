import {
  CalendarDays,
  ChevronRight,
  Clock,
  CloudUpload,
  FileAudio,
  Gauge,
  History,
  Languages,
  Mic,
  Tag,
  Trash2,
  TriangleAlert,
  Upload,
} from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, formatMenit, LABEL_JENIS } from '../api.js'
import { Kartu, KeadaanKosong, Kerangka, KotakPesan, Lencana, Tombol } from '../components/Dasar.jsx'
import PanelRekam from '../components/PanelRekam.jsx'
import { LencanaStatus } from '../components/StatusRapat.jsx'
import { usePerekam } from '../hooks/usePerekam.js'
import { useJudulHalaman } from '../hooks/useJudulHalaman.js'
import { KELAS_INPUT, KELAS_LABEL } from '../ui.js'
import { formatDurasiRekam, namaBerkas } from '../rekaman.js'
import { formatTanggal, formatWaktu, tanggalHariIni } from '../waktu.js'

const STATUS_PROSES = ['menunggu', 'transkripsi', 'menyusun_notulen']

function ukuranFile(byte) {
  if (byte >= 1024 * 1024) return `${(byte / (1024 * 1024)).toLocaleString('id-ID', { maximumFractionDigits: 1 })} MB`
  return `${Math.max(1, Math.round(byte / 1024)).toLocaleString('id-ID')} KB`
}

// Pilihan sumber rekaman di formulir unggah
const MODE_SUMBER = [
  ['file', 'Unggah file', FileAudio],
  ['rekam', 'Rekam langsung', Mic],
]

// Rekaman di IndexedDB yang belum terunggah (tab tertutup, browser crash, pindah halaman saat merekam)
function PemulihanRekaman({ daftar, onPulihkan, onBuang }) {
  return (
    <KotakPesan nada="peringatan" data-pemulihan-rekam="">
      <p className="font-semibold">Ada rekaman yang belum terunggah</p>
      <p>Rekaman ini masih tersimpan di browser ini, misalnya karena tab tertutup sebelum rekaman diunggah.</p>
      <ul className="space-y-2 pt-1">
        {daftar.map((s) => {
          const waktu = formatWaktu(new Date(s.mulai).toISOString())
          return (
            <li key={s.id} className="space-y-1.5">
              <p>
                <b>{waktu}</b> · {formatDurasiRekam(s.durasi_ms)} · {ukuranFile(s.ukuran)}
              </p>
              <span className="flex flex-wrap gap-1.5">
                <Tombol ukuran="xs" ikon={History} aria-label={`Pulihkan rekaman ${waktu}`} onClick={() => onPulihkan(s)}>
                  Pulihkan
                </Tombol>
                <Tombol
                  ukuran="xs"
                  varian="hantu-bahaya"
                  ikon={Trash2}
                  aria-label={`Buang rekaman ${waktu}`}
                  onClick={() => onBuang(s)}
                >
                  Buang
                </Tombol>
              </span>
            </li>
          )
        })}
      </ul>
    </KotakPesan>
  )
}

function FormUnggah() {
  const navigate = useNavigate()
  const [mode, setMode] = useState('file') // file | rekam
  const [judul, setJudul] = useState('')
  const [tanggal, setTanggal] = useState(() => tanggalHariIni())
  const [jenis, setJenis] = useState('organisasi')
  const [file, setFile] = useState(null)
  const [kirim, setKirim] = useState(false)
  const [error, setError] = useState('')
  const [seret, setSeret] = useState(false)
  const perekam = usePerekam()
  const rekam = mode === 'rekam'
  const hasilRekam = rekam && perekam.tahap === 'selesai' ? perekam.hasil : null
  const tampilkanData = !rekam || !!hasilRekam // di mode rekam, data rapat diisi setelah rekaman berhenti
  const tertunda = perekam.tahap === 'siap' ? perekam.tertunda : []

  async function submit(e) {
    e.preventDefault()
    let berkas = file
    if (rekam) {
      if (!hasilRekam) return
      // Hasil rekaman dikirim sebagai file biasa: API dan alur pemrosesan sama dengan unggah file
      berkas = new File([hasilRekam.blob], namaBerkas(hasilRekam.mulai, hasilRekam.ekstensi), { type: hasilRekam.jenis })
    } else if (!file) {
      return setError('Pilih file rekaman dulu.')
    }
    setKirim(true)
    setError('')
    const fd = new FormData()
    fd.append('judul', judul)
    fd.append('tanggal', tanggal)
    fd.append('jenis', jenis)
    fd.append('file', berkas)
    try {
      // Langsung ke halaman rapat: progres → notulen → chat
      const r = await api.unggah(fd)
      if (rekam) await perekam.selesaiUnggah() // salinan di browser tidak diperlukan lagi
      navigate(`/rapat/${r.id}`)
    } catch (err) {
      setError(
        rekam
          ? `Gagal mengunggah: ${err.message.replace(/\.$/, '')}. Rekaman masih tersimpan di browser ini; tekan Unggah dan proses lagi.`
          : err.message,
      )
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
      {tertunda.length > 0 && (
        <PemulihanRekaman
          daftar={tertunda}
          onPulihkan={(s) => {
            setMode('rekam')
            setError('')
            perekam.pulihkan(s)
          }}
          onBuang={(s) => {
            if (window.confirm('Buang rekaman ini? Rekaman yang dibuang tidak bisa dikembalikan.')) perekam.buangTertunda(s.id)
          }}
        />
      )}
      <div role="group" aria-label="Sumber rekaman" className="grid grid-cols-2 gap-1 rounded-xl border border-lavender-garis bg-latar p-1">
        {MODE_SUMBER.map(([k, label, Ikon]) => (
          <button
            key={k}
            type="button"
            aria-pressed={mode === k}
            disabled={perekam.sedangMerekam && mode !== k}
            title={perekam.sedangMerekam && mode !== k ? 'Hentikan rekaman dulu' : undefined}
            onClick={() => {
              setMode(k)
              setError('')
            }}
            className={`inline-flex items-center justify-center gap-1.5 rounded-lg px-2 py-2 text-ket font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
              mode === k ? 'bg-ungu text-white' : 'text-ungu-tua hover:bg-lavender hover:text-ungu-gelap'
            }`}
          >
            <Ikon aria-hidden className="size-4" />
            {label}
          </button>
        ))}
      </div>
      {rekam && <PanelRekam p={perekam} />}
      {tampilkanData && (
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
          {!rekam && (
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
          )}
        </div>
      )}
      {error && (
        <KotakPesan nada="galat" role="alert">
          <p>{error}</p>
        </KotakPesan>
      )}
      {tampilkanData && (
        <Tombol type="submit" disabled={kirim} ikon={Upload} className="w-full sm:w-auto lg:w-full xl:w-auto">
          {kirim ? 'Mengunggah...' : 'Unggah dan proses'}
        </Tombol>
      )}
    </Kartu>
  )
}

// Pemakaian token LLM hari ini. Batas utama = batas aplikasi (LLM_BATAS_TOKEN_HARIAN), yang benar-benar
// menolak permintaan baru. Batas penyedia (Groq TPD) hanya keterangan: Groq menghitung seluruh akun.
const tingkatPakai = (persen) => (persen >= 100 ? 'lewat' : persen >= 80 ? 'dekat' : 'aman')
const WARNA_BILAH = { aman: 'bg-ungu', dekat: 'bg-kuning', lewat: 'bg-merah' }

function PemakaianLLM({ segarkan }) {
  const [d, setD] = useState(null)
  useEffect(() => {
    api
      .penggunaanLlm()
      .then(setD)
      .catch(() => setD(null))
  }, [segarkan])
  if (!d) return null
  const angka = (x) => Math.round(x || 0).toLocaleString('id-ID')
  const dipakai = d.total.token_total || 0
  const batasApp = d.batas_token_harian || 0
  const penyedia = d.batas_penyedia
  const batasPenyedia = penyedia?.token_harian || 0
  const namaPenyedia = penyedia?.nama || d.provider
  const batasUtama = batasApp || batasPenyedia
  const persenApp = batasApp ? (100 * dipakai) / batasApp : 0
  const persenPenyedia = batasPenyedia ? (100 * dipakai) / batasPenyedia : 0
  const persenUtama = batasApp ? persenApp : persenPenyedia
  const tingkat = tingkatPakai(Math.max(persenApp, persenPenyedia))
  const sisa = Math.max(0, batasUtama - dipakai)

  let pesan = null
  if (persenApp >= 100)
    pesan = [
      'galat',
      'Batas aplikasi hari ini tercapai. Notulen dan pertanyaan chatbot baru ditolak sampai besok. Naikkan LLM_BATAS_TOKEN_HARIAN di .env bila kuota Groq masih cukup.',
    ]
  else if (persenPenyedia >= 100)
    pesan = ['galat', `Pemakaian sudah mencapai batas harian ${namaPenyedia}. Permintaan baru bisa ditolak ${namaPenyedia} sampai kuotanya pulih.`]
  else if (tingkat === 'dekat')
    pesan = [
      'peringatan',
      `Sisa ${angka(sisa)} token hari ini. Satu rapat 15 menit memakai ±10 ribu token, jadi rapat panjang bisa gagal di tengah jalan. Lanjutkan besok bila perlu.`,
    ]

  return (
    <Kartu className="p-4 sm:p-5" data-tingkat={tingkat}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-isi font-bold">
          <Gauge aria-hidden className="size-5 text-ungu" />
          Pemakaian LLM hari ini
        </h2>
        {tingkat !== 'aman' && (
          <Lencana nada={tingkat === 'lewat' ? 'merah' : 'kuning'} ikon={TriangleAlert}>
            {tingkat === 'lewat' ? 'Batas tercapai' : 'Mendekati batas'}
          </Lencana>
        )}
      </div>
      <p className="mt-3 flex flex-wrap items-baseline gap-x-2">
        <span className="text-judul leading-none font-bold">{angka(dipakai)}</span>
        <span className="text-ket text-ungu-tua">
          {batasUtama
            ? `dari ${angka(batasUtama)} token (${batasApp ? 'batas aplikasi' : `batas ${namaPenyedia}`})`
            : 'token'}
        </span>
      </p>
      {batasUtama > 0 && (
        <div
          role="progressbar"
          aria-label={batasApp ? 'Pemakaian token terhadap batas harian aplikasi' : `Pemakaian token terhadap batas harian ${namaPenyedia}`}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(persenUtama)}
          className="mt-3 h-2 overflow-hidden rounded-full bg-lavender"
        >
          <div className={`h-full rounded-full ${WARNA_BILAH[tingkat]}`} style={{ width: `${Math.min(100, persenUtama)}%` }} />
        </div>
      )}
      <p className="mt-2 text-ket text-ungu-tua">
        {angka(d.total.permintaan)} permintaan
        {batasUtama > 0 && (
          <>
            {' '}
            · sisa <b className="text-ungu-gelap">{angka(sisa)}</b> token
          </>
        )}
      </p>
      {pesan && (
        <KotakPesan nada={pesan[0]} role={pesan[0] === 'galat' ? 'alert' : undefined} className="mt-3">
          <p>{pesan[1]}</p>
        </KotakPesan>
      )}
      <div className="mt-3 space-y-1 border-t border-lavender pt-3 text-ket text-ungu-tua">
        <p>
          Batas aplikasi:{' '}
          <b className="text-ungu-gelap">{batasApp ? `${angka(batasApp)} token/hari` : 'tidak diatur'}</b>{' '}
          (LLM_BATAS_TOKEN_HARIAN)
        </p>
        {batasPenyedia > 0 && (
          <p>
            Batas {namaPenyedia}: {angka(batasPenyedia)} token/hari untuk seluruh akun
            {penyedia.dari_env ? ' (GROQ_TPD)' : ''}; {Math.round(persenPenyedia)}% terpakai oleh aplikasi ini.
          </p>
        )}
        <p>Penyedia: {d.provider}. Dihitung dari notulen dan chat aplikasi ini.</p>
      </div>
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
