import type { NextRequest } from 'next/server'

const getBackendUrl = () => process.env.BACKEND_URL || 'http://localhost:8000'

export async function GET() {
  try {
    const response = await fetch(`${getBackendUrl()}/api/knowledge-bases`, {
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

export async function POST(request: NextRequest) {
  try {
    const formData = await request.formData()
    const response = await fetch(`${getBackendUrl()}/api/knowledge-bases`, {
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
