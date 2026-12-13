// Dikirim saat API menjawab 401 (sesi habis / belum masuk); App lalu menampilkan halaman Masuk.
export const EVENT_SESI_BERAKHIR = 'sesi-berakhir'

// Pembungkus fetch ke backend. Pesan error dari FastAPI (detail) diteruskan ke UI.
// Sesi login memakai cookie HttpOnly yang otomatis ikut di setiap permintaan ke asal yang sama.
async function req(path, opsi = {}) {
  const res = await fetch(`/api${path}`, opsi)
  if (res.status === 401 && !path.startsWith('/auth/')) window.dispatchEvent(new Event(EVENT_SESI_BERAKHIR))
  if (!res.ok) {
    let pesan = `${res.status} ${res.statusText}`
    try {
      const data = await res.json()
      if (data.detail) pesan = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)
    } catch {
      /* bukan JSON */
    }
    throw new Error(pesan)
  }
  const tipe = res.headers.get('content-type') || ''
  return tipe.includes('application/json') ? res.json() : res
}

export const api = {
  saya: () => req('/auth/saya'),
  masuk: (username, sandi) => req('/auth/masuk', json('POST', { username, sandi })),
  keluar: () => req('/auth/keluar', { method: 'POST' }),
  daftarRapat: () => req('/rapat'),
  rapat: (id) => req(`/rapat/${id}`),
  transkrip: (id) => req(`/rapat/${id}/transkrip`),
  unggah: (formData) => req('/rapat', { method: 'POST', body: formData }),
  hapus: (id) => req(`/rapat/${id}`, { method: 'DELETE' }),
  ulang: (id) => req(`/rapat/${id}/ulang`, { method: 'POST' }),
  notulen: (id) => req(`/rapat/${id}/notulen`),
  susunUlangNotulen: (id) => req(`/rapat/${id}/notulen/buat-ulang`, { method: 'POST' }),
  simpanNotulen: (id, isi) => req(`/rapat/${id}/notulen`, json('PUT', isi)),
  bukaNotulen: (id) => req(`/rapat/${id}/notulen/buka`, { method: 'POST' }),
  laporWaktu: (id, detik) => req(`/rapat/${id}/notulen/waktu`, json('POST', { detik })),
  setujui: (id, detik) => req(`/rapat/${id}/notulen/setujui`, json('POST', { detik })),
  bukaKembali: (id) => req(`/rapat/${id}/notulen/buka-kembali`, { method: 'POST' }),
  eksporUrl: (id, format) => `/api/rapat/${id}/notulen/ekspor?format=${format}`,
  waktuUrl: (id) => `/api/rapat/${id}/notulen/waktu`,
  indeksUlang: (id) => req(`/rapat/${id}/indeks-ulang`, { method: 'POST' }),
  tanya: (pertanyaan, rapatId) => req('/chat', json('POST', { pertanyaan, rapat_id: rapatId ?? null })),
  laporWaktuChat: (chatId, detik) => req(`/chat/${chatId}/waktu`, json('POST', { detik })),
  riwayatChat: (rapatId) => req(rapatId != null ? `/chat?rapat_id=${rapatId}` : '/chat'),
  audioUrl: (id) => `/api/rapat/${id}/audio`,
  penggunaanLlm: () => req('/penggunaan-llm'),
}

function json(method, data) {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }
}

export const BAGIAN = [
  { kunci: 'keputusan', judul: 'Keputusan', satuan: 'keputusan' },
  { kunci: 'tugas', judul: 'Tugas', satuan: 'tugas' },
  { kunci: 'poin_penting', judul: 'Poin penting', satuan: 'poin penting' },
]

export function formatDurasi(detik) {
  const d = Math.round(detik || 0)
  const m = Math.floor(d / 60)
  const s = d % 60
  if (m >= 60) return `${Math.floor(m / 60)} jam ${m % 60} menit`
  return m > 0 ? `${m} menit ${s} detik` : `${s} detik`
}

// "2026-12-14" → "14 Desember 2026" (teks lain dikembalikan apa adanya)
export function formatTanggal(tanggal) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(tanggal || '')) return tanggal || '-'
  return new Date(`${tanggal}T00:00:00`).toLocaleDateString('id-ID', { day: 'numeric', month: 'long', year: 'numeric' })
}

export function formatWaktu(iso) {
  if (!iso) return '-'
  return new Date(iso).toLocaleString('id-ID', { dateStyle: 'long', timeStyle: 'short' })
}

// "1:16" → 76, "1:02:03" → 3723, "76" → 76. Nilai tidak valid → null
export function parseMenit(teks) {
  const t = String(teks).trim()
  if (!/^\d+(:\d{1,2}){0,2}(\.\d+)?$/.test(t)) return null
  return t.split(':').reduce((acc, x) => acc * 60 + parseFloat(x), 0)
}

export const LABEL_STATUS = {
  menunggu: 'Menunggu',
  transkripsi: 'Transkripsi',
  menyusun_notulen: 'Menyusun notulen',
  selesai: 'Selesai',
  gagal: 'Gagal',
}

export const LABEL_JENIS = {
  organisasi: 'Organisasi',
  kampus: 'Kampus',
  publik: 'Publik',
  lainnya: 'Lainnya',
}

export function formatMenit(detik) {
  const d = Math.max(0, Math.floor(detik || 0))
  const j = Math.floor(d / 3600)
  const m = Math.floor((d % 3600) / 60)
  const s = String(d % 60).padStart(2, '0')
  return j > 0 ? `${j}:${String(m).padStart(2, '0')}:${s}` : `${m}:${s}`
}
