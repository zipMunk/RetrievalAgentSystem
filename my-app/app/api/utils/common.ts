import type { NextRequest } from 'next/server'
import { ChatClient } from 'dify-client'
import { v4 } from 'uuid'
import { APP_ID, APP_INFO } from '@/config'

const userPrefix = `user_${APP_ID}:`

export const getInfo = (request: NextRequest) => {
  const sessionId = request.cookies.get('session_id')?.value || v4()
  const user = userPrefix + sessionId
  return {
    sessionId,
    user,
  }
}

export const setSession = (sessionId: string) => {
  if (APP_INFO.disable_session_same_site)
  { return { 'Set-Cookie': `session_id=${sessionId}; SameSite=None; Secure` } }

  return { 'Set-Cookie': `session_id=${sessionId}` }
}

const difyApiKey = process.env.DIFY_API_KEY || process.env.NEXT_PUBLIC_APP_KEY || ''
const difyApiUrl = process.env.DIFY_API_URL || process.env.NEXT_PUBLIC_API_URL || 'https://api.dify.ai/v1'

export const client = new ChatClient(difyApiKey, difyApiUrl)
