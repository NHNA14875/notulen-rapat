import { CalendarClock, ChevronRight, CircleCheck, Layers, Play, TriangleAlert, UserRound } from 'lucide-react'
import { formatMenit } from '../api.js'
import { Lencana } from './Dasar.jsx'

export function LabelBukti({ status }) {
  return status === 'terbukti' ? (
    <Lencana nada="hijau" ikon={CircleCheck}>
      terbukti
    </Lencana>
  ) : (
    <Lencana nada="merah" ikon={TriangleAlert}>
      perlu diperiksa
    </Lencana>
  )
}

// Chip menit ▶ : putar rekaman dari detik itu (transkrip ikut bergulir)
export function TombolMenit({ detik, onLompat }) {
  const menit = formatMenit(detik)
  return (
    <button
      type="button"
      onClick={() => onLompat(detik)}
      aria-label={`Putar menit ${menit}`}
      title="Putar rekaman dari menit ini"
      className="inline-flex items-center gap-1 rounded-full bg-ungu/10 px-2 py-0.5 align-middle font-mono text-ket font-semibold whitespace-nowrap text-ungu not-italic hover:bg-ungu hover:text-white"
    >
      <Play aria-hidden className="size-3 fill-current" />
      {menit}
    </button>
  )
}

// Tampilan satu poin notulen. `aksi` = tombol tambahan (Edit/Hapus).
export function PoinTampil({ poin, jenis, onLompat, aksi }) {
  const terbukti = poin.status === 'terbukti'
  return (
    <article
      data-status={poin.status}
      className={`flex gap-3 rounded-xl border p-3.5 sm:p-4 ${
        terbukti ? 'border-lavender-garis bg-white' : 'border-merah/35 bg-merah-latar/40'
      }`}
    >
      {terbukti ? (
        <CircleCheck aria-hidden className="mt-0.5 size-5 shrink-0 text-hijau" />
      ) : (
        <TriangleAlert aria-hidden className="mt-0.5 size-5 shrink-0 text-merah" />
      )}
      <div className="min-w-0 flex-1 space-y-2">
        <div className="flex flex-wrap items-start gap-x-3 gap-y-1.5">
          <p className="min-w-0 flex-1 basis-56 text-isi font-semibold break-words">{poin.isi}</p>
          <div className="flex flex-wrap items-center gap-1.5">
            {poin.sumber === 'notulis' && <Lencana nada="kuning-lembut">ditambah notulis</Lencana>}
            {poin.diedit && <Lencana nada="kuning-lembut">diedit</Lencana>}
            <LabelBukti status={poin.status} />
          </div>
        </div>
        {jenis === 'tugas' && (
          <dl className="flex flex-wrap gap-x-4 gap-y-1 text-ket text-ungu-tua">
            {/* Teks mengalir (inline) agar nilai panjang membungkus rapi di bawah labelnya */}
            <div className="min-w-0 break-words">
              <UserRound aria-hidden className="mr-1.5 inline size-4 align-[-3px] text-ungu" />
              <dt className="inline">Penanggung jawab:</dt>{' '}
              <dd className="inline font-semibold text-ungu-gelap">{poin.penanggung_jawab || '-'}</dd>
            </div>
            <div className="min-w-0 break-words">
              <CalendarClock aria-hidden className="mr-1.5 inline size-4 align-[-3px] text-ungu" />
              <dt className="inline">Tenggat:</dt>{' '}
              <dd className="inline font-semibold text-ungu-gelap">{poin.tenggat || '-'}</dd>
            </div>
          </dl>
        )}
        {poin.kutipan ? (
          <blockquote className="border-l-[3px] border-ungu pl-3 text-ket text-ungu-tua italic">
            <span className="break-words">“{poin.kutipan}”</span> <TombolMenit detik={poin.detik} onLompat={onLompat} />
          </blockquote>
        ) : null}
        {!terbukti && poin.alasan && (
          <p className="text-ket font-medium text-merah">
            {poin.alasan}{' '}
            {poin.saran_detik != null && <TombolMenit detik={poin.saran_detik} onLompat={onLompat} />}
          </p>
        )}
        <DigabungDari daftar={poin.digabung_dari} onLompat={onLompat} />
        {aksi && <div className="flex flex-wrap gap-1 pt-0.5">{aksi}</div>}
      </div>
    </article>
  )
}

const NAMA_KATEGORI = { keputusan: 'keputusan', tugas: 'tugas', poin_penting: 'poin penting' }

// Poin bermakna sama dari bagian transkrip lain yang digabung ke poin ini (rapat panjang).
// Tidak dibuang diam-diam: notulis tetap bisa membuka dan mendengar setiap penyebutannya.
function DigabungDari({ daftar, onLompat }) {
  if (!daftar?.length) return null
  return (
    <details className="group text-ket text-ungu-tua">
      <summary className="inline-flex cursor-pointer list-none items-center gap-1.5 rounded-full bg-lavender px-2.5 py-1 font-semibold select-none hover:bg-lavender-garis/60 [&::-webkit-details-marker]:hidden">
        <ChevronRight aria-hidden className="size-3.5 transition-transform group-open:rotate-90" />
        <Layers aria-hidden className="size-3.5 text-ungu" />
        Juga disebut di {daftar.map((d) => formatMenit(d.detik)).join(', ')} · {daftar.length} poin serupa digabung
      </summary>
      <ul className="mt-2 space-y-2 border-l-2 border-lavender-garis pl-3">
        {daftar.map((d, i) => (
          <li key={i} className="space-y-1">
            <p className="text-ungu-gelap">
              <span className="text-ungu-tua">[{NAMA_KATEGORI[d.kategori] || d.kategori}]</span> {d.isi}{' '}
              {d.status && d.status !== 'terbukti' && <span className="font-semibold text-merah">(perlu diperiksa)</span>}
            </p>
            {d.kutipan && (
              <p className="break-words italic">
                “{d.kutipan}” <TombolMenit detik={d.detik} onLompat={onLompat} />
              </p>
            )}
          </li>
        ))}
      </ul>
    </details>
  )
}
