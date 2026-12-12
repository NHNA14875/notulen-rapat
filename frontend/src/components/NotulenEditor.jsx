import { useState } from 'react'
import { api, BAGIAN, formatMenit, parseMenit } from '../api.js'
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

  const kelasInput = 'mt-1 w-full rounded border border-slate-300 px-2 py-1.5 text-sm'
  return (
    <form onSubmit={simpan} className="space-y-2 rounded-lg border border-blue-200 bg-blue-50/50 p-3">
      <div className="grid gap-2 sm:grid-cols-[1fr_auto]">
        <label className="block text-xs font-medium text-slate-600">
          Isi poin (bahasa Indonesia)
          <textarea autoFocus rows={2} value={isi} onChange={(e) => setIsi(e.target.value)} className={kelasInput} />
        </label>
        <label className="block text-xs font-medium text-slate-600">
          Jenis
          <select value={jenis} onChange={(e) => setJenis(e.target.value)} className={kelasInput}>
            {BAGIAN.map((b) => (
              <option key={b.kunci} value={b.kunci}>
                {b.judul}
              </option>
            ))}
          </select>
        </label>
      </div>
      {jenis === 'tugas' && (
        <div className="grid gap-2 sm:grid-cols-2">
          <label className="block text-xs font-medium text-slate-600">
            Penanggung jawab
            <input value={pj} onChange={(e) => setPj(e.target.value)} className={kelasInput} />
          </label>
          <label className="block text-xs font-medium text-slate-600">
            Tenggat
            <input value={tenggat} onChange={(e) => setTenggat(e.target.value)} className={kelasInput} />
          </label>
        </div>
      )}
      <div className="grid gap-2 sm:grid-cols-[1fr_auto]">
        <label className="block text-xs font-medium text-slate-600">
          Kutipan dari transkrip (bahasa asli, opsional)
          <textarea rows={2} value={kutipan} onChange={(e) => setKutipan(e.target.value)} className={kelasInput} />
        </label>
        <div className="text-xs font-medium text-slate-600">
          Menit rekaman
          <input value={menit} onChange={(e) => setMenit(e.target.value)} className={`${kelasInput} w-28 font-mono`} />
          <button
            type="button"
            onClick={() => setMenit(formatMenit(posisiAudio()))}
            className="mt-1 block text-xs font-normal text-blue-700 hover:underline"
          >
            Pakai posisi audio saat ini
          </button>
        </div>
      </div>
      {error && <p className="text-xs text-red-700">{error}</p>}
      <div className="flex gap-2">
        <button className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700">Simpan</button>
        <button type="button" onClick={onBatal} className="rounded border border-slate-300 px-3 py-1.5 text-sm hover:bg-white">
          Batal
        </button>
      </div>
    </form>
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
    <div className="space-y-5">
      {status && <p className={`text-xs ${status.startsWith('Gagal') ? 'text-red-700' : 'text-slate-500'}`}>{status}</p>}
      <section>
        <div className="mb-1 flex items-center gap-3">
          <h3 className="font-semibold">Ringkasan</h3>
          {!sunting && (
            <button
              onClick={() => {
                setRingkasan(isi.ringkasan)
                setSunting({ ringkasan: true })
              }}
              className="text-xs text-blue-700 hover:underline"
            >
              Edit
            </button>
          )}
        </div>
        {sunting?.ringkasan ? (
          <div className="space-y-2">
            <textarea
              autoFocus
              rows={5}
              value={ringkasan}
              onChange={(e) => setRingkasan(e.target.value)}
              className="w-full rounded border border-slate-300 px-2 py-1.5 text-sm"
            />
            <div className="flex gap-2">
              <button
                onClick={() => simpanIsi({ ...isi, ringkasan })}
                className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700"
              >
                Simpan
              </button>
              <button onClick={() => setSunting(null)} className="rounded border border-slate-300 px-3 py-1.5 text-sm">
                Batal
              </button>
            </div>
          </div>
        ) : (
          <p className="text-sm leading-relaxed whitespace-pre-line text-slate-700">{isi.ringkasan}</p>
        )}
      </section>

      {BAGIAN.map(({ kunci, judul, satuan }) => (
        <section key={kunci}>
          <h3 className="font-semibold">
            {judul} <span className="text-sm font-normal text-slate-500">({isi[kunci]?.length || 0})</span>
          </h3>
          <ul className="divide-y divide-slate-100">
            {(isi[kunci] || []).map((p) => (
              <li key={p.id} className="py-3">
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
                          <button onClick={() => setSunting({ kunci, id: p.id })} className="text-blue-700 hover:underline">
                            Edit
                          </button>
                          <button onClick={() => hapusPoin(kunci, p.id)} className="text-red-700 hover:underline">
                            Hapus
                          </button>
                        </>
                      )
                    }
                  />
                )}
              </li>
            ))}
          </ul>
          {sunting?.kunci === kunci && sunting.id === null ? (
            <FormPoin
              awal={{ detik: posisiAudio() }}
              jenisAwal={kunci}
              posisiAudio={posisiAudio}
              onSimpan={(kunciBaru, poin) => simpanPoin(kunci, null, kunciBaru, poin)}
              onBatal={() => setSunting(null)}
            />
          ) : (
            !sunting && (
              <button onClick={() => setSunting({ kunci, id: null })} className="mt-1 text-sm text-blue-700 hover:underline">
                + Tambah {satuan}
              </button>
            )
          )}
        </section>
      ))}
    </div>
  )
}
