// Test tanggal/jam frontend (data dummy). Jalankan: npm test
import assert from 'node:assert/strict'
import { after, before, describe, test } from 'node:test'

// Hasil harus sama di perangkat mana pun, termasuk perangkat yang zona waktunya bukan WIB.
// Modul dimuat ulang di setiap zona (seperti membuka aplikasi di perangkat itu), karena formatter
// Intl mengunci zona waktu perangkat saat dibuat.
const ZONA_PERANGKAT = ['Asia/Jakarta', 'UTC', 'America/Los_Angeles', 'Pacific/Kiritimati', 'Asia/Makassar']

for (const zona of ZONA_PERANGKAT) {
  describe(`perangkat di zona ${zona}`, () => {
    let w
    let tzAsli
    before(async () => {
      tzAsli = process.env.TZ
      process.env.TZ = zona
      w = await import(`../src/waktu.js?perangkat=${encodeURIComponent(zona)}`)
    })
    after(() => {
      if (tzAsli === undefined) delete process.env.TZ
      else process.env.TZ = tzAsli
    })

    test('zona perangkat benar-benar berganti', () => {
      assert.equal(Intl.DateTimeFormat().resolvedOptions().timeZone, zona)
    })

    test('pukul 05.30 WIB tetap tanggal hari itu, bukan tanggal UTC kemarin', () => {
      const t = new Date('2026-12-13T22:30:00Z') // 14 Desember 05.30 WIB
      assert.equal(t.toISOString().slice(0, 10), '2026-12-13') // cara lama (salah)
      assert.equal(w.tanggalHariIni(t), '2026-12-14')
    })

    test('tanggal berganti tepat pukul 00.00 WIB', () => {
      assert.equal(w.tanggalHariIni(new Date('2026-12-14T16:59:59Z')), '2026-12-14') // 23.59.59 WIB
      assert.equal(w.tanggalHariIni(new Date('2026-12-14T17:00:00Z')), '2026-12-15') // 00.00 WIB
    })

    test('pergantian tahun menurut WIB', () => {
      assert.equal(w.tanggalHariIni(new Date('2026-12-31T16:59:59Z')), '2026-12-31')
      assert.equal(w.tanggalHariIni(new Date('2026-12-31T17:00:00Z')), '2027-01-01')
    })

    test('tanggal rapat dicetak apa adanya, tidak bergeser sehari', () => {
      assert.equal(w.formatTanggal('2026-12-14'), '14 Desember 2026')
      assert.equal(w.formatTanggal('2027-01-01'), '1 Januari 2027')
      assert.equal(w.formatTanggal('2028-02-29'), '29 Februari 2028')
    })

    test('jam kejadian dari server ditampilkan dalam WIB', () => {
      const harap = '14 Desember 2026 pukul 05.30 WIB'
      assert.equal(w.formatWaktu('2026-12-13T22:30:00Z'), harap)
      assert.equal(w.formatWaktu('2026-12-13T22:30:00+00:00'), harap)
      assert.equal(w.formatWaktu('2026-12-13T22:30:00.123456+00:00'), harap)
      assert.equal(w.formatWaktu('2026-12-13T22:30:00'), harap) // tanpa zona = UTC, seperti backend
      assert.equal(w.formatWaktu('2026-12-14T05:30:00+07:00'), harap)
    })
  })
}

describe('lain-lain', () => {
  let w
  before(async () => {
    w = await import('../src/waktu.js')
  })

  test('zona waktu aplikasi adalah Asia/Jakarta', () => {
    assert.equal(w.ZONA_WAKTU, 'Asia/Jakarta')
  })

  test('bawaan tanggalHariIni memakai jam sekarang', () => {
    assert.match(w.tanggalHariIni(), /^\d{4}-\d{2}-\d{2}$/)
  })

  test('masukan tidak valid tidak membuat galat', () => {
    assert.equal(w.formatTanggal(''), '-')
    assert.equal(w.formatTanggal(null), '-')
    assert.equal(w.formatTanggal('14/12/2026'), '14/12/2026')
    assert.equal(w.formatWaktu(null), '-')
    assert.equal(w.formatWaktu('bukan waktu'), 'bukan waktu')
  })
})
