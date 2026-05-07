import type { NextRequest } from 'next/server'

export async function POST(request: NextRequest) {
  try {
    // Get backend URL from server-side env, with sensible default
    const backendUrl = process.env.BACKEND_URL || 'http://localhost:8000'

    const body = await request.json()

    // Forward the request to backend retrieval endpoint with a direct pass-through.
    const response = await fetch(`${backendUrl}/api/retrieval`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(body),
    })

    // Check for backend errors
    if (!response.ok) {
      const errorText = await response.text().catch(() => '')
      return Response.json(
        {
          error: errorText || 'Backend retrieval failed',
          status: response.status,
        },
        { status: response.status }
      )
    }

    // Return the backend response as-is.
    const data = await response.json()
    return Response.json(data)
  } catch (error) {
    // Network or parsing errors
    const message = error instanceof Error ? error.message : 'Unknown error'
    return Response.json(
      {
        error: `Retrieval proxy error: ${message}`,
        records: [],
      },
      { status: 500 }
    )
  }
}
