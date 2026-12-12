import { LABEL_STATUS } from '../api.js'

const WARNA = {
  menunggu: 'bg-slate-100 text-slate-700',
  transkripsi: 'bg-blue-100 text-blue-800',
  menyusun_notulen: 'bg-indigo-100 text-indigo-800',
  selesai: 'bg-green-100 text-green-800',
  gagal: 'bg-red-100 text-red-800',
}

export function LencanaStatus({ status }) {
  return (
    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${WARNA[status] || WARNA.menunggu}`}>
      {LABEL_STATUS[status] || status}
    </span>
  )
}

// Urutan tahap: menunggu → transkripsi → menyusun notulen → selesai/gagal
const TAHAP = ['menunggu', 'transkripsi', 'menyusun_notulen', 'selesai']

export function ProgresRapat({ rapat }) {
  const sedangJalan = rapat.status === 'transkripsi' || rapat.status === 'menyusun_notulen'
  const idx = TAHAP.indexOf(rapat.status)
  return (
    <div className="space-y-2">
      <ol className="flex flex-wrap items-center gap-2 text-xs">
        {TAHAP.map((t, i) => (
          <li
            key={t}
            className={`rounded px-2 py-1 ${
              rapat.status === 'gagal'
                ? 'bg-slate-100 text-slate-400'
                : i < idx
                  ? 'bg-green-50 text-green-700'
                  : i === idx
                    ? 'bg-blue-600 text-white'
                    : 'bg-slate-100 text-slate-500'
            }`}
          >
            {LABEL_STATUS[t]}
          </li>
        ))}
        {rapat.status === 'gagal' && <li className="rounded bg-red-600 px-2 py-1 text-white">Gagal</li>}
      </ol>
      {sedangJalan && (
        <div className="h-2 w-full overflow-hidden rounded bg-slate-200">
          <div className="h-full bg-blue-600 transition-all" style={{ width: `${rapat.progres}%` }} />
        </div>
      )}
      {rapat.pesan && (
        <p className={`text-sm ${rapat.status === 'gagal' ? 'text-red-700' : 'text-slate-600'}`}>{rapat.pesan}</p>
      )}
    </div>
  )
}
