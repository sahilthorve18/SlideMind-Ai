import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../services/api'
import { useApp } from '../context/AppContext'

export const ACCEPT = '.pdf,.docx,.pptx,.txt,.png,.jpg,.jpeg,.webp,.gif'
const MAX_FILES = 10

const isImage = (f) => (f.type || '').startsWith('image/') || /\.(png|jpe?g|webp|gif)$/i.test(f.name || '')
export const isAccepted = (f) => ACCEPT.split(',').some((ext) => (f.name || '').toLowerCase().endsWith(ext))

/* The files waiting in the composer. Each starts uploading at once (it also lands in My resources) and is sent with the
   next message. An item: { key, name, size, kind: 'image'|'document', status: 'uploading'|'ready'|'error', id, url, preview, error } */
export function useAttachments() {
  const { user, toast, openAuthModal } = useApp()
  const [items, setItems] = useState([])
  const itemsRef = useRef(items)
  itemsRef.current = items
  const previews = useRef(new Set())

  useEffect(() => () => previews.current.forEach((url) => URL.revokeObjectURL(url)), [])

  const upload = useCallback(
    async (file, item) => {
      const change = (values) => setItems((list) => list.map((x) => (x.key === item.key ? { ...x, ...values } : x)))
      try {
        const saved = item.kind === 'image' ? await api.uploadVisualAsset(file) : await api.upload(file)
        setItems((list) =>
          list.some((x) => x.id === saved.id && x.key !== item.key)
            ? list.filter((x) => x.key !== item.key) // the same file twice
            : list.map((x) => (x.key === item.key ? { ...x, status: 'ready', id: saved.id, url: saved.secure_url } : x))
        )
      } catch (e) {
        change({ status: 'error', error: e.message })
        toast(`${file.name}: ${e.message}`, 'error')
      }
    },
    [toast]
  )

  const start = useCallback(
    (files) => {
      const good = files.filter(isAccepted)
      if (good.length < files.length) toast('You can attach PDF, Word, PowerPoint, text and image files.', 'error')
      const room = MAX_FILES - itemsRef.current.length
      if (good.length > room) toast(`You can attach up to ${MAX_FILES} files to one message.`, 'error')
      const added = good.slice(0, Math.max(0, room)).map((file) => {
        const kind = isImage(file) ? 'image' : 'document'
        const preview = kind === 'image' ? URL.createObjectURL(file) : undefined
        if (preview) previews.current.add(preview)
        return { file, item: { key: crypto.randomUUID(), name: file.name, size: file.size, kind, preview, status: 'uploading' } }
      })
      setItems((list) => [...list, ...added.map((a) => a.item)])
      added.forEach((a) => upload(a.file, a.item))
    },
    [toast, upload]
  )

  const add = useCallback(
    (files) => {
      if (!files?.length) return
      if (user) start(files)
      else openAuthModal({ message: 'Sign in to attach files.', onSuccess: () => start(files) })
    },
    [user, start, openAuthModal]
  )

  const remove = useCallback((key) => setItems((list) => list.filter((x) => x.key !== key)), [])
  const clear = useCallback(() => setItems([]), [])
  // files of an earlier message, put back for editing it
  const replace = useCallback((sent) => setItems(sent.map((a) => ({ ...a, key: a.id, status: 'ready' }))), [])

  return { items, add, remove, clear, replace }
}
