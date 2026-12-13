import { AudioLines, Check, CircleCheck, CircleX, Clock, PenLine, X } from 'lucide-react'
import { LABEL_STATUS } from '../api.js'
import { Gelombang, Lencana } from './Dasar.jsx'

// Setiap status rapat punya warna dan ikon sendiri
const GAYA = {
  menunggu: { nada: 'netral', ikon: Clock },
  transkripsi: { nada: 'ungu-solid', ikon: AudioLines },
  menyusun_notulen: { nada: 'kuning', ikon: PenLine },
  selesai: { nada: 'hijau', ikon: CircleCheck },
  gagal: { nada: 'merah', ikon: CircleX },
}

export function LencanaStatus({ status }) {
  const g = GAYA[status] || GAYA.menunggu
  return (
    <Lencana nada={g.nada} ikon={g.ikon}>
      {LABEL_STATUS[status] || status}
    </Lencana>
  )
}

/**
 * Keadaan tiap tahap (transkripsi → indeks → notulen), diturunkan dari data rapat yang sudah ada.
 * Selama indeks dibuat, status backend masih "transkripsi" (progres 100) sampai `diindeks` terisi.
 */
function keadaanTahap(rapat) {
  const s = rapat.status
  const transkripJadi = rapat.waktu_transkripsi_detik > 0
  const transkripsi =
    transkripJadi ? 'selesai' : s === 'transkripsi' ? 'aktif' : s === 'gagal' ? 'gagal' : 'menunggu'
  let indeks = 'menunggu'
  if (rapat.diindeks) indeks = 'selesai'
  else if (s === 'transkripsi' && transkripJadi) indeks = 'aktif'
  else if (transkripJadi && ['menyusun_notulen', 'selesai', 'gagal'].includes(s)) indeks = 'dilewati'
  const notulen =
    s === 'selesai' ? 'selesai' : s === 'menyusun_notulen' ? 'aktif' : s === 'gagal' && transkripJadi ? 'gagal' : 'menunggu'
  return [
    { kunci: 'transkripsi', label: 'Transkripsi', keadaan: transkripsi, berprogres: true },
    { kunci: 'indeks', label: 'Indeks', keadaan: indeks, berprogres: false },
    { kunci: 'notulen', label: 'Notulen', keadaan: notulen, berprogres: true },
  ]
}

const KETERANGAN = {
  selesai: 'Selesai',
  menunggu: 'Menunggu',
  dilewati: 'Tidak tersedia',
  gagal: 'Gagal',
}

function Langkah({ nomor, tahap, progres }) {
  const { keadaan, label } = tahap
  const lingkaran = {
    selesai: 'bg-hijau text-white',
    aktif: 'bg-ungu text-white ring-4 ring-ungu/20',
    menunggu: 'border-2 border-lavender-garis bg-white text-ungu-tua',
    dilewati: 'border-2 border-dashed border-lavender-garis bg-white text-ungu-tua',
    gagal: 'bg-merah text-white',
  }[keadaan]
  const ket =
    keadaan === 'aktif' ? (tahap.berprogres ? `Berjalan · ${Math.round(progres)}%` : 'Berjalan') : KETERANGAN[keadaan]
  return (
    <li className="relative z-10 flex min-w-0 flex-1 flex-col items-center gap-1.5 text-center" data-tahap={tahap.kunci} data-keadaan={keadaan}>
      <span className={`grid size-9 place-items-center rounded-full text-ket font-bold ${lingkaran}`}>
        {keadaan === 'selesai' ? (
          <Check aria-hidden className="size-4.5" strokeWidth={3} />
        ) : keadaan === 'gagal' ? (
          <X aria-hidden className="size-4.5" strokeWidth={3} />
        ) : keadaan === 'aktif' ? (
          <Gelombang varian="logo" animasi gelap className="h-4" />
        ) : (
          nomor
        )}
      </span>
      <span className="text-ket leading-tight font-semibold">{label}</span>
      <span
        className={`text-[12px] leading-tight ${
          keadaan === 'gagal' ? 'font-semibold text-merah' : keadaan === 'aktif' ? 'font-semibold text-ungu' : 'text-ungu-tua'
        }`}
      >
        {ket}
      </span>
    </li>
  )
}

// Stepper pemrosesan: transkripsi → indeks → notulen, dengan progres tahap yang sedang berjalan
export function ProgresRapat({ rapat }) {
  const tahap = keadaanTahap(rapat)
  const aktif = tahap.find((t) => t.keadaan === 'aktif')
  const gagal = rapat.status === 'gagal'
  return (
    <div className="space-y-4">
      <ol className="relative flex items-start" aria-label="Tahap pemrosesan">
        {tahap.map((t, i) => (
          <Langkah key={t.kunci} nomor={i + 1} tahap={t} progres={rapat.progres} />
        ))}
        {/* garis penghubung di belakang lingkaran */}
        <span aria-hidden className="absolute top-[18px] right-[16.6%] left-[16.6%] z-0 h-0.5 bg-lavender-garis" />
      </ol>
      {aktif?.berprogres && (
        <div
          className="h-2 w-full overflow-hidden rounded-full bg-lavender"
          role="progressbar"
          aria-label={`Progres ${aktif.label.toLowerCase()}`}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(rapat.progres)}
        >
          <div className="h-full rounded-full bg-ungu transition-all duration-500" style={{ width: `${rapat.progres}%` }} />
        </div>
      )}
      {rapat.pesan && (
        <p className={`text-ket ${gagal ? 'font-semibold text-merah' : 'text-ungu-tua'}`} role={gagal ? 'alert' : undefined}>
          {rapat.pesan}
        </p>
      )}
    </div>
  )
}
