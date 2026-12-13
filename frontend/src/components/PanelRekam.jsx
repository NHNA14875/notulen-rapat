import { Activity, CircleCheck, HardDrive, Mic, Pause, Play, ShieldCheck, Smartphone, Square, Trash2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { formatDurasiRekam, JEDA_SIMPAN_MS, PendeteksiSunyi } from '../rekaman.js'
import { KELAS_INPUT, KELAS_LABEL } from '../ui.js'
import { formatWaktu } from '../waktu.js'
import { KotakPesan, Lencana, Tombol } from './Dasar.jsx'

// ---------- Meter level suara dengan motif gelombang (batang ungu, batang kuning di tengah) ----------
const JUMLAH_BAR = 21
const BAR_KUNING = [9, 10, 11]
const LEBAR = 3.2
const CELAH = 2.6
const T = 40
const MIN = 0.1 // tinggi batang saat sunyi (fraksi dari T)
const W = JUMLAH_BAR * LEBAR + (JUMLAH_BAR - 1) * CELAH
const TENGAH = (JUMLAH_BAR - 1) / 2

// Batang tengah = level terbaru, makin ke tepi = makin lama (seperti riak). Diperbarui lewat DOM langsung
// di requestAnimationFrame, tanpa render ulang React. data-level dipakai uji otomatis.
export function MeterSuara({ bacaLevel, aktif, onSunyi, className = '' }) {
  const svgRef = useRef(null)
  useEffect(() => {
    const svg = svgRef.current
    const batang = [...svg.querySelectorAll('rect')]
    const riwayat = new Array(Math.ceil(JUMLAH_BAR / 2)).fill(0)
    const sunyi = new PendeteksiSunyi()
    let statusSunyi = false
    let terakhir = 0
    let id
    const gambar = (t) => {
      if (t - terakhir >= 70) {
        if (t - terakhir > 1000) sunyi.aturUlang() // tab baru terlihat lagi: jangan langsung dianggap sunyi
        terakhir = t
        const lv = aktif ? bacaLevel() : 0
        riwayat.unshift(lv)
        riwayat.length = Math.ceil(JUMLAH_BAR / 2)
        svg.dataset.level = lv.toFixed(2)
        batang.forEach((rect, i) => {
          const jarak = Math.abs(i - TENGAH)
          const v = riwayat[Math.round(jarak)] * (1 - (jarak / JUMLAH_BAR) * 0.8)
          const h = (MIN + (1 - MIN) * v) * T
          rect.setAttribute('height', h.toFixed(1))
          rect.setAttribute('y', ((T - h) / 2).toFixed(1))
        })
        if (aktif && onSunyi) {
          const s = sunyi.perbarui(lv, t)
          if (s !== statusSunyi) {
            statusSunyi = s
            onSunyi(s)
          }
        }
      }
      id = requestAnimationFrame(gambar)
    }
    id = requestAnimationFrame(gambar)
    return () => {
      cancelAnimationFrame(id)
      if (statusSunyi) onSunyi?.(false)
    }
  }, [aktif, bacaLevel, onSunyi])

  return (
    <svg
      ref={svgRef}
      viewBox={`0 0 ${W} ${T}`}
      role="img"
      aria-label={aktif ? 'Level suara mikrofon' : 'Level suara (tidak merekam)'}
      data-meter-suara=""
      data-level="0"
      className={className}
    >
      {Array.from({ length: JUMLAH_BAR }, (_, i) => (
        <rect
          key={i}
          x={i * (LEBAR + CELAH)}
          y={(T - MIN * T) / 2}
          width={LEBAR}
          height={MIN * T}
          rx={LEBAR / 2}
          className={BAR_KUNING.includes(i) ? 'fill-kuning' : 'fill-ungu'}
        />
      ))}
    </svg>
  )
}

// Browser memberi durasi Infinity untuk webm hasil MediaRecorder sampai berkas dibaca habis.
// Lompat ke ujung sekali agar durasi dihitung, lalu kembali ke awal.
function perbaikiDurasi(e) {
  const a = e.currentTarget
  if (Number.isFinite(a.duration)) return
  const balik = () => {
    a.removeEventListener('timeupdate', balik)
    a.currentTime = 0
  }
  a.addEventListener('timeupdate', balik)
  a.currentTime = 1e101
}

function ukuranBerkas(byte) {
  if (byte >= 1024 * 1024) return `${(byte / (1024 * 1024)).toLocaleString('id-ID', { maximumFractionDigits: 1 })} MB`
  return `${Math.max(1, Math.round(byte / 1024)).toLocaleString('id-ID')} KB`
}

const PESAN_LAYAR = {
  aktif: 'Layar dijaga tetap menyala selama merekam.',
  mati: 'Layar akan dijaga tetap menyala lagi saat tab ini terlihat.',
  tidak_didukung: 'Browser ini tidak bisa menahan layar tetap menyala. Atur layar agar tidak mati otomatis selama rapat.',
  ditolak: 'Browser menolak menahan layar tetap menyala. Atur layar agar tidak mati otomatis selama rapat.',
}

export default function PanelRekam({ p }) {
  const [izin, setIzin] = useState(false)
  const [sunyi, setSunyi] = useState(false)
  const { hentikanPratinjau } = p

  // Keluar dari mode rekam: tutup mikrofon pratinjau
  useEffect(() => () => hentikanPratinjau(), [hentikanPratinjau])

  if (p.masalah) {
    return (
      <KotakPesan nada="galat" role="alert" data-masalah-rekam={p.masalah.jenis}>
        <p className="font-semibold">Rekam langsung tidak tersedia di halaman ini</p>
        <p>{p.masalah.pesan}</p>
      </KotakPesan>
    )
  }

  const galat = p.galat && (
    <KotakPesan nada="galat" role="alert" data-galat-rekam="">
      <p>{p.galat}</p>
    </KotakPesan>
  )

  if (p.tahap === 'selesai' && p.hasil) {
    const h = p.hasil
    return (
      <div data-tahap-rekam="selesai" className="space-y-3 rounded-xl border border-hijau/40 bg-hijau/5 p-4">
        <p className="flex items-center gap-2 font-semibold text-ungu-gelap">
          <CircleCheck aria-hidden className="size-5 text-hijau" />
          {h.dipulihkan ? 'Rekaman dipulihkan' : 'Rekaman selesai'}
        </p>
        <p className="text-ket text-ungu-tua">
          Durasi <b className="text-ungu-gelap">{formatDurasiRekam(h.durasiMs)}</b> · {ukuranBerkas(h.blob.size)} · mulai
          direkam {formatWaktu(new Date(h.mulai).toISOString())}
        </p>
        {p.terputus && (
          <KotakPesan nada="peringatan" role="status">
            <p>Mikrofon terputus saat merekam. Rekaman dihentikan; bagian yang sudah terekam tersimpan.</p>
          </KotakPesan>
        )}
        {galat}
        <audio
          controls
          preload="metadata"
          src={h.url}
          onLoadedMetadata={perbaikiDurasi}
          aria-label="Putar ulang rekaman"
          className="w-full"
        />
        <p className="text-ket text-ungu-tua">Dengarkan sebentar untuk memastikan suaranya jelas, lalu isi data rapat di bawah.</p>
        <Tombol
          varian="hantu-bahaya"
          ukuran="sm"
          ikon={Trash2}
          onClick={() => {
            if (window.confirm('Buang rekaman ini dan rekam ulang? Rekaman yang dibuang tidak bisa dikembalikan.')) p.buang()
          }}
        >
          Buang dan rekam ulang
        </Tombol>
      </div>
    )
  }

  if (['merekam', 'jeda', 'menyimpan'].includes(p.tahap)) {
    const merekam = p.tahap === 'merekam'
    const mikrofon = p.mikrofonAktif
    return (
      <div
        data-tahap-rekam={p.tahap}
        data-layar={p.layar}
        data-cadangan={p.cadangan}
        className="space-y-3 rounded-xl border border-lavender-garis bg-latar p-4"
      >
        <div className="flex items-center justify-between gap-3">
          {merekam ? (
            <Lencana nada="merah">
              <span aria-hidden className="size-2 animate-pulse rounded-full bg-merah motion-reduce:animate-none" />
              Merekam
            </Lencana>
          ) : (
            <Lencana nada="kuning-lembut" ikon={Pause}>
              {p.tahap === 'jeda' ? 'Dijeda' : 'Menyimpan...'}
            </Lencana>
          )}
          <span
            role="timer"
            aria-label="Durasi rekaman"
            data-durasi-ms={Math.round(p.durasiMs)}
            className="text-[28px] leading-none font-bold text-ungu-gelap tabular-nums"
          >
            {formatDurasiRekam(p.durasiMs)}
          </span>
        </div>
        <MeterSuara
          bacaLevel={p.bacaLevel}
          aktif={merekam}
          onSunyi={setSunyi}
          className={`mx-auto h-16 w-auto max-w-full transition-opacity ${merekam ? '' : 'opacity-50'}`}
        />
        {merekam && sunyi && (
          <KotakPesan nada="peringatan" role="status">
            <p>Tidak ada suara yang tertangkap selama 8 detik. Periksa mikrofon yang dipilih.</p>
          </KotakPesan>
        )}
        {galat}
        <div className="grid grid-cols-2 gap-2">
          {p.tahap === 'jeda' ? (
            <Tombol varian="sekunder" ikon={Play} onClick={p.lanjut}>
              Lanjut
            </Tombol>
          ) : (
            <Tombol varian="sekunder" ikon={Pause} onClick={p.jeda} disabled={!merekam}>
              Jeda
            </Tombol>
          )}
          <Tombol ikon={Square} onClick={p.berhenti} disabled={p.tahap === 'menyimpan'}>
            Berhenti
          </Tombol>
        </div>
        <ul className="space-y-1.5 text-ket text-ungu-tua">
          {mikrofon && (
            <li className="flex gap-2">
              <Mic aria-hidden className="mt-0.5 size-3.5 shrink-0" />
              <span className="min-w-0 break-words">{mikrofon}</span>
            </li>
          )}
          <li className={`flex gap-2 ${p.cadangan === 'aktif' ? '' : 'font-semibold text-merah'}`}>
            <HardDrive aria-hidden className="mt-0.5 size-3.5 shrink-0" />
            {p.cadangan === 'aktif'
              ? `Tersimpan otomatis di browser ini setiap ${JEDA_SIMPAN_MS / 1000} detik (${p.jumlahTersimpan} potongan).`
              : 'Penyimpanan cadangan di browser tidak tersedia. Jangan tutup tab ini sebelum rekaman diunggah.'}
          </li>
          <li className="flex gap-2">
            <Smartphone aria-hidden className="mt-0.5 size-3.5 shrink-0" />
            {PESAN_LAYAR[p.layar]}
          </li>
        </ul>
      </div>
    )
  }

  // siap / meminta izin
  const mikLain = p.perangkat.filter((d) => d.deviceId && !['default', 'communications'].includes(d.deviceId))
  const adaNama = mikLain.some((d) => d.adaNama)
  return (
    <div data-tahap-rekam={p.tahap} className="space-y-4">
      <label className="flex gap-3 rounded-xl border border-kuning bg-kuning/20 p-3 text-ket text-ungu-gelap">
        <input
          type="checkbox"
          checked={izin}
          onChange={(e) => setIzin(e.target.checked)}
          className="mt-0.5 size-4 shrink-0 accent-ungu"
        />
        <span>
          <b className="inline-flex items-center gap-1">
            <ShieldCheck aria-hidden className="size-3.5" />
            Izin peserta.
          </b>{' '}
          Saya sudah memberi tahu semua peserta bahwa rapat ini direkam, dan mereka setuju.
        </span>
      </label>
      <div>
        <label htmlFor="pilih-mikrofon" className={KELAS_LABEL}>
          Mikrofon
        </label>
        <select
          id="pilih-mikrofon"
          value={p.perangkatId}
          onChange={(e) => p.pilihPerangkat(e.target.value)}
          disabled={p.tahap !== 'siap'}
          aria-describedby="ket-mikrofon"
          className={KELAS_INPUT}
        >
          <option value="">Bawaan sistem</option>
          {mikLain.map((d) => (
            <option key={d.deviceId} value={d.deviceId}>
              {d.label}
            </option>
          ))}
        </select>
        <p id="ket-mikrofon" className="mt-1 text-ket text-ungu-tua">
          {adaNama
            ? 'Pilih mikrofon yang paling dekat dengan peserta rapat.'
            : 'Nama mikrofon lain muncul setelah izin mikrofon diberikan (tekan Cek mikrofon).'}
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <Tombol varian="sekunder" ukuran="sm" ikon={Activity} onClick={p.cekMikrofon} disabled={p.tahap !== 'siap'}>
          {p.pratinjau ? 'Mikrofon aktif' : 'Cek mikrofon'}
        </Tombol>
        {p.pratinjau && <MeterSuara bacaLevel={p.bacaLevel} aktif className="h-9 w-auto max-w-[60%]" />}
      </div>
      {p.pratinjau && <p className="text-ket text-ungu-tua">Bicara sebentar: batang bergerak bila suara tertangkap.</p>}
      {galat}
      <div className="space-y-1.5">
        <Tombol
          ikon={Mic}
          onClick={p.mulai}
          disabled={!izin || p.tahap !== 'siap'}
          aria-describedby={izin ? undefined : 'ket-izin'}
          className="w-full"
        >
          {p.tahap === 'meminta' ? 'Meminta izin mikrofon...' : 'Mulai merekam'}
        </Tombol>
        {!izin && (
          <p id="ket-izin" className="text-ket text-ungu-tua">
            Centang izin peserta dulu untuk mulai merekam.
          </p>
        )}
      </div>
      <p className="text-ket text-ungu-tua">
        Rekaman disimpan otomatis di browser ini setiap {JEDA_SIMPAN_MS / 1000} detik dan baru dikirim ke server saat Anda
        menekan <b>Unggah dan proses</b>.
      </p>
    </div>
  )
}
