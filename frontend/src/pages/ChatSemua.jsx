import { useNavigate } from 'react-router-dom'
import ChatPanel from '../components/ChatPanel.jsx'
import { Kartu } from '../components/Dasar.jsx'
import { useJudulHalaman } from '../hooks/useJudulHalaman.js'

// Chat yang mencari di semua rapat. Klik sumber → buka rapatnya di menit tersebut.
export default function ChatSemua() {
  const navigate = useNavigate()
  useJudulHalaman('Tanya semua rapat')
  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div>
        <h1 className="text-judul">Tanya semua rapat</h1>
        <p className="mt-1 text-isi text-ungu-tua">
          Chatbot mencari jawaban di transkrip semua rapat. Setiap jawaban menyebut rapat dan menit rekamannya.
        </p>
      </div>
      <Kartu className="overflow-hidden">
        <ChatPanel
          rapatId={null}
          kelasTinggi="h-[62vh] min-h-80"
          onSumber={(s) => navigate(`/rapat/${s.rapat_id}?t=${Math.floor(s.detik)}`)}
        />
      </Kartu>
    </div>
  )
}
