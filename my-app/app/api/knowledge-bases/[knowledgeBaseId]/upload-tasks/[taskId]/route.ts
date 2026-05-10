import type { NextRequest } from 'next/server'

const getBackendUrl = () => process.env.BACKEND_URL || 'http://localhost:8000'

export async function GET(
  _request: NextRequest,
  { params }: { params: Promise<{ knowledgeBaseId: string; taskId: string }> },
) {
  try {
    const { knowledgeBaseId, taskId } = await params
    const response = await fetch(`${getBackendUrl()}/api/knowledge-bases/${knowledgeBaseId}/upload-tasks/${taskId}`, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
      cache: 'no-store',
    })
    const payload = await response.json()
    return Response.json(payload, { status: response.status })
  }
  catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown error'
    return Response.json({ detail: message }, { status: 500 })
  }
}
