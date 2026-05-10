import type { NextRequest } from 'next/server'

const getBackendUrl = () => process.env.BACKEND_URL || 'http://localhost:8000'

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ knowledgeBaseId: string }> },
) {
  try {
    const { knowledgeBaseId } = await params
    const formData = await request.formData()
    const response = await fetch(`${getBackendUrl()}/api/knowledge-bases/${knowledgeBaseId}/ingest`, {
      method: 'POST',
      body: formData,
    })
    const payload = await response.json()
    return Response.json(payload, { status: response.status })
  }
  catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown error'
    return Response.json({ detail: message }, { status: 500 })
  }
}
