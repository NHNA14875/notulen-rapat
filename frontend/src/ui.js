import { createContext, useContext, useMemo } from 'react'

// Kelas Tailwind bersama untuk tombol dan input (dipakai juga oleh <a> yang tampil sebagai tombol).
const DASAR_TOMBOL =
  'inline-flex items-center justify-center gap-1.5 rounded-lg font-semibold whitespace-nowrap transition-colors ' +
  'disabled:cursor-not-allowed disabled:opacity-50 [&_svg]:shrink-0'

const VARIAN = {
  utama: 'bg-ungu text-white shadow-sm hover:bg-ungu-gelap disabled:hover:bg-ungu',
  aksen: 'bg-kuning text-ungu-gelap shadow-sm ring-1 ring-ungu-gelap/10 hover:brightness-95 disabled:hover:brightness-100',
  sekunder: 'border border-ungu/40 bg-white text-ungu hover:border-ungu hover:bg-lavender disabled:hover:bg-white',
  bahaya: 'border border-merah/40 bg-white text-merah hover:border-merah hover:bg-merah-latar disabled:hover:bg-white',
  hantu: 'text-ungu hover:bg-lavender disabled:hover:bg-transparent',
  'hantu-bahaya': 'text-merah hover:bg-merah-latar disabled:hover:bg-transparent',
}

const UKURAN = {
  xs: 'px-2 py-1 text-ket [&_svg]:size-3.5',
  sm: 'px-3 py-1.5 text-ket [&_svg]:size-4',
  md: 'px-4 py-2 text-isi [&_svg]:size-4',
  lg: 'px-5 py-2.5 text-isi [&_svg]:size-5',
}

export function kelasTombol(varian = 'utama', ukuran = 'md', tambahan = '') {
  return `${DASAR_TOMBOL} ${VARIAN[varian] || VARIAN.utama} ${UKURAN[ukuran] || UKURAN.md} ${tambahan}`.trim()
}

export const KELAS_INPUT =
  'mt-1 block w-full rounded-lg border border-ungu-tua/60 bg-white px-3 py-2 text-isi font-normal text-ungu-gelap ' +
  'placeholder:text-ungu-tua/75 focus:border-ungu focus:ring-2 focus:ring-ungu/25 focus:outline-none'

export const KELAS_LABEL = 'block text-ket font-semibold text-ungu-tua'

export const KELAS_KARTU = 'rounded-kartu border border-lavender-garis bg-white shadow-kartu'

// Toast notifikasi: const toast = useToast(); toast.galat('...'), toast.sukses('...'), toast.info('...')
export const KonteksToast = createContext(null)

export function useToast() {
  const tampilkan = useContext(KonteksToast)
  return useMemo(
    () => ({
      sukses: (pesan) => tampilkan?.({ jenis: 'sukses', pesan }),
      galat: (pesan) => tampilkan?.({ jenis: 'galat', pesan }),
      info: (pesan) => tampilkan?.({ jenis: 'info', pesan }),
    }),
    [tampilkan],
  )
}
