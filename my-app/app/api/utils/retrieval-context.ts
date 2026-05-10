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
const DEFAULT_MIN_CONTEXT_SCORE = 0.05
const DEFAULT_MAX_CONTEXT_RECORDS = 2
const DEFAULT_MAX_CONTENT_CHARS = 320

const getPositiveInt = (value: string | undefined, fallback: number) => {
  const parsed = Number(value)
  return Number.isFinite(parsed) && parsed > 0 ? Math.floor(parsed) : fallback
}

const getMaxContextRecords = () => getPositiveInt(process.env.RETRIEVAL_CONTEXT_RECORDS, DEFAULT_MAX_CONTEXT_RECORDS)
const getMaxContentChars = () => getPositiveInt(process.env.RETRIEVAL_CONTEXT_CHARS, DEFAULT_MAX_CONTENT_CHARS)

const getNumber = (value: string | undefined, fallback: number) => {
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : fallback
}

const getMinContextScore = () => getNumber(process.env.RETRIEVAL_MIN_CONTEXT_SCORE, DEFAULT_MIN_CONTEXT_SCORE)

const normalizeRecordTitle = (record: RetrievalRecord, index: number) => {
  const title = record.title?.trim()
  return title || `Reference ${index + 1}`
}

const truncateContent = (content: string) => {
  const maxContentChars = getMaxContentChars()
  if (content.length <= maxContentChars) {
    return content
  }

  return `${content.slice(0, maxContentChars)}...`
}

export const formatRetrievalContext = (records: RetrievalRecord[]) => {
  return records
    .filter(record => Number.isFinite(record.score) && record.score >= getMinContextScore())
    .slice(0, getMaxContextRecords())
    .map((record, index) => {
      const title = normalizeRecordTitle(record, index)
      const score = Number.isFinite(record.score) ? record.score.toFixed(3) : 'n/a'
      const content = truncateContent(record.content.trim())
      return `[Reference ${index + 1} | title=${title} | score=${score}]\n${content}`
    })
    .join('\n\n---\n\n')
}

export const buildAugmentedQuery = (userQuery: string, records: RetrievalRecord[]) => {
  const contextRecords = records.filter(record => Number.isFinite(record.score) && record.score >= getMinContextScore())
  if (!contextRecords.length) {
    return userQuery
  }

  const contextBlock = formatRetrievalContext(contextRecords)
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
    .filter(record => Number.isFinite(record.score) && record.score >= getMinContextScore())
    .slice(0, getMaxContextRecords())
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
