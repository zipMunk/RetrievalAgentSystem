'use client'
import { Streamdown } from 'streamdown'
import 'katex/dist/katex.min.css'

interface StreamdownMarkdownProps {
  content: string
  className?: string
}

function parseThinkBlocks(text: string) {
  const parts = text.split(/(<think>|<\/think>)/i)
  const chunks: { type: 'text' | 'think'; content: string }[] = []
  
  let isThinking = false
  for (const part of parts) {
    const lowerPart = part.toLowerCase()
    if (lowerPart === '<think>') {
      isThinking = true
    } else if (lowerPart === '</think>') {
      isThinking = false
    } else if (part) {
      chunks.push({ type: isThinking ? 'think' : 'text', content: part })
    }
  }
  
  const combined: { type: 'text' | 'think'; content: string }[] = []
  for (const chunk of chunks) {
    const last = combined[combined.length - 1]
    if (last && last.type === chunk.type) {
      last.content += chunk.content
    } else {
      combined.push(chunk)
    }
  }
  
  return combined
}

export function StreamdownMarkdown({ content, className = '' }: StreamdownMarkdownProps) {
  const chunks = parseThinkBlocks(content)

  return (
    <div className={`streamdown-markdown ${className}`}>
      {chunks.map((chunk, index) => {
        if (chunk.type === 'think') {
          return (
            <div key={index} className="mb-4 mt-2 px-4 py-3 bg-gray-50 border-l-4 border-gray-300 rounded-r-lg text-gray-500 [&_p]:text-gray-500 [&_span]:text-gray-500 [&_li]:text-gray-500 [&_h1]:text-gray-500 [&_h2]:text-gray-500 [&_h3]:text-gray-500 [&_h4]:text-gray-500 [&_h5]:text-gray-500 [&_h6]:text-gray-500">
              <div className="font-bold text-xs uppercase mb-1 text-gray-600">Thinking</div>
              <Streamdown>{chunk.content}</Streamdown>
            </div>
          )
        }
        return <Streamdown key={index}>{chunk.content}</Streamdown>
      })}
    </div>
  )
}

export default StreamdownMarkdown
