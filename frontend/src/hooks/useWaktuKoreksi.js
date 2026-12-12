import { useCallback, useEffect, useRef } from 'react'
import { api } from '../api.js'

// Notulis dianggap diam bila tidak ada aktivitas selama ini (kecuali audio sedang diputar)
const BATAS_DIAM_MS = 2 * 60 * 1000
const INTERVAL_KIRIM_MS = 15 * 1000
const AKTIVITAS = ['mousemove', 'mousedown', 'keydown', 'wheel', 'scroll', 'touchstart', 'input']

/**
 * Mengukur waktu koreksi notulis (RQ2) selama notulen masih draf.
 * Detik dihitung hanya bila tab terlihat DAN (ada aktivitas < 2 menit terakhir ATAU audio diputar).
 * Detik dikirim ke server tiap 15 detik, saat tab disembunyikan/ditutup, dan saat keluar halaman.
 */
export function useWaktuKoreksi(rapatId, aktif, audioRef) {
  const tertunda = useRef(0)

  useEffect(() => {
    if (!aktif) return
    api.bukaNotulen(rapatId).catch(() => {})
    let aktivitasTerakhir = Date.now()
    let tickTerakhir = performance.now()
    const tandai = () => {
      aktivitasTerakhir = Date.now()
    }
    AKTIVITAS.forEach((e) => document.addEventListener(e, tandai, { passive: true, capture: true }))

    const tick = setInterval(() => {
      const kini = performance.now()
      const delta = Math.min((kini - tickTerakhir) / 1000, 5) // komputer tidur tidak ikut terhitung
      tickTerakhir = kini
      const audioJalan = audioRef.current && !audioRef.current.paused
      const tidakDiam = audioJalan || Date.now() - aktivitasTerakhir < BATAS_DIAM_MS
      if (document.visibilityState === 'visible' && tidakDiam) tertunda.current += delta
    }, 1000)

    const kirim = () => {
      const d = tertunda.current
      if (d < 1) return
      tertunda.current = 0
      api.laporWaktu(rapatId, d).catch(() => {
        tertunda.current += d // coba lagi di pengiriman berikutnya
      })
    }
    const kirimBeacon = () => {
      const d = tertunda.current
      if (d <= 0) return
      tertunda.current = 0
      const badan = new Blob([JSON.stringify({ detik: d })], { type: 'application/json' })
      if (!navigator.sendBeacon(api.waktuUrl(rapatId), badan)) tertunda.current += d
    }
    const saatVisibilitas = () => {
      if (document.visibilityState === 'hidden') kirimBeacon()
    }
    const berkala = setInterval(kirim, INTERVAL_KIRIM_MS)
    document.addEventListener('visibilitychange', saatVisibilitas)
    window.addEventListener('pagehide', kirimBeacon)

    return () => {
      clearInterval(tick)
      clearInterval(berkala)
      AKTIVITAS.forEach((e) => document.removeEventListener(e, tandai, { capture: true }))
      document.removeEventListener('visibilitychange', saatVisibilitas)
      window.removeEventListener('pagehide', kirimBeacon)
      kirimBeacon() // keluar dari halaman di dalam aplikasi
    }
  }, [rapatId, aktif, audioRef])

  // Sisa detik yang belum terkirim, dikirim bersama tombol Setujui
  const ambilSisa = useCallback(() => {
    const d = tertunda.current
    tertunda.current = 0
    return d
  }, [])

  return { ambilSisa }
}
