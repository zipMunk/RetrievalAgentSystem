import type { NextRequest } from 'next/server'
import { Readable } from 'node:stream'
import { client, getInfo } from '@/app/api/utils/common'
import { buildAugmentedQuery, buildRetrieverResources, fetchRetrievalContext } from '@/app/api/utils/retrieval-context'

export async function POST(request: NextRequest) {
  const body = await request.json()
  const {
    inputs,
    query,
    files,
    conversation_id: conversationId,
    response_mode: responseMode,
  } = body
  const { user } = getInfo(request)

  let augmentedQuery = query
  let retrieverResources: ReturnType<typeof buildRetrieverResources> = []

  try {
    const records = await fetchRetrievalContext(query)
    augmentedQuery = buildAugmentedQuery(query, records)
    retrieverResources = buildRetrieverResources(records)
  }
  catch {
    augmentedQuery = query
  }

  const res = await client.createChatMessage(inputs, augmentedQuery, user, responseMode, conversationId, files)

  const rawStream = res.data as ReadableStream<Uint8Array> | Readable
  const sourceStream = typeof (rawStream as ReadableStream<Uint8Array>)?.getReader === 'function'
    ? rawStream as ReadableStream<Uint8Array>
    : Readable.toWeb(rawStream as Readable) as ReadableStream<Uint8Array>

  if (!sourceStream || !retrieverResources.length) {
    return new Response(sourceStream as any)
  }

  const decoder = new TextDecoder()
  const encoder = new TextEncoder()
  let buffer = ''

  const transformedStream = new ReadableStream<Uint8Array>({
    async start(controller) {
      const reader = sourceStream.getReader()

      const processLine = (line: string) => {
        if (!line.startsWith('data: ')) {
          controller.enqueue(encoder.encode(`${line}\n`))
          return
        }

        try {
          const payload = JSON.parse(line.slice(6)) as Record<string, any>
          if (payload.event === 'message_end') {
            payload.metadata = payload.metadata || {}
            payload.metadata.retriever_resources = retrieverResources
          }
          controller.enqueue(encoder.encode(`data: ${JSON.stringify(payload)}\n`))
        }
        catch {
          controller.enqueue(encoder.encode(`${line}\n`))
        }
      }

      try {
        while (true) {
          const { done, value } = await reader.read()
          if (done) {
            break
          }

          buffer += decoder.decode(value, { stream: true })
          const lines = buffer.split('\n')
          buffer = lines.pop() || ''
          lines.forEach(processLine)
        }

        buffer += decoder.decode()
        if (buffer) {
          processLine(buffer)
        }
        controller.close()
      }
      catch (error) {
        controller.error(error)
      }
      finally {
        reader.releaseLock()
      }
    },
  })

  const headers = new Headers({
    'Content-Type': 'text/event-stream; charset=utf-8',
    'Cache-Control': 'no-cache, no-transform',
    Connection: 'keep-alive',
  })

  return new Response(transformedStream, { headers })
}
