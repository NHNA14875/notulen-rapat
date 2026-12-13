import { useEffect } from 'react'

export const NAMA_APLIKASI = 'Notulen Berbukti'

// Judul tab browser per halaman, mis. "Latihan 1 · Notulen Berbukti"
export function useJudulHalaman(judul) {
  useEffect(() => {
    document.title = judul ? `${judul} · ${NAMA_APLIKASI}` : NAMA_APLIKASI
  }, [judul])
}
