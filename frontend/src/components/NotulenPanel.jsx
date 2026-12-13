import { api, formatDurasi, formatWaktu } from '../api.js'
import { useWaktuKoreksi } from '../hooks/useWaktuKoreksi.js'
import NotulenEditor from './NotulenEditor.jsx'
import NotulenView from './NotulenView.jsx'

function StatistikKoreksi({ s }) {
  if (!s) return null
  return (
    <p className="text-xs text-slate-600">
      Dari {s.poin_sistem} poin sistem: {s.dipertahankan_tanpa_ubah} dipertahankan, {s.diedit} diedit, {s.dihapus}{' '}
      dihapus · {s.ditambah_notulis} ditambah notulis{s.ringkasan_diedit ? ' · ringkasan diedit' : ''}
    </p>
  )
}

// Pemakaian LLM dan penggabungan poin ganda (rapat panjang yang dipecah per bagian)
function InfoProses({ meta }) {
  if (!meta) return null
  const pakai = meta.penggunaan_llm || {}
  const bagian = []
  if (meta.jumlah_bagian > 1) bagian.push(`transkrip dipecah ${meta.jumlah_bagian} bagian`)
  if (meta.poin_digabung?.jumlah_digabung > 0) bagian.push(`${meta.poin_digabung.jumlah_digabung} poin ganda digabung`)
  if (pakai.permintaan)
    bagian.push(`${pakai.permintaan} permintaan LLM, ${(pakai.token_total || 0).toLocaleString('id-ID')} token`)
  return bagian.length ? <p className="text-xs text-slate-400">{bagian.join(' · ')}</p> : null
}

// Panel notulen: editor saat draf, tampilan + ekspor setelah disetujui.
export default function NotulenPanel({ rapat, notulen, onBerubah, onLompat, audioRef, onSusunUlang }) {
  const draf = notulen.status === 'draf'
  const { ambilSisa } = useWaktuKoreksi(rapat.id, draf, audioRef)
  const jumlah = notulen.isi.meta?.jumlah_status || {}

  async function setujui() {
    const sisa = jumlah.perlu_diperiksa || 0
    const pesan =
      sisa > 0
        ? `Masih ada ${sisa} poin berlabel "perlu diperiksa". Tetap setujui notulen ini?`
        : 'Setujui notulen ini? Setelah disetujui, notulen bisa diekspor ke DOCX/PDF.'
    if (!confirm(pesan)) return
    try {
      onBerubah(await api.setujui(rapat.id, ambilSisa()))
    } catch (e) {
      alert(e.message)
    }
  }

  async function editLagi() {
    try {
      onBerubah(await api.bukaKembali(rapat.id))
    } catch (e) {
      alert(e.message)
    }
  }

  const posisiAudio = () => audioRef.current?.currentTime || 0

  return (
    <section className="rounded-lg border border-slate-200 bg-white p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold">Notulen</h2>
          <p className="text-xs text-slate-500">
            {jumlah.terbukti ?? 0} terbukti · {jumlah.perlu_diperiksa ?? 0} perlu diperiksa · {notulen.model_llm}
          </p>
          <InfoProses meta={notulen.isi.meta} />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {draf ? (
            <>
              <button onClick={onSusunUlang} className="rounded border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-50">
                Susun ulang
              </button>
              <button onClick={setujui} className="rounded bg-green-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-green-700">
                Setujui
              </button>
            </>
          ) : (
            <>
              <a href={api.eksporUrl(rapat.id, 'docx')} className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700">
                Unduh DOCX
              </a>
              <a href={api.eksporUrl(rapat.id, 'pdf')} className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700">
                Unduh PDF
              </a>
              <button onClick={editLagi} className="rounded border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-50">
                Edit lagi
              </button>
            </>
          )}
        </div>
      </div>

      {draf ? (
        <p className="mb-4 rounded bg-blue-50 px-3 py-2 text-xs text-blue-900">
          Periksa setiap poin, terutama yang berlabel <b>perlu diperiksa</b>. Klik ▶ menit untuk mendengar bagian
          rekamannya. Edit, hapus, atau tambah poin, lalu tekan <b>Setujui</b>.
        </p>
      ) : (
        <div className="mb-4 space-y-1 rounded bg-green-50 px-3 py-2 text-sm text-green-900">
          <p>
            <b>Disetujui</b> pada {formatWaktu(notulen.disetujui_pada)}. Waktu koreksi aktif:{' '}
            <b>{formatDurasi(notulen.durasi_aktif_detik)}</b> (sejak pertama dibuka:{' '}
            {formatDurasi(notulen.durasi_total_detik)}).
          </p>
          <StatistikKoreksi s={notulen.statistik_koreksi} />
        </div>
      )}

      {draf ? (
        <NotulenEditor
          rapatId={rapat.id}
          isi={notulen.isi}
          onBerubah={onBerubah}
          onLompat={onLompat}
          posisiAudio={posisiAudio}
        />
      ) : (
        <NotulenView isi={notulen.isi} onLompat={onLompat} />
      )}
    </section>
  )
}
