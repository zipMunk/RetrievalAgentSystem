import type { NextRequest } from 'next/server'
import { buildSessionForwardHeaders, getBackendUrl } from '../../utils'

export async function POST(
  request: NextRequest,
  { params }: { params: { sessionId: string } },
) {
  const { sessionId } = params
  try {
    const { headers, responseHeaders } = buildSessionForwardHeaders(request)
    const body = await request.json()
    const response = await fetch(`${getBackendUrl()}/api/conversations/${sessionId}/messages`, {
      method: 'POST',
      headers,
      body: JSON.stringify({
        ...body,
        conversation_id: body.conversation_id || sessionId,
      }),
    })
    if (!response.ok) {
      const errorText = await response.text().catch(() => '')
      return Response.json({ error: errorText || 'Backend add message failed' }, { status: response.status, headers: responseHeaders })
    }
    const data = await response.json()
    return Response.json(data.message || data, { status: 201, headers: responseHeaders })
  }
  catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown error'
    return Response.json({ error: `Session proxy error: ${message}` }, { status: 500 })
  }
}
