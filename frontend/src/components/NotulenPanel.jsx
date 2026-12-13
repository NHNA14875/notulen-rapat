import { Check, CircleCheck, Download, Pencil, RefreshCw, TriangleAlert } from 'lucide-react'
import { api, formatDurasi } from '../api.js'
import { useWaktuKoreksi } from '../hooks/useWaktuKoreksi.js'
import { kelasTombol, useToast } from '../ui.js'
import { formatWaktu } from '../waktu.js'
import { Kartu, KotakPesan, Lencana, Tombol } from './Dasar.jsx'
import NotulenEditor from './NotulenEditor.jsx'
import NotulenView from './NotulenView.jsx'

function StatistikKoreksi({ s }) {
  if (!s) return null
  return (
    <p className="text-ket text-ungu-tua">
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
  return bagian.length ? (
    <p data-info-proses className="text-[12px] text-ungu-tua">
      {bagian.join(' · ')}
    </p>
  ) : null
}

// Panel notulen: editor saat draf, tampilan + ekspor setelah disetujui.
export default function NotulenPanel({ rapat, notulen, onBerubah, onLompat, audioRef, onSusunUlang }) {
  const draf = notulen.status === 'draf'
  const { ambilSisa } = useWaktuKoreksi(rapat.id, draf, audioRef)
  const jumlah = notulen.isi.meta?.jumlah_status || {}
  const toast = useToast()

  async function setujui() {
    const sisa = jumlah.perlu_diperiksa || 0
    const pesan =
      sisa > 0
        ? `Masih ada ${sisa} poin berlabel "perlu diperiksa". Tetap setujui notulen ini?`
        : 'Setujui notulen ini? Setelah disetujui, notulen bisa diekspor ke DOCX/PDF.'
    if (!confirm(pesan)) return
    try {
      onBerubah(await api.setujui(rapat.id, ambilSisa()))
      toast.sukses('Notulen disetujui. Sekarang bisa diunduh sebagai DOCX atau PDF.')
    } catch (e) {
      toast.galat(e.message)
    }
  }

  async function editLagi() {
    try {
      onBerubah(await api.bukaKembali(rapat.id))
    } catch (e) {
      toast.galat(e.message)
    }
  }

  const posisiAudio = () => audioRef.current?.currentTime || 0

  return (
    <Kartu className="p-4 sm:p-5">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 space-y-1.5">
          <h2 className="text-subjudul">Notulen</h2>
          <div className="flex flex-wrap items-center gap-1.5">
            <Lencana nada="hijau" ikon={CircleCheck}>
              {jumlah.terbukti ?? 0} terbukti
            </Lencana>
            <Lencana nada="merah" ikon={TriangleAlert}>
              {jumlah.perlu_diperiksa ?? 0} perlu diperiksa
            </Lencana>
            {notulen.model_llm && <span className="text-[12px] break-all text-ungu-tua">{notulen.model_llm}</span>}
          </div>
          <InfoProses meta={notulen.isi.meta} />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {draf ? (
            <>
              <Tombol varian="sekunder" ukuran="sm" ikon={RefreshCw} onClick={onSusunUlang}>
                Susun ulang
              </Tombol>
              <Tombol varian="aksen" ukuran="md" ikon={Check} onClick={setujui} className="px-5">
                Setujui
              </Tombol>
            </>
          ) : (
            <>
              <a href={api.eksporUrl(rapat.id, 'docx')} className={kelasTombol('utama', 'sm')}>
                <Download aria-hidden />
                Unduh DOCX
              </a>
              <a href={api.eksporUrl(rapat.id, 'pdf')} className={kelasTombol('utama', 'sm')}>
                <Download aria-hidden />
                Unduh PDF
              </a>
              <Tombol varian="sekunder" ukuran="sm" ikon={Pencil} onClick={editLagi}>
                Edit lagi
              </Tombol>
            </>
          )}
        </div>
      </div>

      {draf ? (
        <KotakPesan nada="info" className="mb-5">
          <p>
            Periksa setiap poin, terutama yang berlabel <b>perlu diperiksa</b>. Klik ▶ menit untuk mendengar bagian
            rekamannya. Edit, hapus, atau tambah poin, lalu tekan <b>Setujui</b>.
          </p>
        </KotakPesan>
      ) : (
        <KotakPesan nada="sukses" className="mb-5">
          <p className="text-isi">
            <b>Disetujui</b> pada {formatWaktu(notulen.disetujui_pada)}. Waktu koreksi aktif:{' '}
            <b>{formatDurasi(notulen.durasi_aktif_detik)}</b> (sejak pertama dibuka:{' '}
            {formatDurasi(notulen.durasi_total_detik)}).
          </p>
          <StatistikKoreksi s={notulen.statistik_koreksi} />
        </KotakPesan>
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
    </Kartu>
  )
}
