import { promptTemplate } from '@/config'

interface RetrievalRecord {
  content: string
  title: string
  score: number
  metadata?: Record<string, unknown>
}

interface RetrievalResponse {
  records?: RetrievalRecord[]
}

interface RetrieverResource {
  id: string
  content: string
  score: number
  document_name: string
  dataset_name: string
  data_source_type: string
}

const DEFAULT_BACKEND_URL = 'http://localhost:8000'
const DEFAULT_TOP_K = 5
const DEFAULT_SCORE_THRESHOLD = 0
const MAX_CONTEXT_RECORDS = 5
const MAX_CONTENT_CHARS = 1200

const normalizeRecordTitle = (record: RetrievalRecord, index: number) => {
  const title = record.title?.trim()
  return title || `Reference ${index + 1}`
}

const truncateContent = (content: string) => {
  if (content.length <= MAX_CONTENT_CHARS) {
    return content
  }

  return `${content.slice(0, MAX_CONTENT_CHARS)}...`
}

export const formatRetrievalContext = (records: RetrievalRecord[]) => {
  return records
    .slice(0, MAX_CONTEXT_RECORDS)
    .map((record, index) => {
      const title = normalizeRecordTitle(record, index)
      const score = Number.isFinite(record.score) ? record.score.toFixed(3) : 'n/a'
      const content = truncateContent(record.content.trim())
      return `[Reference ${index + 1} | title=${title} | score=${score}]\n${content}`
    })
    .join('\n\n---\n\n')
}

export const buildAugmentedQuery = (userQuery: string, records: RetrievalRecord[]) => {
  if (!records.length) {
    return userQuery
  }

  const contextBlock = formatRetrievalContext(records)
  return [
    promptTemplate,
    '',
    '[Retrieved Context Start]',
    contextBlock,
    '[Retrieved Context End]',
    '',
    '[User Question]',
    userQuery,
  ].join('\n')
}

export const buildRetrieverResources = (records: RetrievalRecord[]): RetrieverResource[] => {
  return records
    .slice(0, MAX_CONTEXT_RECORDS)
    .map((record, index) => ({
      id: `local-retrieval-${index + 1}`,
      content: truncateContent(record.content.trim()),
      score: Number.isFinite(record.score) ? record.score : 0,
      document_name: normalizeRecordTitle(record, index),
      dataset_name: String(record.metadata?.source || record.metadata?.category || 'Local Retrieval'),
      data_source_type: 'local-retrieval',
    }))
}

export const fetchRetrievalContext = async (query: string) => {
  const backendUrl = process.env.BACKEND_URL || DEFAULT_BACKEND_URL
  const topK = Number(process.env.RETRIEVAL_TOP_K || DEFAULT_TOP_K)
  const scoreThreshold = Number(process.env.RETRIEVAL_SCORE_THRESHOLD || DEFAULT_SCORE_THRESHOLD)

  const response = await fetch(`${backendUrl}/api/retrieval`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      query,
      retrieval_setting: {
        top_k: topK,
        score_threshold: scoreThreshold,
      },
    }),
  })

  if (!response.ok) {
    throw new Error(`Retrieval request failed with status ${response.status}`)
  }

  const payload = await response.json() as RetrievalResponse
  return payload.records || []
}
