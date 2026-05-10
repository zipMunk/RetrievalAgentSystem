'use client'

import { useEffect, useMemo, useRef, useState } from 'react'
import Link from 'next/link'
import { FolderPlusIcon, TrashIcon, ArrowUpTrayIcon, ServerStackIcon } from '@heroicons/react/24/outline'
import Button from '@/app/components/base/button'
import AutoHeightTextarea from '@/app/components/base/auto-height-textarea'
import Header from '@/app/components/header'
import Toast from '@/app/components/base/toast'
import DataSetIcon from '@/app/components/base/icons/public/data-set'
import {
  createKnowledgeBase,
  deleteKnowledgeBase,
  fetchKnowledgeBaseUploadTask,
  ingestKnowledgeBaseDirectory,
  listKnowledgeBases,
  uploadKnowledgeBaseFiles,
} from '@/service'
import type { PrivateKnowledgeBase } from '@/types/app'

const acceptedExtensions = '.md,.txt,.pdf'

type UploadStageKey = 'queued' | 'uploading' | 'upload_received' | 'validating' | 'parsing' | 'chunking' | 'embedding' | 'indexing' | 'done' | 'error'

interface UploadProgressState {
  knowledgeBaseId: string
  stage: UploadStageKey
  percent: number
  fileCount: number
  fileNames: string[]
  message: string
  detail?: string
  result?: {
    loadedFiles?: number
    documentCount?: number
    chunkCount?: number
  }
}

const uploadStageDefinitions: Array<{
  key: Exclude<UploadStageKey, 'done' | 'error'>
  label: string
  description: string
}> = [
  { key: 'queued', label: '准备', description: '浏览器准备文件' },
  { key: 'uploading', label: '上传文件', description: '发送到前端代理' },
  { key: 'upload_received', label: '后端接收', description: '文件进入任务队列' },
  { key: 'validating', label: '校验文件', description: '检查格式和 PDF 文件头' },
  { key: 'parsing', label: '解析文档', description: '提取标题与正文' },
  { key: 'chunking', label: '文本切分', description: '生成检索片段' },
  { key: 'embedding', label: '生成向量', description: '加载模型并计算 embedding' },
  { key: 'indexing', label: '写入 Qdrant', description: '等待向量库确认' },
]

const stagePercentMap: Record<UploadStageKey, number> = {
  queued: 4,
  uploading: 12,
  upload_received: 18,
  validating: 24,
  parsing: 36,
  chunking: 52,
  embedding: 74,
  indexing: 90,
  done: 100,
  error: 100,
}

const getUploadStageIndex = (stage: UploadStageKey) => {
  if (stage === 'done') {
    return uploadStageDefinitions.length
  }

  return uploadStageDefinitions.findIndex(item => item.key === stage)
}

const UploadProgressPanel = ({ progress }: { progress: UploadProgressState }) => {
  const isDone = progress.stage === 'done'
  const isError = progress.stage === 'error'
  const currentStageIndex = isError
    ? uploadStageDefinitions.length - 1
    : getUploadStageIndex(progress.stage)
  const percent = Math.max(0, Math.min(100, progress.percent))

  return (
    <div className={`mt-4 overflow-hidden rounded-2xl border p-4 ${isError ? 'border-red-200 bg-red-50/80' : 'border-primary-100 bg-gradient-to-br from-primary-50/90 via-white to-cyan-50/80'}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="text-sm font-semibold text-gray-900">文档处理进度</div>
          <div className="mt-1 text-xs leading-5 text-gray-600">{progress.message}</div>
        </div>
        <div className={`rounded-full px-3 py-1 text-sm font-semibold ${isError ? 'bg-red-100 text-red-700' : isDone ? 'bg-emerald-100 text-emerald-700' : 'bg-white text-primary-700 shadow-sm'}`}>
          {percent}%
        </div>
      </div>

      <div className="mt-4 h-2 overflow-hidden rounded-full bg-white shadow-inner">
        <div
          className={`h-full rounded-full transition-all duration-500 ${isError ? 'bg-red-500' : isDone ? 'bg-emerald-500' : 'bg-gradient-to-r from-primary-500 via-cyan-500 to-emerald-400'}`}
          style={{ width: `${percent}%` }}
        />
      </div>

      <div className="mt-4 grid gap-2 sm:grid-cols-3">
        {uploadStageDefinitions.map((stage, index) => {
          const completed = isDone || index < currentStageIndex
          const active = !isDone && !isError && index === currentStageIndex
          const failed = isError && index === currentStageIndex

          return (
            <div
              key={stage.key}
              className={`rounded-xl border px-3 py-2 transition ${completed
                ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                : active
                  ? 'border-primary-200 bg-white text-primary-800 shadow-sm'
                  : failed
                    ? 'border-red-200 bg-white text-red-700 shadow-sm'
                    : 'border-gray-100 bg-white/70 text-gray-500'
              }`}
            >
              <div className="flex items-center gap-2 text-xs font-semibold">
                <span className={`h-2 w-2 rounded-full ${completed ? 'bg-emerald-500' : active ? 'bg-primary-500' : failed ? 'bg-red-500' : 'bg-gray-300'}`} />
                {stage.label}
              </div>
              <div className="mt-1 text-[11px] leading-4 opacity-80">{stage.description}</div>
            </div>
          )
        })}
      </div>

      <div className="mt-4 rounded-xl border border-white/80 bg-white/70 p-3">
        <div className="text-xs font-medium text-gray-700">本次文件</div>
        <div className="mt-2 flex flex-wrap gap-2">
          {progress.fileNames.map(fileName => (
            <span key={fileName} className="max-w-full truncate rounded-full bg-gray-100 px-2.5 py-1 text-xs text-gray-600">
              {fileName}
            </span>
          ))}
        </div>
      </div>

      {progress.result && (
        <div className="mt-3 grid gap-2 text-xs sm:grid-cols-3">
          <div className="rounded-xl bg-white/80 p-3 text-gray-600">
            已处理文档 <span className="font-semibold text-gray-900">{progress.result.loadedFiles ?? progress.fileCount}</span>
          </div>
          <div className="rounded-xl bg-white/80 p-3 text-gray-600">
            新增文档 <span className="font-semibold text-gray-900">{progress.result.documentCount ?? '-'}</span>
          </div>
          <div className="rounded-xl bg-white/80 p-3 text-gray-600">
            检索切片 <span className="font-semibold text-gray-900">{progress.result.chunkCount ?? '-'}</span>
          </div>
        </div>
      )}

      {progress.detail && (
        <div className="mt-3 rounded-xl border border-red-100 bg-white/80 p-3 text-xs leading-5 text-red-700">
          {progress.detail}
        </div>
      )}
    </div>
  )
}

const formatDate = (value?: string | null) => {
  if (!value) {
    return '尚未导入'
  }

  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value
  }

  return date.toLocaleString('zh-CN')
}

const formatStatus = (status?: string | null) => {
  const statusMap: Record<string, string> = {
    active: '启用中',
    archived: '已归档',
    deleted: '已删除',
  }

  if (!status) {
    return '未知状态'
  }

  return statusMap[status] || status
}

const KnowledgeBasesPage = () => {
  const [items, setItems] = useState<PrivateKnowledgeBase[]>([])
  const [loading, setLoading] = useState(true)
  const [creating, setCreating] = useState(false)
  const [uploadingId, setUploadingId] = useState('')
  const [uploadProgress, setUploadProgress] = useState<UploadProgressState | null>(null)
  const [ingestingId, setIngestingId] = useState('')
  const [deletingId, setDeletingId] = useState('')
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [directoryMap, setDirectoryMap] = useState<Record<string, string>>({})
  const { notify } = Toast
  const uploadPollTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const uploadPollStoppedRef = useRef(false)

  const clearUploadPolling = () => {
    uploadPollStoppedRef.current = true
    if (uploadPollTimerRef.current) {
      clearTimeout(uploadPollTimerRef.current)
      uploadPollTimerRef.current = null
    }
  }

  const normalizeUploadStage = (stage?: string, status?: string): UploadStageKey => {
    if (status === 'succeeded') {
      return 'done'
    }
    if (status === 'failed') {
      return 'error'
    }
    if (stage && stage in stagePercentMap) {
      return stage as UploadStageKey
    }
    return 'queued'
  }

  const applyUploadTaskProgress = (
    knowledgeBaseId: string,
    task: Awaited<ReturnType<typeof fetchKnowledgeBaseUploadTask>>['task'],
  ) => {
    const stage = normalizeUploadStage(task.stage, task.status)
    setUploadProgress(prev => ({
      knowledgeBaseId,
      stage,
      percent: Math.max(prev?.knowledgeBaseId === knowledgeBaseId ? prev.percent : 0, task.percent ?? stagePercentMap[stage]),
      fileCount: task.file_count,
      fileNames: task.file_names || prev?.fileNames || [],
      message: task.message || '后端正在处理上传任务。',
      detail: task.detail || undefined,
      result: task.result
        ? {
          loadedFiles: task.result.loaded_files,
          documentCount: task.result.document_count,
          chunkCount: task.result.chunk_count,
        }
        : undefined,
    }))
  }

  const pollUploadTask = async (knowledgeBaseId: string, taskId: string) => {
    if (uploadPollStoppedRef.current) {
      return
    }

    try {
      const payload = await fetchKnowledgeBaseUploadTask(knowledgeBaseId, taskId)
      applyUploadTaskProgress(knowledgeBaseId, payload.task)

      if (payload.task.status === 'succeeded') {
        clearUploadPolling()
        setUploadingId('')
        await refreshKnowledgeBases()
        notify({ type: 'success', message: '文档入库已完成' })
        return
      }

      if (payload.task.status === 'failed') {
        clearUploadPolling()
        setUploadingId('')
        notify({ type: 'error', message: payload.task.detail || '文档处理失败' })
        return
      }
    }
    catch (error) {
      const message = error instanceof Error ? error.message : '获取上传进度失败'
      setUploadProgress(prev => prev
        ? {
          ...prev,
          stage: 'error',
          percent: Math.max(prev.percent, stagePercentMap.error),
          message: '无法获取后端处理进度',
          detail: message,
        }
        : prev)
      clearUploadPolling()
      setUploadingId('')
      notify({ type: 'error', message })
      return
    }

    uploadPollTimerRef.current = setTimeout(() => {
      pollUploadTask(knowledgeBaseId, taskId)
    }, 400)
  }

  const refreshKnowledgeBases = async () => {
    setLoading(true)
    try {
      const payload = await listKnowledgeBases()
      setItems(payload.items || [])
    }
    catch (error) {
      const message = error instanceof Error ? error.message : '加载知识库失败'
      notify({ type: 'error', message })
    }
    finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    refreshKnowledgeBases()

    return () => {
      clearUploadPolling()
    }
  }, [])

  const totalChunks = useMemo(() => items.reduce((sum, item) => sum + item.chunk_count, 0), [items])
  const totalDocuments = useMemo(() => items.reduce((sum, item) => sum + item.document_count, 0), [items])

  const handleCreate = async () => {
    if (!name.trim()) {
      notify({ type: 'error', message: '请输入知识库名称' })
      return
    }

    setCreating(true)
    try {
      await createKnowledgeBase(name.trim(), description.trim())
      setName('')
      setDescription('')
      await refreshKnowledgeBases()
      notify({ type: 'success', message: '知识库已创建' })
    }
    catch (error) {
      const message = error instanceof Error ? error.message : '创建知识库失败'
      notify({ type: 'error', message })
    }
    finally {
      setCreating(false)
    }
  }

  const handleUpload = async (knowledgeBaseId: string, fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) {
      return
    }

    const files = Array.from(fileList)
    const fileNames = files.map(file => file.name)
    setUploadingId(knowledgeBaseId)
    clearUploadPolling()
    uploadPollStoppedRef.current = false
    setUploadProgress({
      knowledgeBaseId,
      stage: 'queued',
      percent: stagePercentMap.queued,
      fileCount: files.length,
      fileNames,
      message: `已选择 ${files.length} 个文件，正在准备上传。`,
    })

    try {
      const result = await uploadKnowledgeBaseFiles(knowledgeBaseId, files, {
        onUploadProgress: (progress) => {
          const mappedPercent = Math.min(stagePercentMap.upload_received - 1, Math.max(stagePercentMap.uploading, Math.round(8 + progress.percent * 0.09)))

          setUploadProgress((prev) => {
            if (!prev || prev.knowledgeBaseId !== knowledgeBaseId || prev.stage === 'done' || prev.stage === 'error') {
              return prev
            }

            return {
              ...prev,
              stage: 'uploading',
              percent: Math.max(prev.percent, mappedPercent),
              message: progress.total
                ? `正在上传文件：${progress.percent}%`
                : '正在上传文件，等待浏览器返回上传大小。',
            }
          })
        },
      })
      const task = result.task
      const taskId = result.task_id || task?.id
      if (!task || !taskId) {
        throw new Error('后端未返回上传任务 ID')
      }

      applyUploadTaskProgress(knowledgeBaseId, task)
      pollUploadTask(knowledgeBaseId, taskId)
    }
    catch (error) {
      const message = error instanceof Error ? error.message : '上传文件失败'
      clearUploadPolling()
      setUploadProgress(prev => ({
        knowledgeBaseId,
        stage: 'error',
        percent: prev?.knowledgeBaseId === knowledgeBaseId ? Math.max(prev.percent, 8) : stagePercentMap.error,
        fileCount: files.length,
        fileNames,
        message: '文档处理失败',
        detail: message,
      }))
      notify({ type: 'error', message })
      setUploadingId('')
    }
  }

  const handleDirectoryIngest = async (knowledgeBaseId: string) => {
    const sourceDir = (directoryMap[knowledgeBaseId] || '').trim()
    if (!sourceDir) {
      notify({ type: 'error', message: '请输入后端本地目录路径' })
      return
    }

    setIngestingId(knowledgeBaseId)
    try {
      await ingestKnowledgeBaseDirectory(knowledgeBaseId, sourceDir)
      await refreshKnowledgeBases()
      notify({ type: 'success', message: '目录导入已完成' })
    }
    catch (error) {
      const message = error instanceof Error ? error.message : '导入目录失败'
      notify({ type: 'error', message })
    }
    finally {
      setIngestingId('')
    }
  }

  const handleDelete = async (knowledgeBaseId: string) => {
    setDeletingId(knowledgeBaseId)
    try {
      await deleteKnowledgeBase(knowledgeBaseId)
      await refreshKnowledgeBases()
      notify({ type: 'success', message: '知识库已删除' })
    }
    catch (error) {
      const message = error instanceof Error ? error.message : '删除知识库失败'
      notify({ type: 'error', message })
    }
    finally {
      setDeletingId('')
    }
  }

  return (
    <div className="flex h-full flex-col bg-[#f5f7fb] text-gray-900">
      <Header title="私有知识库" />
      <div className="flex-1 overflow-y-auto">
        <div className="mx-auto flex w-full max-w-7xl flex-col gap-6 px-4 py-6 md:px-6 lg:px-8">
          <div className="grid gap-4 md:grid-cols-3">
            <div className="rounded-2xl border border-white/70 bg-white p-5 shadow-sm">
              <div className="text-xs uppercase tracking-[0.2em] text-gray-400">知识库数量</div>
              <div className="mt-3 text-3xl font-semibold text-gray-900">{items.length}</div>
            </div>
            <div className="rounded-2xl border border-white/70 bg-white p-5 shadow-sm">
              <div className="text-xs uppercase tracking-[0.2em] text-gray-400">文档数量</div>
              <div className="mt-3 text-3xl font-semibold text-gray-900">{totalDocuments}</div>
            </div>
            <div className="rounded-2xl border border-white/70 bg-white p-5 shadow-sm">
              <div className="text-xs uppercase tracking-[0.2em] text-gray-400">切片数量</div>
              <div className="mt-3 text-3xl font-semibold text-gray-900">{totalChunks}</div>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-[360px_minmax(0,1fr)]">
            <section className="rounded-3xl border border-white/70 bg-white p-5 shadow-sm">
              <div className="flex items-center gap-3">
                <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-primary-50 text-primary-600">
                  <FolderPlusIcon className="h-5 w-5" />
                </div>
                <div>
                  <div className="text-lg font-semibold">建立知识库</div>
                  <div className="text-sm text-gray-500">创建独立的私有集合，用于本地文档导入与检索。</div>
                </div>
              </div>

              <div className="mt-5 space-y-4">
                <div>
                  <label className="mb-2 block text-sm font-medium text-gray-700">知识库名称</label>
                  <input
                    className="w-full rounded-xl border border-gray-200 bg-gray-50 px-3 py-2 text-sm outline-none transition focus:border-primary-300 focus:bg-white"
                    value={name}
                    onChange={e => setName(e.target.value)}
                    placeholder="例如：内部产品文档"
                  />
                </div>
                <div>
                  <label className="mb-2 block text-sm font-medium text-gray-700">知识库说明</label>
                  <AutoHeightTextarea
                    value={description}
                    onChange={e => setDescription(e.target.value)}
                    placeholder="说明该知识库的用途、负责人，以及应收录哪些文档。"
                    minHeight={96}
                    maxHeight={160}
                    className="w-full rounded-xl border border-gray-200 bg-gray-50 px-3 py-2 text-sm outline-none transition focus:border-primary-300 focus:bg-white"
                  />
                </div>
                <Button type="primary" className="w-full" loading={creating} onClick={handleCreate}>
                  建立知识库
                </Button>
                <div className="rounded-2xl border border-dashed border-gray-200 bg-gray-50 p-3 text-xs leading-5 text-gray-500">
                  支持导入格式：<span className="font-medium text-gray-700">Markdown（.md）</span>、<span className="font-medium text-gray-700">纯文本（.txt）</span> 和 <span className="font-medium text-gray-700">PDF（.pdf）</span>。
                </div>
              </div>
            </section>

            <section className="rounded-3xl border border-white/70 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <div className="text-lg font-semibold">知识库列表</div>
                  <div className="text-sm text-gray-500">管理独立知识集合，支持浏览器上传文件和后端本地目录导入两种方式。</div>
                </div>
                <Link href="/">
                  <Button type="link">返回对话</Button>
                </Link>
              </div>

              <div className="mt-5 space-y-4">
                {loading && (
                  <div className="rounded-2xl border border-gray-100 bg-gray-50 px-4 py-6 text-sm text-gray-500">正在加载知识库...</div>
                )}

                {!loading && items.length === 0 && (
                  <div className="rounded-2xl border border-dashed border-gray-200 bg-gray-50 px-4 py-10 text-center">
                    <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-white shadow-sm">
                      <DataSetIcon className="h-6 w-6 text-gray-500" />
                    </div>
                    <div className="mt-4 text-base font-medium text-gray-800">还没有私有知识库</div>
                    <div className="mt-1 text-sm text-gray-500">请先在左侧建立知识库，然后上传文件或导入后端本地目录。</div>
                  </div>
                )}

                {items.map((item) => {
                  const activeUploadProgress = uploadProgress?.knowledgeBaseId === item.id ? uploadProgress : null
                  const isUploadingThisItem = uploadingId === item.id
                  const isUploadingAnotherItem = Boolean(uploadingId && uploadingId !== item.id)

                  return (
                    <div key={item.id} className="rounded-2xl border border-gray-100 bg-gradient-to-br from-white to-gray-50 p-4 shadow-sm">
                      <div className="flex items-start justify-between gap-4">
                        <div>
                          <div className="flex items-center gap-2">
                            <div className="text-base font-semibold text-gray-900">{item.name}</div>
                            <span className="rounded-full bg-primary-50 px-2 py-0.5 text-[11px] font-medium tracking-wide text-primary-700">{formatStatus(item.status)}</span>
                          </div>
                          <div className="mt-1 text-sm text-gray-500">{item.description || '暂无说明。'}</div>
                        </div>
                        <div className="flex items-center gap-2">
                          <Button
                            className="!h-8 !px-3 text-xs"
                            loading={deletingId === item.id}
                            onClick={() => handleDelete(item.id)}
                          >
                            <TrashIcon className="mr-1 h-3.5 w-3.5" /> 删除
                          </Button>
                        </div>
                      </div>

                      <div className="mt-4 grid gap-3 sm:grid-cols-3">
                        <div className="rounded-xl border border-gray-100 bg-white p-3">
                          <div className="text-xs uppercase tracking-wide text-gray-400">集合名称</div>
                          <div className="mt-1 text-sm font-medium text-gray-800">{item.collection_name}</div>
                        </div>
                        <div className="rounded-xl border border-gray-100 bg-white p-3">
                          <div className="text-xs uppercase tracking-wide text-gray-400">文档 / 切片</div>
                          <div className="mt-1 text-sm font-medium text-gray-800">{item.document_count} / {item.chunk_count}</div>
                        </div>
                        <div className="rounded-xl border border-gray-100 bg-white p-3">
                          <div className="text-xs uppercase tracking-wide text-gray-400">最近导入</div>
                          <div className="mt-1 text-sm font-medium text-gray-800">{formatDate(item.last_ingested_at)}</div>
                        </div>
                      </div>

                      <div className="mt-4 grid gap-4 xl:grid-cols-[minmax(0,1fr)_320px]">
                        <div className="rounded-2xl border border-gray-100 bg-white p-4">
                          <div className="flex items-center gap-2 text-sm font-medium text-gray-800">
                            <ArrowUpTrayIcon className="h-4 w-4 text-primary-600" /> 上传私有文件
                          </div>
                          <div className="mt-1 text-xs text-gray-500">从当前设备选择一个或多个 .md / .txt / .pdf 文件，并直接导入知识库。</div>
                          <label
                            className={`mt-4 flex flex-col items-center justify-center rounded-2xl border border-dashed px-4 py-6 text-center transition ${isUploadingThisItem || isUploadingAnotherItem
                              ? 'cursor-not-allowed border-gray-200 bg-gray-50 text-gray-400'
                              : 'cursor-pointer border-primary-200 bg-primary-50/50 hover:border-primary-300 hover:bg-primary-50'
                            }`}
                          >
                            <ArrowUpTrayIcon className={`h-6 w-6 ${isUploadingThisItem || isUploadingAnotherItem ? 'text-gray-400' : 'text-primary-600'}`} />
                            <div className="mt-2 text-sm font-medium text-gray-800">{isUploadingThisItem ? '正在处理当前上传' : '选择文件并导入'}</div>
                            <div className="mt-1 text-xs text-gray-500">支持 Markdown、纯文本和 PDF</div>
                            <input
                              type="file"
                              accept={acceptedExtensions}
                              multiple
                              disabled={isUploadingThisItem || isUploadingAnotherItem}
                              className="hidden"
                              onChange={(e) => {
                                handleUpload(item.id, e.target.files)
                                e.currentTarget.value = ''
                              }}
                            />
                          </label>
                          {activeUploadProgress && (
                            <UploadProgressPanel progress={activeUploadProgress} />
                          )}
                        </div>

                        <div className="rounded-2xl border border-gray-100 bg-white p-4">
                          <div className="flex items-center gap-2 text-sm font-medium text-gray-800">
                            <ServerStackIcon className="h-4 w-4 text-primary-600" /> 导入本地目录
                          </div>
                          <div className="mt-1 text-xs text-gray-500">仅当文档已经位于后端机器上时使用此方式；浏览器本地文件请使用左侧上传面板。</div>
                          <input
                            className="mt-4 w-full rounded-xl border border-gray-200 bg-gray-50 px-3 py-2 text-sm outline-none transition focus:border-primary-300 focus:bg-white"
                            value={directoryMap[item.id] || ''}
                            onChange={e => setDirectoryMap(prev => ({ ...prev, [item.id]: e.target.value }))}
                            placeholder="例如：D:\\PrivateDocs\\Policies"
                          />
                          <Button
                            type="primary"
                            className="mt-3 w-full"
                            loading={ingestingId === item.id}
                            onClick={() => handleDirectoryIngest(item.id)}
                          >
                            导入目录
                          </Button>
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            </section>
          </div>
        </div>
      </div>
    </div>
  )
}

export default KnowledgeBasesPage
