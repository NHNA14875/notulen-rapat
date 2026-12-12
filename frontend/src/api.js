// Pembungkus fetch ke backend. Pesan error dari FastAPI (detail) diteruskan ke UI.
async function req(path, opsi = {}) {
  const res = await fetch(`/api${path}`, opsi)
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
  daftarRapat: () => req('/rapat'),
  rapat: (id) => req(`/rapat/${id}`),
  transkrip: (id) => req(`/rapat/${id}/transkrip`),
  unggah: (formData) => req('/rapat', { method: 'POST', body: formData }),
  hapus: (id) => req(`/rapat/${id}`, { method: 'DELETE' }),
  ulang: (id) => req(`/rapat/${id}/ulang`, { method: 'POST' }),
  notulen: (id) => req(`/rapat/${id}/notulen`),
  susunUlangNotulen: (id) => req(`/rapat/${id}/notulen/buat-ulang`, { method: 'POST' }),
  audioUrl: (id) => `/api/rapat/${id}/audio`,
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
