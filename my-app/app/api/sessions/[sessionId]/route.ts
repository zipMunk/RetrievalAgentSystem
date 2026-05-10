import type { NextRequest } from 'next/server'
import { buildSessionForwardHeaders, getBackendUrl } from '../utils'

export async function GET(
  request: NextRequest,
  { params }: { params: { sessionId: string } },
) {
  const { sessionId } = params
  try {
    const { headers, responseHeaders } = buildSessionForwardHeaders(request)
    const response = await fetch(`${getBackendUrl()}/api/conversations/${sessionId}`, {
      method: 'GET',
      headers,
    })
    if (!response.ok) {
      const errorText = await response.text().catch(() => '')
      return Response.json({ error: errorText || 'Backend session detail failed' }, { status: response.status, headers: responseHeaders })
    }
    const data = await response.json()
    const conversation = data.conversation || data
    const messagesResponse = await fetch(`${getBackendUrl()}/api/conversations/${sessionId}/messages?offset=0&limit=200`, {
      method: 'GET',
      headers,
    })
    const messagePayload = messagesResponse.ok ? await messagesResponse.json() : { items: [] }
    return Response.json({ ...conversation, messages: messagePayload.items || [] }, { headers: responseHeaders })
  }
  catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown error'
    return Response.json({ error: `Session proxy error: ${message}` }, { status: 500 })
  }
}

export async function PUT(
  request: NextRequest,
  { params }: { params: { sessionId: string } },
) {
  const { sessionId } = params
  try {
    const { headers, responseHeaders } = buildSessionForwardHeaders(request)
    const body = await request.json()
    const response = await fetch(`${getBackendUrl()}/api/conversations/${sessionId}`, {
      method: 'PATCH',
      headers,
      body: JSON.stringify(body),
    })
    if (!response.ok) {
      const errorText = await response.text().catch(() => '')
      return Response.json({ error: errorText || 'Backend session update failed' }, { status: response.status, headers: responseHeaders })
    }
    const data = await response.json()
    return Response.json(data.conversation || data, { headers: responseHeaders })
  }
  catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown error'
    return Response.json({ error: `Session proxy error: ${message}` }, { status: 500 })
  }
}

export async function DELETE(
  request: NextRequest,
  { params }: { params: { sessionId: string } },
) {
  const { sessionId } = params
  try {
    const { headers, responseHeaders } = buildSessionForwardHeaders(request)
    const response = await fetch(`${getBackendUrl()}/api/conversations/${sessionId}`, {
      method: 'DELETE',
      headers,
    })
    if (!response.ok) {
      const errorText = await response.text().catch(() => '')
      return Response.json({ error: errorText || 'Backend session delete failed' }, { status: response.status, headers: responseHeaders })
    }
    const data = await response.json()
    return Response.json(data, { headers: responseHeaders })
  }
  catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown error'
    return Response.json({ error: `Session proxy error: ${message}` }, { status: 500 })
  }
}
