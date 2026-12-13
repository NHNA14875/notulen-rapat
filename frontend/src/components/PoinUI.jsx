import { formatMenit } from '../api.js'

export function LabelBukti({ status }) {
  return status === 'terbukti' ? (
    <span className="rounded-full bg-green-100 px-2 py-0.5 text-xs font-medium whitespace-nowrap text-green-800">
      terbukti
    </span>
  ) : (
    <span className="rounded-full bg-red-100 px-2 py-0.5 text-xs font-medium whitespace-nowrap text-red-800">
      perlu diperiksa
    </span>
  )
}

export function TombolMenit({ detik, onLompat }) {
  return (
    <button
      type="button"
      onClick={() => onLompat(detik)}
      className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs whitespace-nowrap text-blue-700 not-italic hover:bg-blue-100"
      title="Putar rekaman dari menit ini"
    >
      ▶ {formatMenit(detik)}
    </button>
  )
}

function Chip({ children }) {
  return <span className="rounded bg-amber-50 px-1.5 py-0.5 text-xs text-amber-800">{children}</span>
}

// Tampilan satu poin notulen. `aksi` = tombol tambahan (Edit/Hapus) di kanan.
export function PoinTampil({ poin, jenis, onLompat, aksi }) {
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-start gap-2">
        <p className="min-w-0 flex-1 font-medium break-words">{poin.isi}</p>
        <div className="flex items-center gap-1">
          {poin.sumber === 'notulis' && <Chip>ditambah notulis</Chip>}
          {poin.diedit && <Chip>diedit</Chip>}
          <LabelBukti status={poin.status} />
        </div>
      </div>
      {jenis === 'tugas' && (
        <p className="text-sm text-slate-600">
          Penanggung jawab: <b>{poin.penanggung_jawab || '-'}</b> · Tenggat: <b>{poin.tenggat || '-'}</b>
        </p>
      )}
      {poin.kutipan ? (
        <blockquote className="border-l-4 border-slate-200 pl-3 text-sm text-slate-600 italic">
          <span className="break-words">“{poin.kutipan}”</span> <TombolMenit detik={poin.detik} onLompat={onLompat} />
        </blockquote>
      ) : null}
      {poin.status !== 'terbukti' && poin.alasan && (
        <p className="text-xs text-red-700">
          {poin.alasan}{' '}
          {poin.saran_detik != null && <TombolMenit detik={poin.saran_detik} onLompat={onLompat} />}
        </p>
      )}
      <DigabungDari daftar={poin.digabung_dari} onLompat={onLompat} />
      {aksi && <div className="flex gap-3 pt-1 text-xs">{aksi}</div>}
    </div>
  )
}

const NAMA_KATEGORI = { keputusan: 'keputusan', tugas: 'tugas', poin_penting: 'poin penting' }

// Poin bermakna sama dari bagian transkrip lain yang digabung ke poin ini (rapat panjang).
// Tidak dibuang diam-diam: notulis tetap bisa membuka dan mendengar setiap penyebutannya.
function DigabungDari({ daftar, onLompat }) {
  if (!daftar?.length) return null
  return (
    <details className="text-xs text-slate-600">
      <summary className="cursor-pointer select-none hover:text-slate-900">
        Juga disebut di {daftar.map((d) => formatMenit(d.detik)).join(', ')} · {daftar.length} poin serupa digabung
      </summary>
      <ul className="mt-1 space-y-1.5 border-l-2 border-slate-200 pl-3">
        {daftar.map((d, i) => (
          <li key={i} className="space-y-0.5">
            <p>
              <span className="text-slate-400">[{NAMA_KATEGORI[d.kategori] || d.kategori}]</span> {d.isi}{' '}
              {d.status && d.status !== 'terbukti' && <span className="text-red-700">(perlu diperiksa)</span>}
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
