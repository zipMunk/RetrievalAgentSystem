import type { FC } from 'react'
import React from 'react'
import {
  Bars3Icon,
  PencilSquareIcon,
} from '@heroicons/react/24/solid'
export interface IHeaderProps {
  title: string
  isMobile?: boolean
  onShowSideBar?: () => void
  onCreateNewChat?: () => void
}
const Header: FC<IHeaderProps> = ({
  title,
  isMobile,
  onShowSideBar,
  onCreateNewChat,
}) => {
  return (
    <div className="shrink-0 flex items-center justify-between h-16 px-4 border-b border-slate-200/70 bg-[rgba(248,252,250,0.86)] backdrop-blur-xl">
      {isMobile
        ? (
          <div
            className='flex items-center justify-center h-9 w-9 cursor-pointer rounded-2xl border border-slate-200 bg-white text-slate-600 shadow-sm'
            onClick={() => onShowSideBar?.()}
          >
            <Bars3Icon className="h-4 w-4" />
          </div>
        )
        : <div className='w-9' />}
      <div className='flex items-center gap-3'>
        <div className='relative flex h-10 w-10 items-center justify-center overflow-hidden rounded-2xl bg-slate-950 text-emerald-200 shadow-[0_12px_30px_rgba(15,23,42,0.18)]'>
          <div className='absolute inset-0 bg-[radial-gradient(circle_at_30%_20%,rgba(94,234,212,0.65),transparent_36%),radial-gradient(circle_at_70%_80%,rgba(45,212,191,0.35),transparent_42%)]' />
          <span className='relative text-lg font-black'>R</span>
        </div>
        <div>
          <div className="text-sm font-black tracking-[0.18em] text-slate-900">{title}</div>
          <div className='mt-0.5 text-[11px] font-medium tracking-[0.26em] text-emerald-700'>INTELLIGENT RETRIEVAL CONSOLE</div>
        </div>
      </div>
      {isMobile
        ? (
          <div className='flex items-center justify-center h-9 w-9 cursor-pointer rounded-2xl border border-slate-200 bg-white text-slate-600 shadow-sm' onClick={() => onCreateNewChat?.()} >
            <PencilSquareIcon className="h-4 w-4" />
          </div>)
        : (
          <div className='hidden items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-800 pc:flex'>
            <span className='h-2 w-2 rounded-full bg-emerald-500 shadow-[0_0_12px_rgba(16,185,129,0.8)]' />
            本地检索链路在线
          </div>
        )}
    </div>
  )
}

export default React.memo(Header)
