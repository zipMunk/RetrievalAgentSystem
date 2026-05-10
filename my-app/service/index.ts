import type { IOnCompleted, IOnData, IOnError, IOnFile, IOnMessageEnd, IOnMessageReplace, IOnNodeFinished, IOnNodeStarted, IOnThought, IOnWorkflowFinished, IOnWorkflowStarted } from './base'
import { del, get, post, put, ssePost } from './base'
import type { Feedbacktype, PrivateKnowledgeBase, SessionDetail, SessionListItem, SessionMessageData } from '@/types/app'

export const sendChatMessage = async (
  body: Record<string, any>,
  {
    onData,
    onCompleted,
    onThought,
    onFile,
    onError,
    getAbortController,
    onMessageEnd,
    onMessageReplace,
    onWorkflowStarted,
    onNodeStarted,
    onNodeFinished,
    onWorkflowFinished,
  }: {
    onData: IOnData
    onCompleted: IOnCompleted
    onFile: IOnFile
    onThought: IOnThought
    onMessageEnd: IOnMessageEnd
    onMessageReplace: IOnMessageReplace
    onError: IOnError
    getAbortController?: (abortController: AbortController) => void
    onWorkflowStarted: IOnWorkflowStarted
    onNodeStarted: IOnNodeStarted
    onNodeFinished: IOnNodeFinished
    onWorkflowFinished: IOnWorkflowFinished
  },
) => {
  return ssePost('chat-messages', {
    body: {
      ...body,
      response_mode: 'streaming',
    },
  }, { onData, onCompleted, onThought, onFile, onError, getAbortController, onMessageEnd, onMessageReplace, onNodeStarted, onWorkflowStarted, onWorkflowFinished, onNodeFinished })
}

export const fetchConversations = async () => {
  return get('conversations', { params: { limit: 100, first_id: '' } })
}

export const fetchChatList = async (conversationId: string) => {
  return get('messages', { params: { conversation_id: conversationId, limit: 20, last_id: '' } })
}

// init value. wait for server update
export const fetchAppParams = async () => {
  return get('parameters')
}

export const updateFeedback = async ({ url, body }: { url: string, body: Feedbacktype }) => {
  return post(url, { body })
}

export const generationConversationName = async (id: string) => {
  return post(`conversations/${id}/name`, { body: { auto_generate: true } })
}

// Retrieval API - local backend integration
export const fetchRetrieval = async (query: string, topK: number = 10, scoreThreshold: number = 0.0) => {
  return post('retrieval', {
    body: {
      query,
      retrieval_setting: {
        top_k: topK,
        score_threshold: scoreThreshold,
      },
    },
  })
}

export const listKnowledgeBases = async (): Promise<{ items: PrivateKnowledgeBase[] }> => {
  return get('knowledge-bases')
}

export const createKnowledgeBase = async (name: string, description: string) => {
  const body = new FormData()
  body.append('name', name)
  body.append('description', description)

  return globalThis.fetch('/api/knowledge-bases', {
    method: 'POST',
    body,
    credentials: 'include',
  }).then(async (res) => {
    if (!res.ok) {
      const payload = await res.json().catch(() => ({}))
      throw new Error(payload.detail || '创建知识库失败')
    }
    return res.json()
  })
}

export interface KnowledgeBaseUploadProgress {
  loaded: number
  total?: number
  percent: number
}

export interface KnowledgeBaseUploadOptions {
  onUploadProgress?: (progress: KnowledgeBaseUploadProgress) => void
}

export interface KnowledgeBaseUploadTask {
  id: string
  knowledge_base_id: string
  file_count: number
  file_names: string[]
  stage: string
  percent: number
  message: string
  status: 'running' | 'succeeded' | 'failed' | string
  detail?: string | null
  result?: {
    loaded_files?: number
    document_count?: number
    chunk_count?: number
    knowledge_base?: PrivateKnowledgeBase
  } | null
}

export const uploadKnowledgeBaseFiles = async (
  knowledgeBaseId: string,
  files: File[],
  options?: KnowledgeBaseUploadOptions,
): Promise<{ task?: KnowledgeBaseUploadTask; task_id?: string }> => {
  const body = new FormData()
  files.forEach((file) => {
    body.append('files', file)
  })

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()

    xhr.open('POST', `/api/knowledge-bases/${knowledgeBaseId}/upload`)
    xhr.withCredentials = true

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        options?.onUploadProgress?.({
          loaded: event.loaded,
          total: event.total,
          percent: Math.round((event.loaded / event.total) * 100),
        })
        return
      }

      options?.onUploadProgress?.({
        loaded: event.loaded,
        percent: 0,
      })
    }

    xhr.onload = () => {
      const payloadText = xhr.responseText || '{}'
      let payload: any = {}

      try {
        payload = JSON.parse(payloadText)
      }
      catch {
        payload = { detail: payloadText }
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(payload)
        return
      }

      reject(new Error(payload.detail || '上传知识库文件失败'))
    }

    xhr.onerror = () => reject(new Error('上传知识库文件失败，请检查前后端服务是否可用'))
    xhr.onabort = () => reject(new Error('上传已取消'))

    xhr.send(body)
  })
}

export const fetchKnowledgeBaseUploadTask = async (
  knowledgeBaseId: string,
  taskId: string,
): Promise<{ task: KnowledgeBaseUploadTask }> => {
  return globalThis.fetch(`/api/knowledge-bases/${knowledgeBaseId}/upload-tasks/${taskId}`, {
    method: 'GET',
    credentials: 'include',
    cache: 'no-store',
  }).then(async (res) => {
    const payload = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(payload.detail || '获取上传进度失败')
    }
    return payload
  })
}

export const ingestKnowledgeBaseDirectory = async (knowledgeBaseId: string, sourceDir: string) => {
  const body = new FormData()
  body.append('source_dir', sourceDir)

  return globalThis.fetch(`/api/knowledge-bases/${knowledgeBaseId}/ingest`, {
    method: 'POST',
    body,
    credentials: 'include',
  }).then(async (res) => {
    if (!res.ok) {
      const payload = await res.json().catch(() => ({}))
      throw new Error(payload.detail || '导入目录失败')
    }
    return res.json()
  })
}

export const deleteKnowledgeBase = async (knowledgeBaseId: string) => {
  return globalThis.fetch(`/api/knowledge-bases/${knowledgeBaseId}`, {
    method: 'DELETE',
    credentials: 'include',
  }).then(async (res) => {
    if (!res.ok) {
      const payload = await res.json().catch(() => ({}))
      throw new Error(payload.detail || '删除知识库失败')
    }
    return res.json()
  })
}

// --- Local Session APIs ---

export const fetchSessions = async (): Promise<SessionListItem[]> => {
  const payload = await get('sessions') as { items?: SessionListItem[] }
  return payload.items || []
}

export const fetchSession = async (sessionId: string): Promise<SessionDetail> => {
  return get(`sessions/${sessionId}`)
}

export const createSession = async (name: string): Promise<SessionListItem> => {
  return post('sessions', { body: { title: name, name } })
}

export const updateSession = async (sessionId: string, payload: { title?: string; dify_conversation_id?: string | null }): Promise<SessionListItem> => {
  return put(`sessions/${sessionId}`, { body: payload })
}

export const deleteSession = async (sessionId: string): Promise<{ deleted: string }> => {
  return del(`sessions/${sessionId}`)
}

export const addMessageToSession = async (sessionId: string, payload: { role: string; content: string; dify_message_id?: string | null; metadata?: Record<string, any> }): Promise<SessionMessageData> => {
  return post(`sessions/${sessionId}/messages`, { body: { ...payload, conversation_id: sessionId } })
}

export const exportSession = async (sessionId: string, format: 'json' | 'markdown'): Promise<Response> => {
  const urlPrefix = '/api'
  const urlWithPrefix = `${urlPrefix}/sessions/${sessionId}/export?format=${format}`
  return globalThis.fetch(urlWithPrefix, {
    method: 'GET',
    credentials: 'include',
  })
}

export const mapSessionToConversationItem = (session: any) => ({
  id: session.id,
  name: session.title || session.name || '新对话',
  inputs: null,
  introduction: '',
  suggested_questions: [],
  dify_conversation_id: session.dify_conversation_id ?? null,
  message_count: session.message_count ?? 0,
  created_at: session.created_at,
  updated_at: session.updated_at,
})
