import { useCallback, useEffect, useRef, useState } from 'react'
import type { LocaleCode } from '../i18n'
import type { OrderPreview } from '../types'

export const SPEECH_LANG_MAP: Record<LocaleCode, string> = {
  en: 'en-IN',
  hi: 'hi-IN',
  kn: 'kn-IN',
  ta: 'ta-IN',
  te: 'te-IN',
  mr: 'mr-IN',
}

export type VoiceStatus = 'idle' | 'listening' | 'error' | 'denied'

interface SpeechRecognitionResultItem {
  readonly transcript: string
}

interface SpeechRecognitionResultLike {
  readonly length: number
  readonly isFinal: boolean
  [index: number]: SpeechRecognitionResultItem
}

interface SpeechRecognitionEventLike {
  readonly results: ArrayLike<SpeechRecognitionResultLike>
}

interface SpeechRecognitionErrorEventLike {
  readonly error: string
}

interface SpeechRecognitionLike {
  lang: string
  continuous: boolean
  interimResults: boolean
  maxAlternatives: number
  onstart: (() => void) | null
  onresult: ((ev: SpeechRecognitionEventLike) => void) | null
  onerror: ((ev: SpeechRecognitionErrorEventLike) => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
  abort: () => void
}

type SpeechRecognitionCtor = new () => SpeechRecognitionLike

function getSpeechRecognitionCtor(): SpeechRecognitionCtor | null {
  if (typeof window === 'undefined') return null
  const w = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor
    webkitSpeechRecognition?: SpeechRecognitionCtor
  }
  return w.SpeechRecognition || w.webkitSpeechRecognition || null
}

function getSpeechSynthesis(): SpeechSynthesis | null {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return null
  return window.speechSynthesis || null
}

/** Strip basic markdown symbols so speechSynthesis reads replies naturally. */
export function stripMarkdownForSpeech(text: string): string {
  return text
    .replace(/`([^`]+)`/g, '$1')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/\*([^*]+)\*/g, '$1')
    .replace(/^#{1,6}\s+/gm, '')
    .replace(/^[-*]\s+/gm, '')
    .replace(/₹/g, 'rupees ')
    .replace(/~(\d+)/g, 'about $1')
    .replace(/⚠️/g, 'Warning: ')
    .replace(/\s+/g, ' ')
    .trim()
}

/** Build a clear spoken summary of an order preview without ever placing the order. */
export function buildPreviewSpeechText(preview: OrderPreview): string {
  const itemPart = preview.items
    .map((i) => `${i.quantity} ${i.name}`)
    .join(', ')
  const hvNote = preview.high_value_required
    ? ' Warning: this order exceeds 2,000 rupees and requires extra confirmation.'
    : ''
  return (
    `Order preview from ${preview.restaurant_name}. ` +
    `${itemPart}. ` +
    `Total ${preview.total_amount} rupees, delivery about ${preview.eta_minutes} minutes.` +
    hvNote +
    ' Review it on screen and send yes to place this order.'
  )
}

interface UseVoiceOrderingOptions {
  locale: LocaleCode
  onTranscript: (text: string) => void
}

/**
 * Browser-only voice ordering hook (Web Speech API STT + speechSynthesis TTS).
 * - Never auto-sends transcripts or places orders.
 * - Starts muted by default (`muted = true`).
 * - Hides mic cleanly when SpeechRecognition is unavailable.
 */
export function useVoiceOrdering({ locale, onTranscript }: UseVoiceOrderingOptions) {
  const [sttSupported] = useState<boolean>(() => Boolean(getSpeechRecognitionCtor()))
  const [ttsSupported] = useState<boolean>(() => Boolean(getSpeechSynthesis()))
  const [muted, setMuted] = useState<boolean>(true)
  const [voiceStatus, setVoiceStatus] = useState<VoiceStatus>('idle')
  const [voiceMessage, setVoiceMessage] = useState<string>('')

  const recognitionRef = useRef<SpeechRecognitionLike | null>(null)
  const baseTextRef = useRef<string>('')
  const mutedRef = useRef<boolean>(true)
  const hadErrorRef = useRef<boolean>(false)
  const onTranscriptRef = useRef(onTranscript)

  useEffect(() => {
    onTranscriptRef.current = onTranscript
  }, [onTranscript])

  useEffect(() => {
    mutedRef.current = muted
  }, [muted])

  const stopSpeaking = useCallback(() => {
    const synth = getSpeechSynthesis()
    if (synth) {
      try {
        synth.cancel()
      } catch {
        // ignore browser cancel errors
      }
    }
  }, [])

  const speak = useCallback(
    (rawText: string) => {
      if (mutedRef.current) return
      const synth = getSpeechSynthesis()
      if (!synth || typeof SpeechSynthesisUtterance === 'undefined') return
      const cleaned = stripMarkdownForSpeech(rawText)
      if (!cleaned) return
      try {
        synth.cancel()
        const utt = new SpeechSynthesisUtterance(cleaned)
        utt.lang = SPEECH_LANG_MAP[locale] || 'en-IN'
        utt.rate = 1
        synth.speak(utt)
      } catch {
        // ignore synthesis errors so chat flow is never blocked
      }
    },
    [locale],
  )

  const stopListening = useCallback(() => {
    const rec = recognitionRef.current
    if (rec) {
      try {
        rec.stop()
      } catch {
        // ignore stop errors
      }
    }
    setVoiceStatus((prev) => (prev === 'listening' ? 'idle' : prev))
    setVoiceMessage((prev) => (prev.startsWith('Listening') ? '' : prev))
  }, [])

  const toggleListening = useCallback(
    (currentInput: string) => {
      const Ctor = getSpeechRecognitionCtor()
      if (!Ctor) return

      if (voiceStatus === 'listening') {
        stopListening()
        return
      }

      stopSpeaking()
      hadErrorRef.current = false
      baseTextRef.current = currentInput.trim()

      let rec: SpeechRecognitionLike
      try {
        rec = new Ctor()
      } catch {
        setVoiceStatus('error')
        setVoiceMessage('Voice input could not start. You can keep typing below.')
        return
      }

      const speechLang = SPEECH_LANG_MAP[locale] || 'en-IN'
      rec.lang = speechLang
      rec.continuous = false
      rec.interimResults = true
      rec.maxAlternatives = 1

      rec.onstart = () => {
        setVoiceStatus('listening')
        setVoiceMessage(`Listening (${speechLang})... review your text, then press Send.`)
      }

      rec.onresult = (ev) => {
        const parts: string[] = []
        for (let i = 0; i < ev.results.length; i++) {
          const item = ev.results[i]?.[0]?.transcript
          if (item) parts.push(item.trim())
        }
        const spoken = parts.join(' ').trim()
        if (!spoken) return
        const combined = baseTextRef.current ? `${baseTextRef.current} ${spoken}` : spoken
        onTranscriptRef.current(combined)
      }

      rec.onerror = (ev) => {
        hadErrorRef.current = true
        const code = ev?.error || 'unknown'
        if (code === 'not-allowed' || code === 'service-not-allowed') {
          setVoiceStatus('denied')
          setVoiceMessage(
            'Microphone permission denied. Allow mic access in browser settings, or keep typing below.',
          )
        } else if (code === 'no-speech') {
          setVoiceStatus('error')
          setVoiceMessage('No speech detected. Tap the mic to try again, or type your message.')
        } else if (code === 'audio-capture') {
          setVoiceStatus('error')
          setVoiceMessage('No microphone found. Check your audio device, or keep typing below.')
        } else if (code === 'network') {
          setVoiceStatus('error')
          setVoiceMessage('Speech recognition network error. Try again or type your message.')
        } else if (code === 'aborted') {
          hadErrorRef.current = false
          setVoiceStatus('idle')
          setVoiceMessage('')
        } else {
          setVoiceStatus('error')
          setVoiceMessage(`Voice input error (${code}). You can keep typing below.`)
        }
      }

      rec.onend = () => {
        recognitionRef.current = null
        if (!hadErrorRef.current) {
          setVoiceStatus('idle')
          setVoiceMessage('')
        }
      }

      recognitionRef.current = rec
      try {
        rec.start()
      } catch {
        recognitionRef.current = null
        setVoiceStatus('error')
        setVoiceMessage('Microphone is busy or unavailable. You can keep typing below.')
      }
    },
    [locale, stopListening, stopSpeaking, voiceStatus],
  )

  const toggleMute = useCallback(() => {
    setMuted((prev) => {
      const next = !prev
      mutedRef.current = next
      if (next) stopSpeaking()
      return next
    })
  }, [stopSpeaking])

  const clearVoiceError = useCallback(() => {
    if (voiceStatus === 'error' || voiceStatus === 'denied') {
      setVoiceStatus('idle')
      setVoiceMessage('')
    }
  }, [voiceStatus])

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.abort()
        } catch {
          // ignore
        }
      }
      stopSpeaking()
    }
  }, [stopSpeaking])

  return {
    sttSupported,
    ttsSupported,
    muted,
    voiceStatus,
    voiceMessage,
    listening: voiceStatus === 'listening',
    speechLang: SPEECH_LANG_MAP[locale] || 'en-IN',
    toggleListening,
    stopListening,
    toggleMute,
    speak,
    stopSpeaking,
    clearVoiceError,
  }
}
