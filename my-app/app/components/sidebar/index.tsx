import React, { useState } from 'react'
import type { FC } from 'react'
import Link from 'next/link'
import { useTranslation } from 'react-i18next'
import {
  ArrowDownTrayIcon,
  ChatBubbleOvalLeftEllipsisIcon,
  CircleStackIcon,
  MagnifyingGlassCircleIcon,
  PencilSquareIcon,
  TrashIcon,
} from '@heroicons/react/24/outline'
import { ChatBubbleOvalLeftEllipsisIcon as ChatBubbleOvalLeftEllipsisSolidIcon } from '@heroicons/react/24/solid'
import { deleteSession, exportSession } from '@/service'
import type { ConversationItem } from '@/types/app'

function classNames(...classes: any[]) {
  return classes.filter(Boolean).join(' ')
}

export interface ISidebarProps {
  copyRight: string
  currentId: string
  onCurrentIdChange: (id: string) => void
  list: ConversationItem[]
  /** Callback after a session is deleted */
  onSessionDeleted?: () => void
  onSessionRenamed?: () => void
}

const Sidebar: FC<ISidebarProps> = ({
  copyRight,
  currentId,
  onCurrentIdChange,
  list,
  onSessionDeleted,
  onSessionRenamed,
}) => {
  const { t } = useTranslation()
  // Track which item's export menu is open
  const [exportOpenId, setExportOpenId] = useState<string | null>(null)

  const handleDelete = async (e: React.MouseEvent, sessionId: string, sessionName: string) => {
    e.stopPropagation()
    if (!globalThis.confirm(`确定删除“${sessionName}”吗？此操作不可撤销。`)) { return }
    try {
      await deleteSession(sessionId)
      onSessionDeleted?.()
    }
    catch (err) {
      console.error('Failed to delete session:', err)
    }
  }

  const handleRename = async (e: React.MouseEvent, sessionId: string, sessionName: string) => {
    e.stopPropagation()
    const nextName = globalThis.prompt('重命名对话', sessionName)?.trim()
    if (!nextName || nextName === sessionName) { return }
    try {
      const response = await fetch(`/api/sessions/${sessionId}`, {
        method: 'PUT',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ title: nextName }),
      })
      if (!response.ok) {
        throw new Error('Rename failed')
      }
      onSessionRenamed?.()
    }
    catch (err) {
      console.error('Failed to rename session:', err)
    }
  }

  const handleExport = async (e: React.MouseEvent, sessionId: string, format: 'json' | 'markdown') => {
    e.stopPropagation()
    setExportOpenId(null)
    try {
      const response = await exportSession(sessionId, format)
      if (!response.ok) { throw new Error('Export failed') }
      const blob = await response.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      const session = list.find(s => s.id === sessionId)
      const safeName = (session?.name || 'chat').replace(/[^a-zA-Z0-9_\u4e00-\u9fff]/g, '_')
      a.download = `${safeName}.${format === 'json' ? 'json' : 'md'}`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      URL.revokeObjectURL(url)
    }
    catch (err) {
      console.error('Failed to export session:', err)
    }
  }

  const toggleExportMenu = (e: React.MouseEvent, sessionId: string) => {
    e.stopPropagation()
    setExportOpenId(exportOpenId === sessionId ? null : sessionId)
  }

  return (
    <div
      className="shrink-0 flex flex-col overflow-y-auto border-r border-slate-200/80 bg-[linear-gradient(180deg,#f8fffc_0%,#f1f7f4_48%,#eaf2ef_100%)] pc:w-[268px] tablet:w-[220px] mobile:w-[260px] tablet:h-[calc(100vh_-_4rem)] mobile:h-screen"
    >
      <div className='px-4 pb-3 pt-4'>
        <div className='rounded-[1.35rem] border border-emerald-200/80 bg-white/78 p-4 shadow-[0_18px_45px_rgba(15,23,42,0.08)] backdrop-blur'>
          <div className='flex items-center gap-3'>
            <div className='flex h-10 w-10 items-center justify-center rounded-2xl bg-slate-950 text-emerald-200'>
              <MagnifyingGlassCircleIcon className='h-6 w-6' />
            </div>
            <div>
              <div className='text-sm font-black tracking-[0.1em] text-slate-900'>检索工作台</div>
              <div className='mt-0.5 text-[11px] font-medium text-slate-500'>Local RAG Console</div>
            </div>
          </div>
          <div className='mt-4 grid grid-cols-3 gap-2 text-center'>
            <div className='rounded-2xl bg-emerald-50 px-2 py-2'>
              <div className='text-[13px] font-black text-emerald-800'>{list.length}</div>
              <div className='text-[10px] text-emerald-700'>会话</div>
            </div>
            <div className='rounded-2xl bg-slate-50 px-2 py-2'>
              <div className='text-[13px] font-black text-slate-800'>Qdrant</div>
              <div className='text-[10px] text-slate-500'>向量库</div>
            </div>
            <div className='rounded-2xl bg-cyan-50 px-2 py-2'>
              <div className='text-[13px] font-black text-cyan-800'>Dify</div>
              <div className='text-[10px] text-cyan-700'>编排</div>
            </div>
          </div>
        </div>
      </div>
      <div className="flex flex-shrink-0 px-4 pb-0">
        <button
          type="button"
          aria-label="新建检索对话"
          onClick={() => { onCurrentIdChange('-1') }}
          className="group flex h-11 w-full flex-shrink-0 items-center justify-start rounded-2xl border border-emerald-300 bg-slate-950 px-4 py-2 text-sm font-bold text-emerald-100 shadow-[0_12px_28px_rgba(15,23,42,0.16)] transition hover:bg-slate-800"
        >
          <PencilSquareIcon className="mr-2 h-4 w-4" /> {t('app.chat.newChat')}
        </button>
      </div>

      <nav className="mt-4 flex-1 space-y-2 px-4 pb-4 pt-0">
        <Link
          href="/knowledge-bases"
          className="mb-3 flex items-center rounded-2xl border border-white/80 bg-white/68 px-3 py-3 text-sm font-bold text-slate-700 shadow-sm transition hover:border-emerald-200 hover:bg-white hover:text-emerald-800"
        >
          <CircleStackIcon className="mr-3 h-5 w-5 flex-shrink-0 text-emerald-600" />
          本地知识库
        </Link>
        <div className='px-1 pb-1 text-[11px] font-bold uppercase tracking-[0.18em] text-slate-400'>检索会话</div>
        {list.map((item) => {
          const isCurrent = item.id === currentId
          const ItemIcon
            = isCurrent ? ChatBubbleOvalLeftEllipsisSolidIcon : ChatBubbleOvalLeftEllipsisIcon
          const isExportOpen = exportOpenId === item.id
          return (
            <div
              key={item.id}
              className="group relative"
            >
              <div
                onClick={() => onCurrentIdChange(item.id)}
                className={classNames(
                  isCurrent
                    ? 'border-emerald-300 bg-white text-emerald-800 shadow-[0_12px_30px_rgba(15,23,42,0.08)]'
                    : 'border-transparent text-slate-600 hover:border-white hover:bg-white/70 hover:text-slate-900',
                  'flex cursor-pointer items-center rounded-2xl border px-3 py-2.5 text-sm font-semibold transition',
                )}
              >
                <ItemIcon
                  className={classNames(
                    isCurrent
                      ? 'text-emerald-600'
                      : 'text-slate-400 group-hover:text-emerald-600',
                    'mr-3 h-5 w-5 flex-shrink-0',
                  )}
                  aria-hidden="true"
                />
                <span className="truncate flex-1">{item.name}</span>
                {/* Action buttons - visible on hover */}
                <span className="hidden group-hover:inline-flex items-center gap-0.5 ml-1 flex-shrink-0">
                  <button
                    type="button"
                    onClick={(e) => handleRename(e, item.id, item.name)}
                    className="p-1 rounded hover:bg-gray-200 text-gray-400 hover:text-gray-600"
                    title="重命名对话"
                    aria-label="重命名对话"
                  >
                    <PencilSquareIcon className="h-3.5 w-3.5" />
                  </button>
                  {/* Export button */}
                  <button
                    type="button"
                    onClick={(e) => toggleExportMenu(e, item.id)}
                    className="p-1 rounded hover:bg-gray-200 text-gray-400 hover:text-gray-600"
                    title="导出对话"
                    aria-label="导出对话"
                  >
                    <ArrowDownTrayIcon className="h-3.5 w-3.5" />
                  </button>
                  {/* Delete button */}
                  <button
                    type="button"
                    onClick={(e) => handleDelete(e, item.id, item.name)}
                    className="p-1 rounded hover:bg-red-100 text-gray-400 hover:text-red-500"
                    title="删除对话"
                    aria-label="删除对话"
                  >
                    <TrashIcon className="h-3.5 w-3.5" />
                  </button>
                </span>
              </div>
              {/* Export format dropdown */}
              {isExportOpen && (
                <div className="absolute right-2 top-8 z-10 bg-white border border-gray-200 rounded-md shadow-lg py-1 min-w-[100px]">
                  <button
                    type="button"
                    onClick={(e) => handleExport(e, item.id, 'json')}
                    className="block w-full text-left px-3 py-1.5 text-xs text-gray-700 hover:bg-gray-100"
                  >
                    JSON
                  </button>
                  <button
                    type="button"
                    onClick={(e) => handleExport(e, item.id, 'markdown')}
                    className="block w-full text-left px-3 py-1.5 text-xs text-gray-700 hover:bg-gray-100"
                  >
                    Markdown
                  </button>
                </div>
              )}
            </div>
          )
        })}
      </nav>
      <div className="flex flex-shrink-0 px-4 pb-4">
        <div className="w-full rounded-2xl border border-white/80 bg-white/55 px-3 py-3 text-[11px] font-medium text-slate-500">
          <div className='font-bold text-slate-700'>© {copyRight} {(new Date()).getFullYear()}</div>
          <div className='mt-1'>本地知识库 / 外部检索 / 会话恢复</div>
        </div>
      </div>
    </div>
  )
}

export default React.memo(Sidebar)
