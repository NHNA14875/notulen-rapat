import {
  ArrowLeft,
  CalendarDays,
  Clock,
  DatabaseZap,
  Headphones,
  Languages,
  MessagesSquare,
  RotateCcw,
  ScrollText,
  Tag,
  Trash2,
} from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, formatDurasi, formatMenit, formatTanggal, LABEL_JENIS } from '../api.js'
import ChatPanel from '../components/ChatPanel.jsx'
import { Kartu, KeadaanKosong, Kerangka, KotakPesan, Memuat, Tombol } from '../components/Dasar.jsx'
import NotulenPanel from '../components/NotulenPanel.jsx'
import { LencanaStatus, ProgresRapat } from '../components/StatusRapat.jsx'
import { useJudulHalaman } from '../hooks/useJudulHalaman.js'
import { useToast } from '../ui.js'

const kunciSegmen = (s) => s.urutan ?? s.id

function TautanKembali() {
  return (
    <Link to="/" className="inline-flex items-center gap-1.5 rounded-md text-ket font-semibold text-ungu hover:underline">
      <ArrowLeft aria-hidden className="size-4" />
      Kembali ke daftar
    </Link>
  )
}

function Meta({ ikon: Ikon, children }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <Ikon aria-hidden className="size-4 text-ungu" />
      {children}
    </span>
  )
}

function KerangkaHalaman() {
  return (
    <div className="space-y-5" aria-busy="true">
      <Kerangka className="h-4 w-32" />
      <Kartu className="space-y-4 p-5">
        <Kerangka className="h-7 w-2/3" />
        <Kerangka className="h-4 w-1/2" />
        <Kerangka className="h-16 w-full" />
      </Kartu>
      <div className="grid gap-5 lg:grid-cols-[3fr_2fr]">
        <Kartu className="space-y-3 p-5">
          <Kerangka className="h-6 w-28" />
          <Kerangka className="h-20 w-full" />
          <Kerangka className="h-20 w-full" />
        </Kartu>
        <Kartu className="space-y-3 p-5">
          <Kerangka className="h-8 w-full" />
          <Kerangka className="h-40 w-full" />
        </Kartu>
      </div>
      <span className="sr-only">Memuat...</span>
    </div>
  )
}

export default function DetailRapat() {
  const { id } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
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
    try {
      await api.indeksUlang(id)
      toast.info('Indeks sedang dibuat ulang. Coba lagi sebentar.')
    } catch (e) {
      toast.galat(e.message)
    }
    setTimeout(muat, 3000)
  }

  async function hapus() {
    if (!confirm('Hapus rapat ini beserta rekaman, transkrip, dan notulennya?')) return
    try {
      await api.hapus(id)
      toast.sukses('Rapat dihapus.')
      navigate('/')
    } catch (e) {
      toast.galat(e.message)
    }
  }

  async function ulang() {
    try {
      await api.ulang(id)
    } catch (e) {
      toast.galat(e.message)
    }
    muat()
  }

  async function susunUlang() {
    if (!confirm('Susun ulang draf notulen dari transkrip? Draf sekarang akan diganti.')) return
    try {
      await api.susunUlangNotulen(id)
      setNotulen(null)
      muat()
    } catch (e) {
      toast.galat(e.message)
    }
  }

  if (error)
    return (
      <div className="mx-auto max-w-xl space-y-4">
        <TautanKembali />
        <KotakPesan nada="galat" role="alert">
          <p className="text-isi">{error}</p>
        </KotakPesan>
      </div>
    )
  if (!rapat) return <KerangkaHalaman />

  return (
    <div className="space-y-5">
      <TautanKembali />

      <Kartu className="p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0 flex-1 basis-72">
            <h1 className="text-[22px] leading-tight break-words sm:text-judul">{rapat.judul}</h1>
            <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-ket text-ungu-tua">
              <Meta ikon={CalendarDays}>{formatTanggal(rapat.tanggal)}</Meta>
              <Meta ikon={Tag}>{LABEL_JENIS[rapat.jenis] || rapat.jenis}</Meta>
              {rapat.durasi_detik > 0 && <Meta ikon={Clock}>durasi {formatMenit(rapat.durasi_detik)}</Meta>}
              {rapat.bahasa && <Meta ikon={Languages}>bahasa dominan: {rapat.bahasa}</Meta>}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <LencanaStatus status={rapat.status} />
            {rapat.status === 'gagal' && (
              <Tombol varian="sekunder" ukuran="sm" ikon={RotateCcw} onClick={ulang}>
                Proses ulang
              </Tombol>
            )}
            <Tombol varian="bahaya" ukuran="sm" ikon={Trash2} onClick={hapus}>
              Hapus
            </Tombol>
          </div>
        </div>

        <div className="mt-5 border-t border-lavender-garis pt-5">
          <ProgresRapat rapat={rapat} />
          {rapat.waktu_transkripsi_detik > 0 && (
            <p className="mt-3 text-ket text-ungu-tua">
              Waktu proses sistem: <b className="text-ungu-gelap">{formatDurasi(rapat.waktu_transkripsi_detik + rapat.waktu_notulen_detik)}</b>{' '}
              (transkripsi {rapat.waktu_transkripsi_detik.toFixed(1)} detik dengan {rapat.model_stt} {rapat.device_stt}
              {rapat.waktu_notulen_detik > 0 && `; notulen ${rapat.waktu_notulen_detik.toFixed(1)} detik`}).
            </p>
          )}
        </div>
      </Kartu>

      {segmen.length > 0 && (
        <div className="sticky top-0 z-20 -mx-3 bg-latar/90 px-3 py-2 backdrop-blur sm:-mx-4 sm:px-4">
          <div className="flex items-center gap-3 rounded-kartu border border-lavender-garis bg-white py-1.5 pr-1.5 pl-3 shadow-kartu">
            <span className="hidden items-center gap-2 text-ket font-semibold text-ungu-tua sm:inline-flex">
              <Headphones aria-hidden className="size-4 text-ungu" />
              Rekaman
            </span>
            <audio ref={audioRef} controls src={api.audioUrl(id)} className="h-10 w-full min-w-0" />
          </div>
        </div>
      )}

      <div className={`grid gap-5 ${segmen.length > 0 ? 'lg:grid-cols-[3fr_2fr]' : ''}`}>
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
          <Kartu className="p-4 sm:p-5 lg:self-start">
            <h2 className="text-subjudul">Notulen</h2>
            {sedangProses ? (
              <Memuat teks="Notulen sedang disiapkan..." className="py-10" />
            ) : (
              <KeadaanKosong className="py-8">Notulen belum tersedia.</KeadaanKosong>
            )}
          </Kartu>
        )}

        {segmen.length > 0 && (
          <Kartu className="overflow-hidden lg:sticky lg:top-24 lg:self-start">
            <div className="flex border-b border-lavender-garis bg-latar">
              {[
                ['transkrip', 'Transkrip', ScrollText],
                ['chat', 'Tanya rapat ini', MessagesSquare],
              ].map(([k, label, Ikon]) => (
                <button
                  key={k}
                  type="button"
                  aria-pressed={tab === k}
                  onClick={() => setTab(k)}
                  className={`-mb-px inline-flex flex-1 items-center justify-center gap-2 border-b-[3px] px-4 py-3 text-ket font-semibold transition-colors sm:flex-none ${
                    tab === k
                      ? 'border-ungu bg-white text-ungu'
                      : 'border-transparent text-ungu-tua hover:bg-white/60 hover:text-ungu-gelap'
                  }`}
                >
                  <Ikon aria-hidden className="size-4" />
                  {label}
                </button>
              ))}
            </div>
            {tab === 'transkrip' ? (
              <ul ref={daftarSegmenRef} className="relative max-h-[60vh] divide-y divide-lavender overflow-y-auto lg:max-h-[70vh]">
                {segmen.map((s) => {
                  const sorot = aktif === kunciSegmen(s)
                  return (
                    <li
                      key={s.id}
                      ref={(el) => (segmenRef.current[kunciSegmen(s)] = el)}
                      data-aktif={sorot ? 'true' : undefined}
                      aria-current={sorot ? 'true' : undefined}
                      className={`flex gap-3 px-3 py-2.5 sm:px-4 ${sorot ? 'bg-kuning/25 shadow-[inset_4px_0_0_var(--color-kuning)]' : ''}`}
                    >
                      <button
                        type="button"
                        onClick={() => lompat(s.mulai_detik)}
                        title="Putar rekaman dari menit ini"
                        className="h-fit w-14 shrink-0 rounded-md px-1 py-0.5 text-left font-mono text-ket font-semibold text-ungu hover:bg-ungu/10"
                      >
                        {formatMenit(s.mulai_detik)}
                      </button>
                      <span className="min-w-0 flex-1 text-isi break-words">{s.teks}</span>
                      {s.bahasa && (
                        <span className="h-fit shrink-0 rounded bg-lavender px-1.5 py-0.5 text-[11px] font-semibold text-ungu-tua uppercase">
                          {s.bahasa}
                        </span>
                      )}
                    </li>
                  )
                })}
              </ul>
            ) : rapat.diindeks ? (
              <ChatPanel rapatId={rapat.id} onSumber={(s) => lompat(s.detik)} />
            ) : (
              <KeadaanKosong
                className="py-8"
                aksi={
                  !sedangProses && (
                    <Tombol varian="sekunder" ukuran="sm" ikon={DatabaseZap} onClick={indeksUlang}>
                      Indeks ulang
                    </Tombol>
                  )
                }
              >
                {sedangProses ? 'Indeks chatbot sedang disiapkan...' : 'Indeks chatbot untuk rapat ini belum ada.'}
              </KeadaanKosong>
            )}
          </Kartu>
        )}
      </div>
    </div>
  )
}
