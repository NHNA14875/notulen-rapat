import { formatMenit } from '../api.js'

export const BAGIAN = [
  { kunci: 'keputusan', judul: 'Keputusan' },
  { kunci: 'tugas', judul: 'Tugas' },
  { kunci: 'poin_penting', judul: 'Poin penting' },
]

export function LabelBukti({ status }) {
  return status === 'terbukti' ? (
    <span className="rounded-full bg-green-100 px-2 py-0.5 text-xs font-medium text-green-800">terbukti</span>
  ) : (
    <span className="rounded-full bg-red-100 px-2 py-0.5 text-xs font-medium text-red-800">perlu diperiksa</span>
  )
}

export function TombolMenit({ detik, onLompat }) {
  return (
    <button
      type="button"
      onClick={() => onLompat(detik)}
      className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs text-blue-700 hover:bg-blue-100"
      title="Putar rekaman dari menit ini"
    >
      ▶ {formatMenit(detik)}
    </button>
  )
}

function Poin({ poin, jenis, onLompat }) {
  return (
    <li className="space-y-1 py-3">
      <div className="flex flex-wrap items-start gap-2">
        <p className="flex-1 font-medium">{poin.isi}</p>
        <LabelBukti status={poin.status} />
      </div>
      {jenis === 'tugas' && (
        <p className="text-sm text-slate-600">
          Penanggung jawab: <b>{poin.penanggung_jawab || '-'}</b> · Tenggat: <b>{poin.tenggat || '-'}</b>
        </p>
      )}
      <blockquote className="flex flex-wrap items-baseline gap-2 border-l-4 border-slate-200 pl-3 text-sm text-slate-600 italic">
        <span>“{poin.kutipan}”</span>
        <TombolMenit detik={poin.detik} onLompat={onLompat} />
      </blockquote>
      {poin.status !== 'terbukti' && poin.alasan && (
        <p className="text-xs text-red-700">
          {poin.alasan}
          {poin.saran_detik != null && (
            <>
              {' '}
              <TombolMenit detik={poin.saran_detik} onLompat={onLompat} />
            </>
          )}
        </p>
      )}
    </li>
  )
}

export default function NotulenView({ isi, onLompat }) {
  return (
    <div className="space-y-5">
      <section>
        <h3 className="mb-1 font-semibold">Ringkasan</h3>
        <p className="text-sm leading-relaxed text-slate-700">{isi.ringkasan}</p>
      </section>
      {BAGIAN.map(({ kunci, judul }) => (
        <section key={kunci}>
          <h3 className="font-semibold">
            {judul} <span className="text-sm font-normal text-slate-500">({isi[kunci]?.length || 0})</span>
          </h3>
          {isi[kunci]?.length ? (
            <ul className="divide-y divide-slate-100">
              {isi[kunci].map((p) => (
                <Poin key={p.id} poin={p} jenis={kunci} onLompat={onLompat} />
              ))}
            </ul>
          ) : (
            <p className="py-2 text-sm text-slate-500">Tidak ada.</p>
          )}
        </section>
      ))}
    </div>
  )
}
