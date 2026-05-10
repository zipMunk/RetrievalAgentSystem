import type { NextRequest } from 'next/server'
import { buildSessionForwardHeaders, getBackendUrl } from './utils'

const DEFAULT_LOCAL_SESSION_ID = 'local-default-workspace'

export async function GET(request: NextRequest) {
  try {
    const { headers, responseHeaders } = buildSessionForwardHeaders(request)
    const conversationsResponse = await fetch(`${getBackendUrl()}/api/conversations`, {
      method: 'GET',
      headers,
    })
    if (!conversationsResponse.ok) {
      const errorText = await conversationsResponse.text().catch(() => '')
      return Response.json({ error: errorText || 'Backend conversation list failed' }, { status: conversationsResponse.status, headers: responseHeaders })
    }

    const payload = await conversationsResponse.json()
    const items = (Array.isArray(payload.items) ? payload.items : [])
      .sort((a: any, b: any) => String(b.updated_at || '').localeCompare(String(a.updated_at || '')))

    return Response.json({ items }, { headers: responseHeaders })
  }
  catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown error'
    return Response.json({ error: `Session proxy error: ${message}` }, { status: 500 })
  }
}

export async function POST(request: NextRequest) {
  try {
    const { headers, responseHeaders } = buildSessionForwardHeaders(request)
    const body = await request.json()
    const sessionResponse = await fetch(`${getBackendUrl()}/api/sessions`, {
      method: 'POST',
      headers,
      body: JSON.stringify({
        session_id: DEFAULT_LOCAL_SESSION_ID,
        title: body.session_title || '默认本地工作区',
      }),
    })
    if (!sessionResponse.ok) {
      const errorText = await sessionResponse.text().catch(() => '')
      return Response.json({ error: errorText || 'Backend session create failed' }, { status: sessionResponse.status, headers: responseHeaders })
    }
    const sessionPayload = await sessionResponse.json()
    const session = sessionPayload.session
    const conversationResponse = await fetch(`${getBackendUrl()}/api/sessions/${session.id}/conversations`, {
      method: 'POST',
      headers,
      body: JSON.stringify({
        session_id: session.id,
        title: body.name || body.title || 'New Chat',
        dify_conversation_id: body.dify_conversation_id || null,
      }),
    })
    if (!conversationResponse.ok) {
      const errorText = await conversationResponse.text().catch(() => '')
      return Response.json({ error: errorText || 'Backend conversation create failed' }, { status: conversationResponse.status, headers: responseHeaders })
    }
    const conversationPayload = await conversationResponse.json()
    return Response.json(conversationPayload.conversation, { status: 201, headers: responseHeaders })
  }
  catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown error'
    return Response.json({ error: `Session proxy error: ${message}` }, { status: 500 })
  }
}
