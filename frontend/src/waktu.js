// Tanggal dan jam di aplikasi selalu menurut WIB, tidak mengikuti zona waktu perangkat atau server.
// Harus sama dengan NAMA_ZONA di backend/app/waktu.py (diperiksa oleh backend/tests/test_waktu.py).
export const ZONA_WAKTU = 'Asia/Jakarta'

const BAGIAN_TANGGAL = new Intl.DateTimeFormat('en-US', {
  timeZone: ZONA_WAKTU, year: 'numeric', month: '2-digit', day: '2-digit',
})

const FORMAT_WAKTU = new Intl.DateTimeFormat('id-ID', {
  day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit',
  timeZone: ZONA_WAKTU, timeZoneName: 'short',
})

// Tanggal hari ini di Asia/Jakarta, "YYYY-MM-DD" (nilai untuk <input type="date">).
// Bukan toISOString(): itu tanggal UTC, yang antara pukul 00.00 dan 07.00 WIB masih tanggal kemarin.
export function tanggalHariIni(sekarang = new Date()) {
  const b = Object.fromEntries(BAGIAN_TANGGAL.formatToParts(sekarang).map((p) => [p.type, p.value]))
  return `${b.year}-${b.month}-${b.day}`
}

// "2026-12-14" → "14 Desember 2026" (teks lain dikembalikan apa adanya).
// Tanggal rapat adalah tanggal kalender tanpa jam, jadi dibentuk dan dicetak di UTC agar tidak bergeser.
export function formatTanggal(tanggal) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(tanggal || '')
  if (!m) return tanggal || '-'
  return new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]))
    .toLocaleDateString('id-ID', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' })
}

// Waktu kejadian dari server (ISO, UTC) → "14 Desember 2026 pukul 05.30 WIB".
// Waktu tanpa zona dianggap UTC, sama seperti backend (SQLite menyimpan UTC).
export function formatWaktu(iso) {
  if (!iso) return '-'
  const tanpaZona = /T\d{2}:\d{2}(:\d{2}(\.\d+)?)?$/.test(iso)
  const t = new Date(tanpaZona ? `${iso}Z` : iso)
  return Number.isNaN(t.getTime()) ? iso : FORMAT_WAKTU.format(t)
}
