import { useCallback, useEffect, useRef, useState } from 'react'
import {
  ambilBerkas, BITRATE_AUDIO, buatSesi, cekDukungan, daftarSesi, hapusSesi, JEDA_SIMPAN_MS, levelSuara,
  perbaruiSesi, pesanGalatMikrofon, pilihFormat, simpanPotongan,
} from '../rekaman.js'

// tahap: siap → meminta → merekam ⇄ jeda → menyimpan → selesai (siap diputar ulang dan diunggah)
const SEDANG_MEREKAM = ['meminta', 'merekam', 'jeda', 'menyimpan']

const PESAN_PINDAH =
  'Rekaman sedang berjalan. Pindah halaman akan menghentikan rekaman. Bagian yang sudah terekam tetap tersimpan ' +
  'di browser ini dan bisa dipulihkan dari halaman Daftar rapat. Tetap pindah?'

// Durasi rekaman tanpa waktu jeda: akumulasi bagian sebelumnya + bagian yang sedang berjalan
const durasiDari = (x) => (x.akumulasi || 0) + (x.mulaiBagian ? performance.now() - x.mulaiBagian : 0)

// Daftar mikrofon. Nama mikrofon kosong sampai izin diberikan; diganti "Mikrofon 1", "Mikrofon 2", ...
async function ambilPerangkat() {
  try {
    const semua = await navigator.mediaDevices.enumerateDevices()
    return semua
      .filter((d) => d.kind === 'audioinput')
      .map((d, i) => ({ deviceId: d.deviceId, label: d.label || `Mikrofon ${i + 1}`, adaNama: !!d.label }))
  } catch {
    return []
  }
}

const ambilTertunda = () => daftarSesi().catch(() => [])

function dukungan() {
  return cekDukungan({
    amanKonteks: window.isSecureContext,
    adaMediaDevices: !!navigator.mediaDevices?.getUserMedia,
    adaMediaRecorder: typeof window.MediaRecorder === 'function',
    asal: window.location.origin,
  })
}

export function usePerekam() {
  const [masalah] = useState(dukungan)
  const [tahap, setTahap] = useState('siap')
  const [galat, setGalat] = useState('')
  const [perangkat, setPerangkat] = useState([]) // [{deviceId, label}]
  const [perangkatId, setPerangkatId] = useState('')
  const [pratinjau, setPratinjau] = useState(false) // mikrofon terbuka tanpa merekam ("Cek mikrofon")
  const [durasiMs, setDurasiMs] = useState(0)
  const [layar, setLayar] = useState('mati') // penahan layar: aktif | tidak_didukung | ditolak | mati
  const [cadangan, setCadangan] = useState('aktif') // penyimpanan bertahap di IndexedDB: aktif | tidak_tersedia
  const [jumlahTersimpan, setJumlahTersimpan] = useState(0)
  const [mikrofonAktif, setMikrofonAktif] = useState('') // nama mikrofon yang sedang merekam
  const [terputus, setTerputus] = useState(false)
  const [hasil, setHasil] = useState(null) // {blob, url, jenis, ekstensi, durasiMs, sesiId, mulai}
  const [tertunda, setTertunda] = useState([]) // sesi di IndexedDB yang belum terunggah

  const r = useRef({}) // stream, ctx, analyser, recorder, potongan, sesiId, urutan, rantai, akumulasi, mulaiBagian, kunci
  const tahapRef = useRef(tahap)
  useEffect(() => {
    tahapRef.current = tahap
  }, [tahap])

  const segarkanTertunda = useCallback(() => ambilTertunda().then(setTertunda), [])
  const segarkanPerangkat = useCallback(() => ambilPerangkat().then(setPerangkat), [])

  useEffect(() => {
    ambilTertunda().then(setTertunda)
    if (!masalah) ambilPerangkat().then(setPerangkat)
  }, [masalah])

  const tutupMikrofon = useCallback(() => {
    const x = r.current
    x.stream?.getTracks().forEach((t) => t.stop())
    x.ctx?.close().catch(() => {})
    x.stream = x.ctx = x.analyser = x.streamId = null
    setPratinjau(false)
  }, [])

  const lepasLayar = useCallback(() => {
    r.current.kunci?.release().catch(() => {})
    r.current.kunci = null
  }, [])

  const tahanLayar = useCallback(async () => {
    if (!navigator.wakeLock?.request) return setLayar('tidak_didukung')
    try {
      const kunci = await navigator.wakeLock.request('screen')
      r.current.kunci = kunci
      setLayar('aktif')
      kunci.addEventListener('release', () => {
        if (r.current.kunci === kunci) setLayar('mati')
      })
    } catch {
      setLayar('ditolak')
    }
  }, [])

  // Level 0..1 untuk meter gelombang (dibaca meter sendiri di requestAnimationFrame, tanpa render ulang)
  const bacaLevel = useCallback(() => {
    const an = r.current.analyser
    if (!an) return 0
    const buf = r.current.bufLevel?.length === an.fftSize ? r.current.bufLevel : new Float32Array(an.fftSize)
    r.current.bufLevel = buf
    an.getFloatTimeDomainData(buf)
    return levelSuara(buf)
  }, [])

  const bukaMikrofon = useCallback(
    async (id) => {
      const x = r.current
      if (x.stream && x.streamId === (id || '')) return x.stream
      tutupMikrofon()
      const audio = { echoCancellation: false, noiseSuppression: true, autoGainControl: true }
      if (id) audio.deviceId = { exact: id }
      const stream = await navigator.mediaDevices.getUserMedia({ audio })
      x.stream = stream
      x.streamId = id || ''
      const Ctx = window.AudioContext || window.webkitAudioContext
      if (Ctx) {
        x.ctx = new Ctx()
        x.analyser = x.ctx.createAnalyser()
        x.analyser.fftSize = 1024
        x.ctx.createMediaStreamSource(stream).connect(x.analyser)
        x.ctx.resume?.().catch(() => {})
      }
      stream.getAudioTracks()[0]?.addEventListener('ended', () => {
        // Mikrofon dicabut / diambil alih: hentikan dan simpan rekaman yang sudah ada
        if (['merekam', 'jeda'].includes(tahapRef.current)) {
          setTerputus(true)
          r.current.berhenti?.()
        }
      })
      await segarkanPerangkat() // nama mikrofon baru tersedia setelah izin diberikan
      return stream
    },
    [segarkanPerangkat, tutupMikrofon],
  )

  const cekMikrofon = useCallback(async () => {
    setGalat('')
    try {
      await bukaMikrofon(perangkatId)
      setPratinjau(true)
    } catch (e) {
      tutupMikrofon()
      setGalat(pesanGalatMikrofon(e))
    }
  }, [bukaMikrofon, perangkatId, tutupMikrofon])

  const pilihPerangkat = useCallback(
    async (id) => {
      setPerangkatId(id)
      if (r.current.stream && tahapRef.current === 'siap') {
        try {
          await bukaMikrofon(id)
          setPratinjau(true)
        } catch (e) {
          tutupMikrofon()
          setGalat(pesanGalatMikrofon(e))
        }
      }
    },
    [bukaMikrofon, tutupMikrofon],
  )

  const mulai = useCallback(async () => {
    const format = pilihFormat((m) => window.MediaRecorder.isTypeSupported(m))
    if (!format) return setGalat('Browser ini tidak bisa merekam audio. Gunakan Chrome, Edge, Firefox, atau Safari versi terbaru.')
    setGalat('')
    setTerputus(false)
    setTahap('meminta')
    let stream
    try {
      stream = await bukaMikrofon(perangkatId)
    } catch (e) {
      tutupMikrofon()
      setGalat(pesanGalatMikrofon(e))
      return setTahap('siap')
    }
    const x = r.current
    const mulaiMs = Date.now()
    const label = perangkat.find((p) => p.deviceId === perangkatId)?.label || stream.getAudioTracks()[0]?.label || ''
    setMikrofonAktif(label)
    x.potongan = []
    x.urutan = 0
    x.akumulasi = 0
    x.rantai = Promise.resolve()
    x.sesiId = `${mulaiMs}-${Math.random().toString(36).slice(2, 8)}`
    try {
      await buatSesi({ id: x.sesiId, mulai: mulaiMs, mime: format.mime, jenis: format.jenis, ekstensi: format.ekstensi, mikrofon: label })
      setCadangan('aktif')
    } catch {
      setCadangan('tidak_tersedia') // tetap merekam di memori; pengguna diberi tahu
    }
    let rec
    try {
      rec = new window.MediaRecorder(stream, { mimeType: format.mime, audioBitsPerSecond: BITRATE_AUDIO })
    } catch (e) {
      tutupMikrofon()
      setGalat(`Perekaman tidak bisa dimulai (${e.name}: ${e.message}).`)
      return setTahap('siap')
    }
    x.recorder = rec
    x.format = format
    setJumlahTersimpan(0)
    rec.ondataavailable = (ev) => {
      if (!ev.data?.size) return
      x.potongan.push(ev.data)
      const urutan = ++x.urutan
      const durasi = durasiDari(x)
      x.rantai = x.rantai
        .then(() => simpanPotongan(x.sesiId, urutan, ev.data, durasi))
        .then(() => setJumlahTersimpan(urutan))
        .catch(() => setCadangan('tidak_tersedia'))
    }
    rec.onstop = async () => {
      // Bisa berhenti sendiri (mikrofon dicabut): hitung durasi di sini juga
      x.akumulasi = durasiDari(x)
      x.mulaiBagian = null
      const durasi = x.akumulasi
      setDurasiMs(durasi)
      await x.rantai // tunggu semua potongan tersimpan sebelum rekaman dianggap selesai
      const blob = new Blob(x.potongan, { type: format.jenis })
      await perbaruiSesi(x.sesiId, { status: 'selesai', durasi_ms: durasi }).catch(() => {})
      tutupMikrofon()
      lepasLayar()
      setLayar('mati')
      setHasil({ blob, url: URL.createObjectURL(blob), jenis: format.jenis, ekstensi: format.ekstensi, durasiMs: durasi, sesiId: x.sesiId, mulai: mulaiMs })
      setTahap('selesai')
      segarkanTertunda()
    }
    rec.onerror = (ev) => {
      setGalat(`Perekaman terhenti karena galat browser (${ev.error?.name || 'Error'}). Bagian yang sudah terekam disimpan.`)
      x.berhenti?.()
    }
    rec.start(JEDA_SIMPAN_MS)
    x.mulaiBagian = performance.now()
    setDurasiMs(0)
    setPratinjau(false)
    setTahap('merekam')
    tahanLayar()
  }, [bukaMikrofon, lepasLayar, perangkat, perangkatId, segarkanTertunda, tahanLayar, tutupMikrofon])

  const jeda = useCallback(() => {
    const x = r.current
    if (x.recorder?.state !== 'recording') return
    x.recorder.pause()
    x.akumulasi = durasiDari(x)
    x.mulaiBagian = null
    x.recorder.requestData() // bagian sebelum jeda langsung disimpan
    setDurasiMs(x.akumulasi)
    setTahap('jeda')
  }, [])

  const lanjut = useCallback(() => {
    const x = r.current
    if (x.recorder?.state !== 'paused') return
    x.recorder.resume()
    x.mulaiBagian = performance.now()
    setTahap('merekam')
  }, [])

  const berhenti = useCallback(() => {
    const x = r.current
    if (!x.recorder || x.recorder.state === 'inactive') return
    x.akumulasi = durasiDari(x)
    x.mulaiBagian = null
    setDurasiMs(x.akumulasi)
    setTahap('menyimpan')
    x.recorder.stop()
  }, [])
  useEffect(() => {
    r.current.berhenti = berhenti
  }, [berhenti])

  // Durasi berjalan
  useEffect(() => {
    if (tahap !== 'merekam') return
    const t = setInterval(() => setDurasiMs(durasiDari(r.current)), 250)
    return () => clearInterval(t)
  }, [tahap])

  // Selama merekam: peringatan sebelum menutup tab, simpan potongan saat tab disembunyikan/ditutup,
  // dan minta ulang penahan layar ketika tab kembali terlihat (browser melepasnya saat tab tersembunyi)
  useEffect(() => {
    if (!SEDANG_MEREKAM.includes(tahap)) return
    const sebelumTutup = (e) => {
      e.preventDefault()
      e.returnValue = ''
    }
    const simpanSekarang = () => {
      if (r.current.recorder?.state === 'recording') r.current.recorder.requestData()
    }
    const terlihat = () => {
      if (document.visibilityState === 'hidden') simpanSekarang()
      else if (!r.current.kunci && ['merekam', 'jeda'].includes(tahapRef.current)) tahanLayar()
    }
    window.addEventListener('beforeunload', sebelumTutup)
    window.addEventListener('pagehide', simpanSekarang)
    document.addEventListener('visibilitychange', terlihat)
    return () => {
      window.removeEventListener('beforeunload', sebelumTutup)
      window.removeEventListener('pagehide', simpanSekarang)
      document.removeEventListener('visibilitychange', terlihat)
    }
  }, [tahap, tahanLayar])

  // Klik tautan di dalam aplikasi (menu, daftar rapat) saat merekam: minta konfirmasi dulu.
  // BrowserRouter tidak punya useBlocker, jadi klik dicegat di fase capture sebelum Link React Router.
  useEffect(() => {
    if (!['merekam', 'jeda'].includes(tahap)) return
    const tautan = (e) => {
      const a = e.target.closest?.('a[href]')
      if (!a || a.target === '_blank' || e.defaultPrevented) return
      if (!window.confirm(PESAN_PINDAH)) {
        e.preventDefault()
        e.stopPropagation()
      }
    }
    document.addEventListener('click', tautan, true)
    return () => document.removeEventListener('click', tautan, true)
  }, [tahap])

  // Komponen dilepas (pindah halaman): hentikan rekaman. Potongan yang sudah ada tetap di IndexedDB
  // dan ditawarkan untuk dipulihkan saat halaman daftar rapat dibuka lagi.
  useEffect(
    () => () => {
      const x = r.current
      if (x.recorder && x.recorder.state !== 'inactive') {
        x.recorder.stop()
      } else {
        tutupMikrofon()
      }
      lepasLayar()
    },
    [lepasLayar, tutupMikrofon],
  )

  const hentikanPratinjau = useCallback(() => {
    if (tahapRef.current === 'siap') tutupMikrofon()
  }, [tutupMikrofon])

  const aturUlang = useCallback(() => {
    if (hasil?.url) URL.revokeObjectURL(hasil.url)
    setHasil(null)
    setDurasiMs(0)
    setJumlahTersimpan(0)
    setTerputus(false)
    setTahap('siap')
  }, [hasil])

  // Buang rekaman yang sedang ditinjau (dihapus juga dari IndexedDB)
  const buang = useCallback(async () => {
    if (hasil?.sesiId) await hapusSesi(hasil.sesiId).catch(() => {})
    aturUlang()
    segarkanTertunda()
  }, [aturUlang, hasil, segarkanTertunda])

  const buangTertunda = useCallback(
    async (id) => {
      await hapusSesi(id).catch(() => {})
      segarkanTertunda()
    },
    [segarkanTertunda],
  )

  const pulihkan = useCallback(
    async (sesi) => {
      setGalat('')
      try {
        const blob = await ambilBerkas(sesi)
        if (hasil?.url) URL.revokeObjectURL(hasil.url)
        setHasil({ blob, url: URL.createObjectURL(blob), jenis: sesi.jenis, ekstensi: sesi.ekstensi, durasiMs: sesi.durasi_ms, sesiId: sesi.id, mulai: sesi.mulai, dipulihkan: true })
        setDurasiMs(sesi.durasi_ms)
        setTahap('selesai')
      } catch (e) {
        setGalat(`Rekaman tidak bisa dipulihkan (${e.name || 'Error'}: ${e.message}).`)
      }
    },
    [hasil],
  )

  // Setelah berhasil diunggah: salinan di browser tidak diperlukan lagi
  const selesaiUnggah = useCallback(async () => {
    if (hasil?.sesiId) await hapusSesi(hasil.sesiId).catch(() => {})
  }, [hasil])

  return {
    masalah, tahap, galat, setGalat, perangkat, perangkatId, pilihPerangkat, pratinjau, cekMikrofon, hentikanPratinjau,
    durasiMs, layar, cadangan, jumlahTersimpan, mikrofonAktif, terputus, hasil, tertunda, bacaLevel,
    mulai, jeda, lanjut, berhenti, buang, aturUlang, pulihkan, buangTertunda, selesaiUnggah,
    sedangMerekam: SEDANG_MEREKAM.includes(tahap),
  }
}
