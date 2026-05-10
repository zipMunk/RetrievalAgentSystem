import type { NextRequest } from 'next/server'
import { getInfo, setSession } from '@/app/api/utils/common'

export const getBackendUrl = () => process.env.BACKEND_URL || 'http://localhost:8000'

export const buildSessionForwardHeaders = (request: NextRequest) => {
  const { sessionId } = getInfo(request)
  return {
    sessionId,
    headers: {
      'Content-Type': 'application/json',
      'X-Session-Id': sessionId,
    },
    responseHeaders: setSession(sessionId),
  }
}
