import {
  AlertCircle, ArrowDown, ArrowUp, Box, Check, ChevronDown, ChevronUp, Copy, FileText, FileUp, Globe, History, ListChecks, Lock,
  MessageSquare, PanelLeft, PanelLeftClose, Paperclip, Pencil, Plus, RefreshCw, Search, SlidersHorizontal, Trash2, X,
} from 'lucide-react'

const GLYPHS = {
  add: Plus,
  alert: AlertCircle,
  'arrow-down': ArrowDown,
  'arrow-up': ArrowUp,
  attach: Paperclip,
  box: Box,
  chat: MessageSquare,
  check: Check,
  close: X,
  collapse: ChevronUp,
  copy: Copy,
  delete: Trash2,
  edit: Pencil,
  expand: ChevronDown,
  file: FileText,
  history: History,
  lock: Lock,
  outline: ListChecks,
  'panel-close': PanelLeftClose,
  'panel-open': PanelLeft,
  refresh: RefreshCw,
  search: Search,
  tune: SlidersHorizontal,
  upload: FileUp,
  web: Globe,
}

/* An icon as large as the text around it: size it with a text class, like text-[18px]. */
export default function Glyph({ name, className = '' }) {
  const Icon = GLYPHS[name]
  return <Icon size="1em" strokeWidth={1.75} aria-hidden="true" className={`inline-block shrink-0 align-middle ${className}`} />
}
