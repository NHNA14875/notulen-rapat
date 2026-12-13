import { useNavigate } from 'react-router-dom'
import ChatPanel from '../components/ChatPanel.jsx'
import { useJudulHalaman } from '../hooks/useJudulHalaman.js'

// Chat yang mencari di semua rapat. Klik sumber → buka rapatnya di menit tersebut.
export default function ChatSemua() {
  const navigate = useNavigate()
  useJudulHalaman('Tanya semua rapat')
  return (
    <div className="mx-auto max-w-3xl space-y-3">
      <h1 className="text-xl font-semibold">Tanya semua rapat</h1>
      <div className="rounded-lg border border-slate-200 bg-white">
        <ChatPanel
          rapatId={null}
          kelasTinggi="h-[65vh]"
          onSumber={(s) => navigate(`/rapat/${s.rapat_id}?t=${Math.floor(s.detik)}`)}
        />
      </div>
    </div>
  )
}
