import { BAGIAN } from '../api.js'
import { JudulBagian, Kosong } from './BagianNotulen.jsx'
import { PoinTampil } from './PoinUI.jsx'

// Notulen baca-saja (setelah disetujui)
export default function NotulenView({ isi, onLompat }) {
  return (
    <div className="space-y-7">
      <section className="rounded-xl bg-lavender/60 p-4">
        <JudulBagian kunci="ringkasan" judul="Ringkasan" />
        <p className="text-isi leading-relaxed whitespace-pre-line text-ungu-gelap">{isi.ringkasan}</p>
      </section>
      {BAGIAN.map(({ kunci, judul }) => (
        <section key={kunci}>
          <JudulBagian kunci={kunci} judul={judul} jumlah={isi[kunci]?.length || 0} />
          {isi[kunci]?.length ? (
            <ul className="space-y-3">
              {isi[kunci].map((p) => (
                <li key={p.id}>
                  <PoinTampil poin={p} jenis={kunci} onLompat={onLompat} />
                </li>
              ))}
            </ul>
          ) : (
            <Kosong />
          )}
        </section>
      ))}
    </div>
  )
}
