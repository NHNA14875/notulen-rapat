import { useEffect } from 'react'

// Judul tab browser per halaman, mis. "Latihan 1 · Notulen Rapat"
export function useJudulHalaman(judul) {
  useEffect(() => {
    document.title = judul ? `${judul} · Notulen Rapat` : 'Notulen Rapat'
  }, [judul])
}
