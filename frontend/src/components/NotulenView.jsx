import { BAGIAN } from '../api.js'
import { PoinTampil } from './PoinUI.jsx'

// Notulen baca-saja (setelah disetujui)
export default function NotulenView({ isi, onLompat }) {
  return (
    <div className="space-y-5">
      <section>
        <h3 className="mb-1 font-semibold">Ringkasan</h3>
        <p className="text-sm leading-relaxed whitespace-pre-line text-slate-700">{isi.ringkasan}</p>
      </section>
      {BAGIAN.map(({ kunci, judul }) => (
        <section key={kunci}>
          <h3 className="font-semibold">
            {judul} <span className="text-sm font-normal text-slate-500">({isi[kunci]?.length || 0})</span>
          </h3>
          {isi[kunci]?.length ? (
            <ul className="divide-y divide-slate-100">
              {isi[kunci].map((p) => (
                <li key={p.id} className="py-3">
                  <PoinTampil poin={p} jenis={kunci} onLompat={onLompat} />
                </li>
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
