import type { RetrieverResource } from '@/types/app'

const STORAGE_KEY = 'retrieverResourceCache'
const STORAGE_VERSION = 1
const MAX_CONVERSATIONS = 50
const MAX_MESSAGES_PER_CONVERSATION = 200

type MessageResourceMap = Record<string, RetrieverResource[]>
type ConversationResourceMap = Record<string, MessageResourceMap>
type AppResourceMap = Record<string, ConversationResourceMap>

interface RetrieverResourceCachePayload {
  version: number
  apps: AppResourceMap
}

const emptyPayload = (): RetrieverResourceCachePayload => ({
  version: STORAGE_VERSION,
  apps: {},
})

const canUseStorage = () => typeof globalThis !== 'undefined' && !!globalThis.localStorage

const readPayload = (): RetrieverResourceCachePayload => {
  if (!canUseStorage()) {
    return emptyPayload()
  }

  try {
    const raw = globalThis.localStorage.getItem(STORAGE_KEY)
    if (!raw) {
      return emptyPayload()
    }

    const payload = JSON.parse(raw) as RetrieverResourceCachePayload
    if (payload.version !== STORAGE_VERSION || !payload.apps) {
      return emptyPayload()
    }

    return payload
  }
  catch {
    return emptyPayload()
  }
}

const writePayload = (payload: RetrieverResourceCachePayload) => {
  if (!canUseStorage()) {
    return
  }

  globalThis.localStorage.setItem(STORAGE_KEY, JSON.stringify(payload))
}

const pruneConversationMap = (conversationMap: ConversationResourceMap) => {
  const conversationEntries = Object.entries(conversationMap)
  const trimmedConversations = conversationEntries.slice(-MAX_CONVERSATIONS)
  return Object.fromEntries(trimmedConversations.map(([conversationId, messageMap]) => {
    const trimmedMessages = Object.fromEntries(Object.entries(messageMap).slice(-MAX_MESSAGES_PER_CONVERSATION))
    return [conversationId, trimmedMessages]
  }))
}

export const saveRetrieverResources = (
  appId: string,
  conversationId: string,
  messageId: string,
  resources: RetrieverResource[],
) => {
  if (!appId || !conversationId || !messageId || !resources.length) {
    return
  }

  const payload = readPayload()
  const appMap = payload.apps[appId] || {}
  const messageMap = appMap[conversationId] || {}

  messageMap[messageId] = resources
  appMap[conversationId] = messageMap
  payload.apps[appId] = pruneConversationMap(appMap)

  writePayload(payload)
}

export const getRetrieverResources = (
  appId: string,
  conversationId: string,
  messageId: string,
): RetrieverResource[] => {
  if (!appId || !conversationId || !messageId) {
    return []
  }

  const payload = readPayload()
  return payload.apps[appId]?.[conversationId]?.[messageId] || []
}
