'use client'
import type { FC } from 'react'
import React, { useEffect, useRef } from 'react'
import cn from 'classnames'
import { useTranslation } from 'react-i18next'
import Textarea from 'rc-textarea'
import s from './style.module.css'
import Answer from './answer'
import Question from './question'
import type { FeedbackFunc } from './type'
import type { ChatItem, VisionFile, VisionSettings } from '@/types/app'
import { TransferMethod } from '@/types/app'
import Tooltip from '@/app/components/base/tooltip'
import Toast from '@/app/components/base/toast'
import ChatImageUploader from '@/app/components/base/image-uploader/chat-image-uploader'
import ImageList from '@/app/components/base/image-uploader/image-list'
import { useImageFiles } from '@/app/components/base/image-uploader/hooks'
import FileUploaderInAttachmentWrapper from '@/app/components/base/file-uploader-in-attachment'
import type { FileEntity, FileUpload } from '@/app/components/base/file-uploader-in-attachment/types'
import { getProcessedFiles } from '@/app/components/base/file-uploader-in-attachment/utils'
import { FileContextProvider } from '@/app/components/base/file-uploader-in-attachment/store'

export interface IChatProps {
  chatList: ChatItem[]
  /**
   * Whether to display the editing area and rating status
   */
  feedbackDisabled?: boolean
  /**
   * Whether to display the input area
   */
  isHideSendInput?: boolean
  onFeedback?: FeedbackFunc
  checkCanSend?: () => boolean
  onSend?: (message: string, files: VisionFile[]) => void
  useCurrentUserAvatar?: boolean
  isResponding?: boolean
  controlClearQuery?: number
  visionConfig?: VisionSettings
  fileConfig?: FileUpload
}

const Chat: FC<IChatProps> = ({
  chatList,
  feedbackDisabled = false,
  isHideSendInput = false,
  onFeedback,
  checkCanSend,
  onSend = () => { },
  useCurrentUserAvatar,
  isResponding,
  controlClearQuery,
  visionConfig,
  fileConfig,
}) => {
  const { t } = useTranslation()
  const { notify } = Toast
  const isUseInputMethod = useRef(false)

  const [query, setQuery] = React.useState('')
  const queryRef = useRef('')

  const handleContentChange = (e: any) => {
    const value = e.target.value
    setQuery(value)
    queryRef.current = value
  }

  const logError = (message: string) => {
    notify({ type: 'error', message, duration: 3000 })
  }

  const valid = () => {
    const query = queryRef.current
    if (!query || query.trim() === '') {
      logError(t('app.errorMessage.valueOfVarRequired'))
      return false
    }
    return true
  }

  useEffect(() => {
    if (controlClearQuery) {
      setQuery('')
      queryRef.current = ''
    }
  }, [controlClearQuery])
  const {
    files,
    onUpload,
    onRemove,
    onReUpload,
    onImageLinkLoadError,
    onImageLinkLoadSuccess,
    onClear,
  } = useImageFiles()

  const [attachmentFiles, setAttachmentFiles] = React.useState<FileEntity[]>([])

  const handleSend = () => {
    if (!valid() || (checkCanSend && !checkCanSend())) { return }
    const imageFiles: VisionFile[] = files.filter(file => file.progress !== -1).map(fileItem => ({
      type: 'image',
      transfer_method: fileItem.type,
      url: fileItem.url,
      upload_file_id: fileItem.fileId,
    }))
    const docAndOtherFiles: VisionFile[] = getProcessedFiles(attachmentFiles)
    const combinedFiles: VisionFile[] = [...imageFiles, ...docAndOtherFiles]
    onSend(queryRef.current, combinedFiles)
    if (!files.find(item => item.type === TransferMethod.local_file && !item.fileId)) {
      if (files.length) { onClear() }
      if (!isResponding) {
        setQuery('')
        queryRef.current = ''
      }
    }
    if (!attachmentFiles.find(item => item.transferMethod === TransferMethod.local_file && !item.uploadedId)) { setAttachmentFiles([]) }
  }

  const handleKeyUp = (e: any) => {
    if (e.code === 'Enter') {
      e.preventDefault()
      // prevent send message when using input method enter
      if (!e.shiftKey && !isUseInputMethod.current) { handleSend() }
    }
  }

  const handleKeyDown = (e: any) => {
    isUseInputMethod.current = e.nativeEvent.isComposing
    if (e.code === 'Enter' && !e.shiftKey) {
      const result = query.replace(/\n$/, '')
      setQuery(result)
      queryRef.current = result
      e.preventDefault()
    }
  }

  const suggestionClick = (suggestion: string) => {
    setQuery(suggestion)
    queryRef.current = suggestion
    handleSend()
  }

  const retrievalStarters = [
    '检索新上传 PDF 中的核心结论',
    '比较两个本地知识库中的定义差异',
    '基于证据回答 retrieval augmented generation meaning',
  ]

  return (
    <div className={cn(!feedbackDisabled && 'px-3.5', 'h-full')}>
      {/* Chat List */}
      <div className="h-full space-y-[30px] pt-6">
        {chatList.length === 0 && (
          <div className='mx-auto max-w-[860px] pt-8'>
            <div className='relative overflow-hidden rounded-[2rem] border border-white/80 bg-white/70 p-6 shadow-[0_24px_70px_rgba(15,23,42,0.08)] backdrop-blur-xl'>
              <div className='absolute -right-20 -top-20 h-48 w-48 rounded-full bg-emerald-200/40 blur-3xl' />
              <div className='absolute -bottom-24 left-10 h-44 w-44 rounded-full bg-cyan-200/40 blur-3xl' />
              <div className='relative'>
                <div className='inline-flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-bold text-slate-700'>
                  <span className='h-2 w-2 rounded-full bg-emerald-500 shadow-[0_0_12px_rgba(16,185,129,0.8)]' />
                  等待检索问题
                </div>
                <h2 className='mt-4 text-2xl font-black tracking-[-0.03em] text-slate-950'>从一个问题开始构建证据链</h2>
                <p className='mt-2 max-w-2xl text-sm leading-6 text-slate-600'>你可以直接提问，也可以先上传文档。系统会把问题、附件、召回证据和回答保存在当前本地会话中。</p>
                <div className='mt-5 grid gap-3 pc:grid-cols-3'>
                  {retrievalStarters.map((item) => (
                    <button
                      key={item}
                      type='button'
                      className='rounded-2xl border border-slate-200 bg-white/78 p-4 text-left text-sm font-semibold text-slate-700 shadow-sm transition hover:-translate-y-0.5 hover:border-emerald-300 hover:text-emerald-800 hover:shadow-md'
                      onClick={() => {
                        setQuery(item)
                        queryRef.current = item
                      }}
                    >
                      {item}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}
        {chatList.map((item) => {
          if (item.isAnswer) {
            const isLast = item.id === chatList[chatList.length - 1].id
            return <Answer
              key={item.id}
              item={item}
              feedbackDisabled={feedbackDisabled}
              onFeedback={onFeedback}
              isResponding={isResponding && isLast}
              suggestionClick={suggestionClick}
            />
          }
          return (
            <Question
              key={item.id}
              id={item.id}
              content={item.content}
              useCurrentUserAvatar={useCurrentUserAvatar}
              imgSrcs={(item.message_files && item.message_files?.length > 0) ? item.message_files.map(item => item.url) : []}
            />
          )
        })}
      </div>
      {
        !isHideSendInput && (
          <div className='fixed z-20 bottom-0 left-0 right-0 pc:left-[268px] tablet:left-[220px] mobile:left-0 px-3.5 pb-5 pt-10 bg-gradient-to-t from-[#eef5f1] via-[#eef5f1]/95 to-[#eef5f1]/0'>
            <div className='mx-auto pc:w-[860px] tablet:w-[794px] max-w-full'>
              <div className='rounded-[30px] border border-white/90 bg-white/88 shadow-[0_24px_75px_rgba(15,23,42,0.16)] ring-1 ring-emerald-900/[0.04] backdrop-blur-xl transition-shadow focus-within:border-emerald-300 focus-within:shadow-[0_28px_86px_rgba(15,118,110,0.2)]'>
                <FileContextProvider value={attachmentFiles} onChange={setAttachmentFiles}>
                  <div className='max-h-[260px] overflow-y-auto px-3 py-3'>
                    {
                      visionConfig?.enabled && files.length > 0 && (
                        <div className='mb-2 px-1'>
                          <ImageList
                            list={files}
                            onRemove={onRemove}
                            onReUpload={onReUpload}
                            onImageLinkLoadSuccess={onImageLinkLoadSuccess}
                            onImageLinkLoadError={onImageLinkLoadError}
                          />
                        </div>
                      )
                    }
                    {
                      fileConfig?.enabled && attachmentFiles.length > 0 && (
                        <div className='mb-2 rounded-2xl bg-gray-50 px-2 py-2'>
                          <FileUploaderInAttachmentWrapper
                            fileConfig={fileConfig}
                            compactListOnly
                          />
                        </div>
                      )
                    }
                    <div className='flex items-end gap-2'>
                      <div className='flex shrink-0 items-center gap-1 pb-1'>
                        {
                          fileConfig?.enabled && (
                            <div className={s.attachmentControl}>
                              <FileUploaderInAttachmentWrapper
                                fileConfig={fileConfig}
                                compact
                              />
                            </div>
                          )
                        }
                        {
                          visionConfig?.enabled && (
                            <div className={s.imageUploadControl}>
                              <ChatImageUploader
                                settings={visionConfig}
                                onUpload={onUpload}
                                disabled={files.length >= visionConfig.number_limits}
                              />
                            </div>
                          )
                        }
                      </div>
                      <Textarea
                        className='block min-h-[44px] flex-1 resize-none bg-transparent px-1 py-2 text-[15px] leading-6 text-slate-800 outline-none placeholder:text-slate-400'
                        value={query}
                        onChange={handleContentChange}
                        onKeyUp={handleKeyUp}
                        onKeyDown={handleKeyDown}
                        placeholder='输入检索问题，Enter 发送，Shift + Enter 换行'
                        autoSize={{ minRows: 1, maxRows: 6 }}
                      />
                      <div className='flex shrink-0 items-center gap-2 pb-1'>
                        <div className={`${s.count} hidden h-7 min-w-8 items-center justify-center rounded-full bg-emerald-50 px-2 text-xs font-semibold text-emerald-700 sm:flex`}>{query.trim().length}</div>
                        <Tooltip
                          selector='send-tip'
                          htmlContent={
                            <div>
                              <div>{t('common.operation.send')} Enter</div>
                              <div>{t('common.operation.lineBreak')} Shift Enter</div>
                            </div>
                          }
                        >
                          <button
                            type='button'
                            aria-label='发送消息'
                            className='flex h-9 w-9 items-center justify-center rounded-full bg-slate-950 text-emerald-100 shadow-sm transition hover:scale-105 hover:bg-emerald-900 disabled:cursor-not-allowed disabled:bg-slate-300'
                            onClick={handleSend}
                            disabled={!query.trim() || !!isResponding}
                          >
                            <span className='text-lg leading-none'>↑</span>
                          </button>
                        </Tooltip>
                      </div>
                    </div>
                  </div>
                </FileContextProvider>
                <div className='flex items-center justify-between border-t border-slate-100 px-4 py-2 text-[11px] text-slate-400'>
                  <span>左侧加号可上传文档或图片，文件会随当前检索问题一起发送。</span>
                  <span className='hidden font-semibold text-emerald-700 sm:inline'>Local KB first</span>
                </div>
              </div>
            </div>
          </div>
        )
      }
    </div>
  )
}

export default React.memo(Chat)
