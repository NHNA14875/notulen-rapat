import { CheckCircle2, Info, TriangleAlert, X } from 'lucide-react'
import { useCallback, useRef, useState } from 'react'
import { KELAS_KARTU, KonteksToast, kelasTombol } from '../ui.js'

// ---------- Tombol & kartu ----------
export function Tombol({ varian = 'utama', ukuran = 'md', ikon: Ikon, className = '', type = 'button', children, ...rest }) {
  return (
    <button type={type} className={kelasTombol(varian, ukuran, className)} {...rest}>
      {Ikon && <Ikon />}
      {children}
    </button>
  )
}

export function Kartu({ as: Tag = 'section', className = '', children, ...rest }) {
  return (
    <Tag className={`${KELAS_KARTU} ${className}`} {...rest}>
      {children}
    </Tag>
  )
}

// Lencana kecil (status, label). nada menentukan warna dari palet.
const NADA = {
  netral: 'bg-lavender text-ungu-tua',
  ungu: 'bg-ungu/10 text-ungu',
  'ungu-solid': 'bg-ungu text-white',
  kuning: 'bg-kuning text-ungu-gelap',
  'kuning-lembut': 'bg-kuning/30 text-ungu-gelap',
  hijau: 'bg-hijau/10 text-hijau',
  merah: 'bg-merah-latar text-merah',
}

export function Lencana({ nada = 'netral', ikon: Ikon, className = '', children, ...rest }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-ket font-semibold whitespace-nowrap ${NADA[nada]} ${className}`}
      {...rest}
    >
      {Ikon && <Ikon aria-hidden className="size-3.5 shrink-0" />}
      {children}
    </span>
  )
}

// ---------- Motif gelombang suara ----------
// Bar vertikal ungu dengan bar kuning di tengah, seperti di slide judul presentasi.
const POLA = {
  logo: { tinggi: [0.36, 0.6, 0.84, 1, 0.84, 0.6, 0.36], kuning: [2, 3, 4], lebar: 3, celah: 2.2 },
  progres: { tinggi: [0.4, 0.7, 0.5, 0.85, 1, 0.8, 0.55, 0.75, 0.42], kuning: [3, 4, 5], lebar: 3, celah: 2.4 },
  ilustrasi: {
    tinggi: [0.22, 0.4, 0.3, 0.56, 0.44, 0.7, 0.52, 0.84, 0.66, 0.94, 1, 0.9, 0.68, 0.8, 0.5, 0.64, 0.38, 0.5, 0.28, 0.2],
    kuning: [8, 9, 10, 11],
    lebar: 3.2,
    celah: 2.6,
  },
}

export function Gelombang({ varian = 'ilustrasi', animasi = false, gelap = false, className = '' }) {
  const { tinggi, kuning, lebar, celah } = POLA[varian]
  const T = 40
  const W = tinggi.length * lebar + (tinggi.length - 1) * celah
  return (
    <svg
      viewBox={`0 0 ${W} ${T}`}
      aria-hidden="true"
      focusable="false"
      className={`${animasi ? 'gelombang-animasi' : ''} ${className}`}
    >
      {tinggi.map((h, i) => (
        <rect
          key={i}
          x={i * (lebar + celah)}
          y={(T - h * T) / 2}
          width={lebar}
          height={h * T}
          rx={lebar / 2}
          className={kuning.includes(i) ? 'fill-kuning' : gelap ? 'fill-lavender-garis' : 'fill-ungu'}
          style={animasi ? { animationDelay: `${-((i * 0.17) % 1.2).toFixed(2)}s` } : undefined}
        />
      ))}
    </svg>
  )
}

// Logo: gelombang dalam ubin ungu gelap + nama aplikasi
export function Logo({ ukuran = 'md', className = '' }) {
  const besar = ukuran === 'lg'
  return (
    <span className={`inline-flex items-center gap-2.5 ${className}`}>
      <span
        className={`grid place-items-center rounded-lg bg-ungu-gelap ring-1 ring-white/15 ${besar ? 'size-12' : 'size-9'}`}
      >
        <Gelombang varian="logo" gelap className={besar ? 'h-7' : 'h-5'} />
      </span>
      <span className={`font-bold tracking-tight ${besar ? 'text-subjudul' : 'text-[17px]'}`}>Notulen Berbukti</span>
    </span>
  )
}

// ---------- Keadaan kosong & kerangka memuat ----------
export function KeadaanKosong({ judul, tingkat: Judul = 'h2', children, aksi, className = '' }) {
  return (
    <div className={`flex flex-col items-center px-4 py-10 text-center ${className}`}>
      <Gelombang className="h-14 w-auto max-w-full opacity-90" />
      {judul && <Judul className={`mt-5 ${Judul === 'h1' ? 'text-judul' : 'text-subjudul'}`}>{judul}</Judul>}
      {children && <div className="mt-1.5 max-w-md text-isi text-ungu-tua">{children}</div>}
      {aksi && <div className="mt-5">{aksi}</div>}
    </div>
  )
}

export function Kerangka({ className = '' }) {
  return <div aria-hidden="true" className={`rounded-md bg-lavender motion-safe:animate-pulse ${className}`} />
}

// Indikator memuat dengan gelombang bergerak (layar penuh / bagian halaman)
export function Memuat({ teks = 'Memuat...', className = '' }) {
  return (
    <div role="status" className={`flex flex-col items-center justify-center gap-3 text-ket text-ungu-tua ${className}`}>
      <Gelombang varian="progres" animasi className="h-8" />
      <span>{teks}</span>
    </div>
  )
}

// Kotak pesan (info / galat / sukses) di dalam halaman
const NADA_PESAN = {
  info: { kelas: 'border-ungu/25 bg-lavender text-ungu-gelap', ikon: Info, warnaIkon: 'text-ungu' },
  galat: { kelas: 'border-merah/30 bg-merah-latar text-merah', ikon: TriangleAlert, warnaIkon: 'text-merah' },
  peringatan: { kelas: 'border-kuning bg-kuning/20 text-ungu-gelap', ikon: TriangleAlert, warnaIkon: 'text-ungu-gelap' },
  sukses: { kelas: 'border-hijau/30 bg-hijau/10 text-ungu-gelap', ikon: CheckCircle2, warnaIkon: 'text-hijau' },
}

export function KotakPesan({ nada = 'info', ikon, className = '', children, ...rest }) {
  const n = NADA_PESAN[nada]
  const Ikon = ikon || n.ikon
  return (
    <div className={`flex gap-2.5 rounded-xl border px-3.5 py-3 text-ket ${n.kelas} ${className}`} {...rest}>
      <Ikon aria-hidden className={`mt-0.5 size-4 shrink-0 ${n.warnaIkon}`} />
      <div className="min-w-0 flex-1 space-y-1">{children}</div>
    </div>
  )
}

// ---------- Toast ----------
const GAYA_TOAST = {
  sukses: { ikon: CheckCircle2, warna: 'text-hijau', garis: 'border-l-hijau' },
  galat: { ikon: TriangleAlert, warna: 'text-merah', garis: 'border-l-merah' },
  info: { ikon: Info, warna: 'text-ungu', garis: 'border-l-ungu' },
}

export function PenyediaToast({ children }) {
  const [daftar, setDaftar] = useState([])
  const nomor = useRef(0)

  const tutup = useCallback((id) => setDaftar((d) => d.filter((t) => t.id !== id)), [])
  const tampilkan = useCallback(
    ({ jenis, pesan }) => {
      const id = ++nomor.current
      setDaftar((d) => [...d.slice(-3), { id, jenis, pesan }])
      setTimeout(() => tutup(id), jenis === 'galat' ? 9000 : 5000)
    },
    [tutup],
  )

  return (
    <KonteksToast.Provider value={tampilkan}>
      {children}
      <div className="pointer-events-none fixed inset-x-3 bottom-3 z-50 flex flex-col items-stretch gap-2 sm:inset-x-auto sm:right-5 sm:bottom-5 sm:w-96">
        {daftar.map((t) => {
          const g = GAYA_TOAST[t.jenis] || GAYA_TOAST.info
          const Ikon = g.ikon
          return (
            <div
              key={t.id}
              role={t.jenis === 'galat' ? 'alert' : 'status'}
              className={`toast-masuk pointer-events-auto flex items-start gap-3 rounded-xl border border-l-4 border-lavender-garis bg-white px-4 py-3 text-isi shadow-melayang ${g.garis}`}
            >
              <Ikon aria-hidden className={`mt-0.5 size-5 shrink-0 ${g.warna}`} />
              <p className="min-w-0 flex-1 break-words">{t.pesan}</p>
              <button
                type="button"
                onClick={() => tutup(t.id)}
                aria-label="Tutup notifikasi"
                className="-m-1 rounded-md p-1 text-ungu-tua hover:bg-lavender"
              >
                <X aria-hidden className="size-4" />
              </button>
            </div>
          )
        })}
      </div>
    </KonteksToast.Provider>
  )
}
