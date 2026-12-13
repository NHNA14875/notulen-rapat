// Rekam langsung dari browser: pemilihan format, nama berkas, pesan galat, level suara, dan penyimpanan
// potongan rekaman di IndexedDB agar rekaman tidak hilang bila tab tertutup atau browser crash.
// Backend tidak berubah: hasil rekaman diunggah sebagai file biasa (.webm, atau .m4a dari Safari).
import { ZONA_WAKTU } from './waktu.js'

export const JEDA_SIMPAN_MS = 5000 // potongan rekaman disimpan ke IndexedDB setiap 5 detik
export const BITRATE_AUDIO = 64000 // cukup untuk suara rapat; Whisper memakai 16 kHz mono
export const BATAS_SUNYI_MS = 8000 // peringatan bila tidak ada suara selama ini
export const AMBANG_SUNYI = 0.12 // level 0..1 (≈ -53 dBFS); di bawahnya dianggap sunyi

// Urutan pilihan. Safari lama hanya mendukung audio/mp4 (AAC); backend menerimanya sebagai .m4a.
const KANDIDAT_FORMAT = [
  { mime: 'audio/webm;codecs=opus', ekstensi: 'webm' },
  { mime: 'audio/webm', ekstensi: 'webm' },
  { mime: 'audio/mp4;codecs=mp4a.40.2', ekstensi: 'm4a' },
  { mime: 'audio/mp4', ekstensi: 'm4a' },
]

// didukung: fungsi seperti MediaRecorder.isTypeSupported. Hasil null = browser tidak bisa merekam audio.
export function pilihFormat(didukung) {
  for (const k of KANDIDAT_FORMAT) {
    try {
      if (didukung(k.mime)) return { ...k, jenis: k.mime.split(';')[0] }
    } catch {
      // isTypeSupported melempar galat di beberapa browser lama: anggap tidak didukung
    }
  }
  return null
}

// Masalah lingkungan yang membuat perekaman tidak mungkin, atau null bila bisa merekam.
export function cekDukungan({ amanKonteks, adaMediaDevices, adaMediaRecorder, asal }) {
  if (!amanKonteks || !adaMediaDevices) {
    return {
      jenis: 'tidak_aman',
      pesan:
        `Rekam langsung hanya bisa dipakai di alamat https:// atau http://localhost. Halaman ini dibuka lewat ${asal}. ` +
        'Buka aplikasi lewat localhost di komputer server, atau lewat alamat HTTPS (misalnya Cloudflare Tunnel, ' +
        'lihat DEPLOY.md). Unggah file tetap bisa dipakai.',
    }
  }
  if (!adaMediaRecorder) {
    return {
      jenis: 'tidak_didukung',
      pesan: 'Browser ini tidak bisa merekam audio. Gunakan Chrome, Edge, Firefox, atau Safari versi terbaru.',
    }
  }
  return null
}

export function pesanGalatMikrofon(galat) {
  switch (galat?.name) {
    case 'NotAllowedError':
    case 'SecurityError':
    case 'PermissionDeniedError':
      return (
        'Izin mikrofon ditolak. Klik ikon gembok atau ikon mikrofon di bilah alamat, izinkan Mikrofon untuk ' +
        'situs ini, lalu tekan Mulai merekam lagi. Di HP, izin juga bisa diatur di Setelan > Aplikasi > browser > Izin.'
      )
    case 'NotFoundError':
    case 'DevicesNotFoundError':
      return 'Tidak ada mikrofon yang terdeteksi. Sambungkan mikrofon, lalu coba lagi.'
    case 'NotReadableError':
    case 'TrackStartError':
      return 'Mikrofon tidak bisa dibuka, mungkin sedang dipakai aplikasi lain (misalnya Zoom atau Meet). Tutup aplikasi itu, lalu coba lagi.'
    case 'OverconstrainedError':
      return 'Mikrofon yang dipilih tidak ditemukan lagi. Pilih mikrofon lain, lalu coba lagi.'
    default:
      return `Mikrofon tidak bisa dibuka (${galat?.name || 'Error'}: ${galat?.message || 'tanpa keterangan'}).`
  }
}

// "rekaman-2026-12-14-0540.webm" menurut jam WIB saat rekaman dimulai
const BAGIAN_WAKTU = new Intl.DateTimeFormat('en-US', {
  timeZone: ZONA_WAKTU, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
  hourCycle: 'h23',
})

export function namaBerkas(mulaiMs, ekstensi) {
  const b = Object.fromEntries(BAGIAN_WAKTU.formatToParts(new Date(mulaiMs)).map((p) => [p.type, p.value]))
  return `rekaman-${b.year}-${b.month}-${b.day}-${b.hour}${b.minute}.${ekstensi}`
}

// 0:07, 12:34, 1:02:03
export function formatDurasiRekam(ms) {
  const d = Math.max(0, Math.floor((ms || 0) / 1000))
  const j = Math.floor(d / 3600)
  const m = Math.floor((d % 3600) / 60)
  const s = String(d % 60).padStart(2, '0')
  return j ? `${j}:${String(m).padStart(2, '0')}:${s}` : `${m}:${s}`
}

// Level suara 0..1 dari sampel waktu (-1..1): RMS dalam dBFS, -60 dB → 0 dan 0 dB → 1
export function levelSuara(sampel) {
  if (!sampel?.length) return 0
  let jumlah = 0
  for (const x of sampel) jumlah += x * x
  const rms = Math.sqrt(jumlah / sampel.length)
  if (rms <= 0) return 0
  const db = 20 * Math.log10(rms)
  return Math.min(1, Math.max(0, (db + 60) / 60))
}

// Mendeteksi mikrofon yang tidak menangkap suara apa pun selama batasMs (mikrofon salah atau tersumbat)
export class PendeteksiSunyi {
  constructor(batasMs = BATAS_SUNYI_MS, ambang = AMBANG_SUNYI) {
    this.batasMs = batasMs
    this.ambang = ambang
    this.terakhirBersuara = null
  }

  perbarui(level, sekarangMs) {
    if (this.terakhirBersuara === null || level >= this.ambang) this.terakhirBersuara = sekarangMs
    return sekarangMs - this.terakhirBersuara >= this.batasMs
  }

  aturUlang() {
    this.terakhirBersuara = null
  }
}

// ---------- Penyimpanan bertahap di IndexedDB ----------
// sesi: {id, mulai, mime, jenis, ekstensi, mikrofon, durasi_ms, ukuran, jumlah, status, diperbarui}
// potongan: {sesi, urutan, data: ArrayBuffer}; kunci [sesi, urutan]
const NAMA_DB = 'notulen-berbukti-rekaman'
let janjiDb = null

function janji(req) {
  return new Promise((ok, gagal) => {
    req.onsuccess = () => ok(req.result)
    req.onerror = () => gagal(req.error)
  })
}

function selesai(tx) {
  return new Promise((ok, gagal) => {
    tx.oncomplete = () => ok()
    tx.onerror = () => gagal(tx.error)
    tx.onabort = () => gagal(tx.error || new Error('Transaksi IndexedDB dibatalkan'))
  })
}

function bukaDb() {
  if (!janjiDb) {
    janjiDb = new Promise((ok, gagal) => {
      if (typeof indexedDB === 'undefined') return gagal(new Error('IndexedDB tidak tersedia'))
      const req = indexedDB.open(NAMA_DB, 1)
      req.onupgradeneeded = () => {
        req.result.createObjectStore('sesi', { keyPath: 'id' })
        req.result.createObjectStore('potongan', { keyPath: ['sesi', 'urutan'] })
      }
      req.onsuccess = () => ok(req.result)
      req.onerror = () => gagal(req.error)
      req.onblocked = () => gagal(new Error('IndexedDB terkunci oleh tab lain'))
    }).catch((e) => {
      janjiDb = null
      throw e
    })
  }
  return janjiDb
}

// durability 'strict': data benar-benar ditulis ke disk sebelum transaksi dianggap selesai (penting bila crash)
async function transaksi(toko) {
  const db = await bukaDb()
  try {
    return db.transaction(toko, 'readwrite', { durability: 'strict' })
  } catch {
    return db.transaction(toko, 'readwrite')
  }
}

const rentangSesi = (id) => IDBKeyRange.bound([id, 0], [id, Number.MAX_SAFE_INTEGER])

export async function buatSesi(data) {
  const sesi = { ...data, durasi_ms: 0, ukuran: 0, jumlah: 0, status: 'merekam', diperbarui: Date.now() }
  const tx = await transaksi(['sesi'])
  tx.objectStore('sesi').put(sesi)
  await selesai(tx)
  return sesi
}

export async function simpanPotongan(id, urutan, blob, durasiMs) {
  const data = await blob.arrayBuffer() // ArrayBuffer: paling aman di semua browser (Safari lama gagal menyimpan Blob)
  const tx = await transaksi(['sesi', 'potongan'])
  tx.objectStore('potongan').put({ sesi: id, urutan, data })
  const tokoSesi = tx.objectStore('sesi')
  const sesi = await janji(tokoSesi.get(id))
  if (sesi) {
    tokoSesi.put({
      ...sesi, durasi_ms: durasiMs, ukuran: sesi.ukuran + data.byteLength, jumlah: Math.max(sesi.jumlah, urutan),
      diperbarui: Date.now(),
    })
  }
  await selesai(tx)
}

export async function perbaruiSesi(id, perubahan) {
  const tx = await transaksi(['sesi'])
  const toko = tx.objectStore('sesi')
  const sesi = await janji(toko.get(id))
  if (sesi) toko.put({ ...sesi, ...perubahan, diperbarui: Date.now() })
  await selesai(tx)
}

// Rekaman yang belum terunggah (yang punya isi), terbaru dulu
export async function daftarSesi() {
  const tx = await transaksi(['sesi'])
  const semua = await janji(tx.objectStore('sesi').getAll())
  return semua.filter((s) => s.jumlah > 0 && s.ukuran > 0).sort((a, b) => b.mulai - a.mulai)
}

export async function ambilBerkas(sesi) {
  const tx = await transaksi(['potongan'])
  const potongan = await janji(tx.objectStore('potongan').getAll(rentangSesi(sesi.id)))
  potongan.sort((a, b) => a.urutan - b.urutan)
  return new Blob(potongan.map((p) => p.data), { type: sesi.jenis })
}

export async function hapusSesi(id) {
  const tx = await transaksi(['sesi', 'potongan'])
  tx.objectStore('potongan').delete(rentangSesi(id))
  tx.objectStore('sesi').delete(id)
  await selesai(tx)
}
