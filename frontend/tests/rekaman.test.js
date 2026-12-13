// Test logika rekam langsung yang tidak butuh browser (data dummy). Jalankan: npm test
// Perekaman sungguhan (MediaRecorder, IndexedDB, Wake Lock) diuji di browser: backend/tests/manual/uji_rekam.py
import assert from 'node:assert/strict'
import { test } from 'node:test'

import {
  cekDukungan, formatDurasiRekam, levelSuara, namaBerkas, PendeteksiSunyi, pesanGalatMikrofon, pilihFormat,
} from '../src/rekaman.js'

test('format: webm/opus diutamakan, Safari jatuh ke mp4 (.m4a), tanpa dukungan → null', () => {
  assert.deepEqual(pilihFormat(() => true), { mime: 'audio/webm;codecs=opus', ekstensi: 'webm', jenis: 'audio/webm' })
  const safari = (m) => m.startsWith('audio/mp4')
  assert.deepEqual(pilihFormat(safari), { mime: 'audio/mp4;codecs=mp4a.40.2', ekstensi: 'm4a', jenis: 'audio/mp4' })
  assert.equal(pilihFormat(() => false), null)
  assert.equal(
    pilihFormat(() => {
      throw new Error('dummy')
    }),
    null,
  )
})

test('ekstensi hasil rekaman diterima backend tanpa perubahan API', () => {
  const diterimaBackend = ['.mp3', '.wav', '.m4a', '.webm'] // backend/app/config.py FORMAT_AUDIO
  for (const didukung of [() => true, (m) => m.startsWith('audio/mp4')]) {
    assert.ok(diterimaBackend.includes(`.${pilihFormat(didukung).ekstensi}`))
  }
})

test('halaman tidak aman (bukan https/localhost) → pesan jelas', () => {
  const m = cekDukungan({ amanKonteks: false, adaMediaDevices: false, adaMediaRecorder: true, asal: 'http://192.168.1.5:5173' })
  assert.equal(m.jenis, 'tidak_aman')
  assert.match(m.pesan, /https:\/\/ atau http:\/\/localhost/)
  assert.match(m.pesan, /http:\/\/192\.168\.1\.5:5173/)
  assert.match(m.pesan, /Unggah file tetap bisa dipakai/)
  assert.equal(cekDukungan({ amanKonteks: true, adaMediaDevices: true, adaMediaRecorder: false, asal: 'x' }).jenis, 'tidak_didukung')
  assert.equal(cekDukungan({ amanKonteks: true, adaMediaDevices: true, adaMediaRecorder: true, asal: 'x' }), null)
})

test('pesan galat mikrofon sesuai penyebab', () => {
  const g = (name) => pesanGalatMikrofon({ name, message: 'dummy' })
  assert.match(g('NotAllowedError'), /^Izin mikrofon ditolak\./)
  assert.match(g('SecurityError'), /^Izin mikrofon ditolak\./)
  assert.match(g('NotFoundError'), /Tidak ada mikrofon/)
  assert.match(g('NotReadableError'), /dipakai aplikasi lain/)
  assert.match(g('OverconstrainedError'), /tidak ditemukan lagi/)
  assert.equal(g('AnehError'), 'Mikrofon tidak bisa dibuka (AnehError: dummy).')
  assert.match(pesanGalatMikrofon(undefined), /Mikrofon tidak bisa dibuka/)
})

test('nama berkas memakai jam WIB saat rekaman dimulai', () => {
  // 13 Desember 22.40 UTC = 14 Desember 05.40 WIB
  assert.equal(namaBerkas(Date.parse('2026-12-13T22:40:00Z'), 'webm'), 'rekaman-2026-12-14-0540.webm')
  assert.equal(namaBerkas(Date.parse('2026-12-14T17:05:00Z'), 'm4a'), 'rekaman-2026-12-15-0005.m4a')
})

test('durasi rekaman', () => {
  assert.equal(formatDurasiRekam(0), '0:00')
  assert.equal(formatDurasiRekam(7999), '0:07')
  assert.equal(formatDurasiRekam(754_000), '12:34')
  assert.equal(formatDurasiRekam(3_723_000), '1:02:03')
  assert.equal(formatDurasiRekam(-5), '0:00')
})

test('level suara: sunyi 0, sinyal penuh 1, -30 dBFS di tengah', () => {
  assert.equal(levelSuara(new Float32Array(512)), 0)
  assert.equal(levelSuara(new Float32Array(512).fill(1)), 1)
  const sinus = Float32Array.from({ length: 4800 }, (_, i) => Math.SQRT2 * 10 ** (-30 / 20) * Math.sin((2 * Math.PI * 440 * i) / 48000))
  assert.ok(Math.abs(levelSuara(sinus) - 0.5) < 0.01)
  assert.equal(levelSuara(null), 0)
})

test('peringatan sunyi baru muncul setelah 8 detik tanpa suara, hilang saat ada suara', () => {
  const p = new PendeteksiSunyi(8000, 0.12)
  assert.equal(p.perbarui(0.5, 0), false)
  assert.equal(p.perbarui(0.01, 4000), false)
  assert.equal(p.perbarui(0.01, 7999), false)
  assert.equal(p.perbarui(0.01, 8000), true)
  assert.equal(p.perbarui(0.4, 8100), false)
  p.aturUlang()
  assert.equal(p.perbarui(0, 20000), false) // mulai dihitung lagi dari sekarang
  assert.equal(p.perbarui(0, 28000), true)
})
