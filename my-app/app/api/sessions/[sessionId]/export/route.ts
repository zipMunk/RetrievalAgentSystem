import type { NextRequest } from 'next/server'
import { buildSessionForwardHeaders, getBackendUrl } from '../../utils'

export async function GET(
  request: NextRequest,
  { params }: { params: { sessionId: string } },
) {
  const { sessionId } = params
  const format = new URL(request.url).searchParams.get('format') || 'json'
  try {
    const { headers, responseHeaders } = buildSessionForwardHeaders(request)
    const response = await fetch(`${getBackendUrl()}/api/conversations/${sessionId}/export?format=${format}`, {
      method: 'GET',
      headers,
    })
    if (!response.ok) {
      const errorText = await response.text().catch(() => '')
      return Response.json({ error: errorText || 'Backend session export failed' }, { status: response.status, headers: responseHeaders })
    }
    // Pass through the response body and content type
    const contentType = response.headers.get('Content-Type') || 'application/json'
    const body = response.body
    if (!body) {
      return Response.json({ error: 'No content' }, { status: 500 })
    }
    return new Response(body, {
      headers: {
        'Content-Type': contentType,
        'Cache-Control': 'no-cache',
        ...responseHeaders,
      },
    })
  }
  catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown error'
    return Response.json({ error: `Session proxy error: ${message}` }, { status: 500 })
  }
}
