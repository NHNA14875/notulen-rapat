import { FileText, Gavel, Lightbulb, ListTodo } from 'lucide-react'

const IKON_BAGIAN = { ringkasan: FileText, keputusan: Gavel, tugas: ListTodo, poin_penting: Lightbulb }

// Judul satu bagian notulen (Ringkasan, Keputusan, Tugas, Poin penting) dengan ikon dan jumlah poin
export function JudulBagian({ kunci, judul, jumlah, aksi }) {
  const Ikon = IKON_BAGIAN[kunci]
  return (
    <div className="mb-3 flex items-center gap-2.5">
      <span aria-hidden className="grid size-8 shrink-0 place-items-center rounded-lg bg-lavender text-ungu">
        <Ikon className="size-4" />
      </span>
      <h3 className="text-isi sm:text-[17px]">
        {judul}
        {jumlah != null && <span className="ml-1.5 text-ket font-semibold text-ungu-tua">({jumlah})</span>}
      </h3>
      {aksi && <div className="ml-auto">{aksi}</div>}
    </div>
  )
}

export function Kosong() {
  return <p className="rounded-xl border border-dashed border-lavender-garis px-4 py-3 text-ket text-ungu-tua">Tidak ada.</p>
}
