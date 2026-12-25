import { useState } from 'react'
import { Loader2 } from 'lucide-react'
import Glyph from './Glyph'

const sizeLabel = (bytes) =>
  !bytes ? '' : bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`

function Attachment({ item, onRemove }) {
  const [broken, setBroken] = useState(false)
  const src = item.kind === 'image' && !broken ? item.preview || item.url : null
  const uploading = item.status === 'uploading'
  const failed = item.status === 'error'
  const type = (item.name || '').split('.').pop().toUpperCase()
  const detail = uploading ? 'Uploading' : failed ? 'Not uploaded' : [type, sizeLabel(item.size)].filter(Boolean).join(', ')

  return (
    <li
      title={failed ? item.error : item.name}
      className={`flex w-[13.5rem] max-w-full shrink-0 items-center gap-2.5 rounded-xl border p-1.5 ${
        failed ? 'border-red-400/40 bg-red-500/10' : 'border-white/[0.1] bg-white/[0.05]'
      }`}
    >
      <span className="relative flex h-10 w-10 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-white/[0.07] text-[#F28C28]">
        {src ? (
          <img src={src} alt="" onError={() => setBroken(true)} className="h-full w-full object-cover" />
        ) : (
          <Glyph name={failed ? 'alert' : 'file'} className={`text-[20px] ${failed ? 'text-red-300' : ''}`} />
        )}
        {uploading && (
          <span className="absolute inset-0 flex items-center justify-center bg-[#101114]/70">
            <Loader2 size={18} className="animate-spin text-[#F4E6D3]" aria-hidden="true" />
          </span>
        )}
      </span>
      <span className="min-w-0 flex-1 text-left">
        <span className="block truncate text-[13px] font-medium text-[#F4E6D3]">{item.name}</span>
        <span className={`block truncate text-xs ${failed ? 'text-red-300' : 'text-[#9A9BA1]'}`}>{detail}</span>
      </span>
      {onRemove && (
        <button
          type="button"
          onClick={() => onRemove(item.key)}
          aria-label={`Remove ${item.name}`}
          className="flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center rounded-lg text-[#9A9BA1] transition-colors hover:bg-white/[0.08] hover:text-[#F4E6D3]"
        >
          <Glyph name="close" className="text-[15px]" />
        </button>
      )}
    </li>
  )
}

/* Files in the composer (with a remove button) or on a sent message. */
export default function AttachmentList({ items, onRemove, className = '' }) {
  if (!items?.length) return null
  return (
    <ul aria-label="Attached files" className={`flex max-w-full gap-2 ${
        onRemove ? 'no-scrollbar overflow-x-auto sm:max-h-40 sm:flex-wrap sm:overflow-y-auto' : 'flex-wrap'
      } ${className}`}>
      {items.map((item) => (
        <Attachment key={item.key || item.id} item={item} onRemove={onRemove} />
      ))}
    </ul>
  )
}
