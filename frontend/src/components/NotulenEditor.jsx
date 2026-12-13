import { Check, LoaderCircle, Pencil, Plus, TriangleAlert, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { api, BAGIAN, formatMenit, parseMenit } from '../api.js'
import { KELAS_INPUT, KELAS_LABEL } from '../ui.js'
import { JudulBagian } from './BagianNotulen.jsx'
import { Tombol } from './Dasar.jsx'
import { PoinTampil } from './PoinUI.jsx'

const KOLOM = ['id', 'isi', 'kutipan', 'detik', 'penanggung_jawab', 'tenggat']

// Bentuk yang diterima PUT /notulen
function keBentukEdit(isi) {
  const hasil = { ringkasan: isi.ringkasan }
  for (const { kunci } of BAGIAN) {
    hasil[kunci] = (isi[kunci] || []).map((p) => Object.fromEntries(KOLOM.map((k) => [k, p[k] ?? (k === 'detik' ? 0 : '')])))
  }
  return hasil
}

function FormPoin({ awal, jenisAwal, posisiAudio, onSimpan, onBatal }) {
  const [jenis, setJenis] = useState(jenisAwal)
  const [isi, setIsi] = useState(awal.isi || '')
  const [pj, setPj] = useState(awal.penanggung_jawab || '')
  const [tenggat, setTenggat] = useState(awal.tenggat || '')
  const [kutipan, setKutipan] = useState(awal.kutipan || '')
  const [menit, setMenit] = useState(formatMenit(awal.detik || 0))
  const [error, setError] = useState('')

  function simpan(e) {
    e.preventDefault()
    const detik = parseMenit(menit)
    if (!isi.trim()) return setError('Isi poin wajib diisi.')
    if (detik === null) return setError('Format menit tidak valid. Contoh: 1:16 atau 1:02:03.')
    onSimpan(jenis, { ...awal, isi, penanggung_jawab: pj, tenggat, kutipan, detik })
  }

  return (
    <form onSubmit={simpan} className="space-y-3 rounded-xl border border-ungu/30 bg-lavender/60 p-3.5 sm:p-4">
      <div className="grid gap-3 sm:grid-cols-[1fr_11rem]">
        <label className={KELAS_LABEL}>
          Isi poin (bahasa Indonesia)
          <textarea autoFocus rows={2} value={isi} onChange={(e) => setIsi(e.target.value)} className={KELAS_INPUT} />
        </label>
        <label className={KELAS_LABEL}>
          Jenis
          <select value={jenis} onChange={(e) => setJenis(e.target.value)} className={KELAS_INPUT}>
            {BAGIAN.map((b) => (
              <option key={b.kunci} value={b.kunci}>
                {b.judul}
              </option>
            ))}
          </select>
        </label>
      </div>
      {jenis === 'tugas' && (
        <div className="grid gap-3 sm:grid-cols-2">
          <label className={KELAS_LABEL}>
            Penanggung jawab
            <input value={pj} onChange={(e) => setPj(e.target.value)} className={KELAS_INPUT} />
          </label>
          <label className={KELAS_LABEL}>
            Tenggat
            <input value={tenggat} onChange={(e) => setTenggat(e.target.value)} className={KELAS_INPUT} />
          </label>
        </div>
      )}
      <div className="grid gap-3 sm:grid-cols-[1fr_11rem]">
        <label className={KELAS_LABEL}>
          Kutipan dari transkrip (bahasa asli, opsional)
          <textarea rows={3} value={kutipan} onChange={(e) => setKutipan(e.target.value)} className={KELAS_INPUT} />
        </label>
        <div>
          <label className={KELAS_LABEL}>
            Menit rekaman
            <input value={menit} onChange={(e) => setMenit(e.target.value)} className={`${KELAS_INPUT} font-mono`} />
          </label>
          <button
            type="button"
            onClick={() => setMenit(formatMenit(posisiAudio()))}
            className="mt-1.5 text-ket font-semibold text-ungu underline-offset-2 hover:underline"
          >
            Pakai posisi audio saat ini
          </button>
        </div>
      </div>
      {error && (
        <p role="alert" className="flex items-center gap-1.5 text-ket font-semibold text-merah">
          <TriangleAlert aria-hidden className="size-4" />
          {error}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Tombol type="submit" ukuran="sm" ikon={Check}>
          Simpan
        </Tombol>
        <Tombol varian="sekunder" ukuran="sm" onClick={onBatal}>
          Batal
        </Tombol>
      </div>
    </form>
  )
}

function StatusSimpan({ status }) {
  if (!status) return null
  const gagal = status.startsWith('Gagal')
  const sedang = status === 'Menyimpan...'
  const Ikon = gagal ? TriangleAlert : sedang ? LoaderCircle : Check
  return (
    <p
      role={gagal ? 'alert' : 'status'}
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-ket font-semibold ${
        gagal ? 'bg-merah-latar text-merah' : sedang ? 'bg-lavender text-ungu-tua' : 'bg-hijau/10 text-hijau'
      }`}
    >
      <Ikon aria-hidden className={`size-3.5 ${sedang ? 'motion-safe:animate-spin' : ''}`} />
      {status}
    </p>
  )
}

// Editor draf notulen: setiap perubahan langsung disimpan ke server lalu bukti diverifikasi ulang.
export default function NotulenEditor({ rapatId, isi, onBerubah, onLompat, posisiAudio }) {
  // sunting = { kunci: bagian asal, id: id poin (null = poin baru) } | { ringkasan: true }
  const [sunting, setSunting] = useState(null)
  const [ringkasan, setRingkasan] = useState('')
  const [status, setStatus] = useState('')

  async function simpanIsi(isiBaru) {
    setStatus('Menyimpan...')
    try {
      onBerubah(await api.simpanNotulen(rapatId, keBentukEdit(isiBaru)))
      setSunting(null)
      setStatus('Tersimpan')
    } catch (e) {
      setStatus(`Gagal menyimpan: ${e.message}`)
    }
  }

  function simpanPoin(kunciAsal, idAsal, kunciBaru, poin) {
    const baru = { ...isi }
    for (const { kunci } of BAGIAN) baru[kunci] = [...(isi[kunci] || [])]
    const idx = idAsal ? baru[kunciAsal].findIndex((p) => p.id === idAsal) : -1
    if (idx >= 0) baru[kunciAsal].splice(idx, 1)
    if (idx >= 0 && kunciBaru === kunciAsal) baru[kunciBaru].splice(idx, 0, poin)
    else baru[kunciBaru].push(poin)
    simpanIsi(baru)
  }

  function hapusPoin(kunci, id) {
    if (!confirm('Hapus poin ini dari notulen?')) return
    simpanIsi({ ...isi, [kunci]: isi[kunci].filter((p) => p.id !== id) })
  }

  return (
    <div className="space-y-7">
      <StatusSimpan status={status} />
      <section className="rounded-xl bg-lavender/60 p-4">
        <JudulBagian
          kunci="ringkasan"
          judul="Ringkasan"
          aksi={
            !sunting && (
              <Tombol
                varian="hantu"
                ukuran="xs"
                ikon={Pencil}
                onClick={() => {
                  setRingkasan(isi.ringkasan)
                  setSunting({ ringkasan: true })
                }}
              >
                Edit
              </Tombol>
            )
          }
        />
        {sunting?.ringkasan ? (
          <div className="space-y-2">
            <textarea
              autoFocus
              rows={5}
              value={ringkasan}
              onChange={(e) => setRingkasan(e.target.value)}
              aria-label="Ringkasan"
              className={KELAS_INPUT}
            />
            <div className="flex flex-wrap gap-2">
              <Tombol ukuran="sm" ikon={Check} onClick={() => simpanIsi({ ...isi, ringkasan })}>
                Simpan
              </Tombol>
              <Tombol varian="sekunder" ukuran="sm" onClick={() => setSunting(null)}>
                Batal
              </Tombol>
            </div>
          </div>
        ) : (
          <p className="text-isi leading-relaxed whitespace-pre-line text-ungu-gelap">{isi.ringkasan}</p>
        )}
      </section>

      {BAGIAN.map(({ kunci, judul, satuan }) => (
        <section key={kunci}>
          <JudulBagian kunci={kunci} judul={judul} jumlah={isi[kunci]?.length || 0} />
          <ul className="space-y-3">
            {(isi[kunci] || []).map((p) => (
              <li key={p.id}>
                {sunting?.id === p.id ? (
                  <FormPoin
                    awal={p}
                    jenisAwal={kunci}
                    posisiAudio={posisiAudio}
                    onSimpan={(kunciBaru, poin) => simpanPoin(kunci, p.id, kunciBaru, poin)}
                    onBatal={() => setSunting(null)}
                  />
                ) : (
                  <PoinTampil
                    poin={p}
                    jenis={kunci}
                    onLompat={onLompat}
                    aksi={
                      !sunting && (
                        <>
                          <Tombol varian="hantu" ukuran="xs" ikon={Pencil} onClick={() => setSunting({ kunci, id: p.id })}>
                            Edit
                          </Tombol>
                          <Tombol varian="hantu-bahaya" ukuran="xs" ikon={Trash2} onClick={() => hapusPoin(kunci, p.id)}>
                            Hapus
                          </Tombol>
                        </>
                      )
                    }
                  />
                )}
              </li>
            ))}
          </ul>
          {sunting?.kunci === kunci && sunting.id === null ? (
            <div className="mt-3">
              <FormPoin
                awal={{ detik: posisiAudio() }}
                jenisAwal={kunci}
                posisiAudio={posisiAudio}
                onSimpan={(kunciBaru, poin) => simpanPoin(kunci, null, kunciBaru, poin)}
                onBatal={() => setSunting(null)}
              />
            </div>
          ) : (
            !sunting && (
              <button
                type="button"
                onClick={() => setSunting({ kunci, id: null })}
                className="mt-3 inline-flex w-full items-center justify-center gap-1.5 rounded-xl border-2 border-dashed border-lavender-garis px-3 py-2.5 text-ket font-semibold text-ungu hover:border-ungu hover:bg-lavender/50"
              >
                <Plus aria-hidden className="size-4" />
                Tambah {satuan}
              </button>
            )
          )}
        </section>
      ))}
    </div>
  )
}
