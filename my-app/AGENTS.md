# AGENTS.md - my-app (Frontend)

## Overview

The my-app directory contains the Next.js 14 frontend application for the Smart Retrieval Agent System. This is a conversation-based web application that connects to Dify's API and provides a chat interface for users.

## Architecture

```
my-app/
├── app/                         # Next.js 14 App Router
│   ├── api/                     # API Routes (proxy layer)
│   │   └── chat/
│   │       └── route.ts         # Chat API proxy endpoint
│   ├── components/              # React components
│   │   ├── chat/                # Chat-related components
│   │   ├── workflow/            # Workflow visualization
│   │   └── ui/                  # Reusable UI components
│   ├── styles/                  # Global styles
│   │   ├── globals.css
│   │   └── markdown.scss
│   ├── page.tsx                 # Main page
│   ├── layout.tsx               # Root layout
│   └── global.d.ts              # Global type declarations
├── components/                  # Shared components
├── config/                      # Configuration
│   └── index.ts                 # App configuration
├── service/                     # API service layer
│   ├── index.ts                 # Service exports
│   └── base.ts                  # Base API client
├── hooks/                       # Custom React hooks
│   ├── use-conversation.ts      # Conversation management
│   └── use-breakpoints.ts       # Responsive breakpoints
├── types/                       # TypeScript types
│   ├── app.ts                   # App-related types
│   ├── base.ts                  # Base types
│   └── log.ts                   # Log types
├── utils/                       # Utility functions
│   ├── tools.ts
│   ├── string.ts
│   └── format.ts
├── i18n/                        # Internationalization
│   ├── index.ts
│   ├── client.ts
│   ├── server.ts
│   └── lang/                    # Translation files
│       ├── common.en.ts
│       ├── common.zh.ts
│       └── ...
├── public/                      # Static assets
├── next.config.js               # Next.js configuration
├── tailwind.config.js           # Tailwind CSS configuration
├── tsconfig.json                # TypeScript configuration
├── eslint.config.mjs            # ESLint configuration
└── package.json                 # Dependencies
```

## Technology Stack

| Technology | Version | Purpose |
|------------|---------|---------|
| Next.js | 14+ / 15+ | React framework (App Router) |
| React | 18+ / 19+ | UI library |
| TypeScript | 5+ | Type safety |
| Tailwind CSS | 3+ | Utility-first CSS |
| Zustand | 4+ | State management |
| SWR | 2+ | Data fetching |
| i18next | 23+ | Internationalization |
| Axios | 1+ | HTTP client |
| Dify Client | 2+ | Dify SDK |

## Development Workflow

### Environment Setup

```bash
# 1. Install dependencies (choose one)
npm install
# or
yarn install
# or
pnpm install
```

### Environment Variables

Create a `.env.local` file in the my-app directory:

```bash
# Required: Dify App Configuration
NEXT_PUBLIC_APP_ID=your-app-id
NEXT_PUBLIC_APP_KEY=your-app-api-key
NEXT_PUBLIC_API_URL=http://localhost:5001/v1

# Optional: API Proxy Configuration (for server-side API routes)
DIFY_API_URL=http://localhost:5001
DIFY_API_KEY=your-api-key

# Optional: Feature Flags
NEXT_PUBLIC_ENABLE_STREAMING=true
NEXT_PUBLIC_MAX_MESSAGE_LENGTH=4000
```

**Note**: Variables prefixed with `NEXT_PUBLIC_` are exposed to the browser. Keep sensitive keys (like admin API keys) without this prefix for server-side use only.

### Running the Application

```bash
# Development mode
npm run dev

# Production build
npm run build

# Start production server
npm start

# Run linter
npm run lint

# Fix linting issues
npm run fix
```

The development server runs at `http://localhost:3000` by default.

## API Proxy Conventions

### Why Use API Routes?

The frontend uses Next.js API Routes as a proxy layer to:
1. Hide sensitive API keys from the browser
2. Add custom logic (logging, caching, transformations)
3. Handle CORS issues
4. Implement rate limiting

### API Route Structure

```typescript
// app/api/chat/route.ts
import { NextRequest, NextResponse } from 'next/server';

const DIFY_API_URL = process.env.DIFY_API_URL || 'http://localhost:5001';
const DIFY_API_KEY = process.env.DIFY_API_KEY!;

export async function POST(request: NextRequest) {
  const body = await request.json();

  const response = await fetch(`${DIFY_API_URL}/v1/chat-messages`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${DIFY_API_KEY}`,
    },
    body: JSON.stringify({
      query: body.query,
      conversation_id: body.conversation_id,
      user: body.user_id || 'default-user',
      inputs: body.inputs || {},
      response_mode: 'streaming',
    }),
  });

  // Handle streaming response
  return new NextResponse(response.body, {
    headers: {
      'Content-Type': 'text/event-stream',
      'Cache-Control': 'no-cache',
      'Connection': 'keep-alive',
    },
  });
}
```

### Service Layer Pattern

```typescript
// service/index.ts
import { get, post } from './base';

export const sendChatMessage = async (
  query: string,
  conversationId?: string,
  onMessage?: (chunk: string) => void
) => {
  const response = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query,
      conversation_id: conversationId,
    }),
  });

  // Handle streaming response
  const reader = response.body?.getReader();
  const decoder = new TextDecoder();

  while (reader) {
    const { done, value } = await reader.read();
    if (done) break;
    
    const chunk = decoder.decode(value);
    onMessage?.(chunk);
  }
};
```

## Coding Conventions

### TypeScript Style

- Use explicit types for function parameters and return values
- Prefer interfaces over types for object shapes
- Use PascalCase for component names and types
- Use camelCase for variables and functions
- Use UPPER_SNAKE_CASE for constants

### React Components

```typescript
// components/chat/ChatInterface.tsx
'use client';  // Required for client components

import { useState, useCallback } from 'react';
import { useConversation } from '@/hooks/use-conversation';

interface ChatInterfaceProps {
  initialMessage?: string;
  onError?: (error: Error) => void;
}

export const ChatInterface: React.FC<ChatInterfaceProps> = ({
  initialMessage,
  onError,
}) => {
  const [messages, setMessages] = useState<Message[]>([]);
  const { sendMessage, isLoading } = useConversation();

  const handleSend = useCallback(async (content: string) => {
    try {
      await sendMessage(content);
    } catch (error) {
      onError?.(error as Error);
    }
  }, [sendMessage, onError]);

  return (
    <div className="flex flex-col h-full">
      {/* Component JSX */}
    </div>
  );
};
```

### Tailwind CSS Usage

- Use Tailwind utility classes for styling
- Extract common patterns into component classes
- Use `classnames` or `clsx` for conditional classes
- Follow mobile-first responsive design

```tsx
// Good example
<div className={cn(
  "flex items-center justify-between",
  "p-4 bg-white rounded-lg shadow",
  "hover:shadow-md transition-shadow",
  isActive && "border-2 border-blue-500"
)}>
```

### State Management

Use Zustand for global state:

```typescript
// store/chatStore.ts
import { create } from 'zustand';
import { immer } from 'zustand/middleware/immer';

interface ChatState {
  messages: Message[];
  conversationId: string | null;
  isLoading: boolean;
  addMessage: (message: Message) => void;
  setConversationId: (id: string) => void;
  setLoading: (loading: boolean) => void;
}

export const useChatStore = create<ChatState>()(
  immer((set) => ({
    messages: [],
    conversationId: null,
    isLoading: false,
    addMessage: (message) =>
      set((state) => {
        state.messages.push(message);
      }),
    setConversationId: (id) =>
      set((state) => {
        state.conversationId = id;
      }),
    setLoading: (loading) =>
      set((state) => {
        state.isLoading = loading;
      }),
  }))
);
```

## Minimal Local Test Expectations

### Manual Testing Checklist

Since the project lacks automated frontend tests, perform manual testing:

1. **Chat Functionality**
   - [ ] Send a message and receive a response
   - [ ] Test streaming response display
   - [ ] Test conversation history
   - [ ] Test error handling (offline, API errors)

2. **UI/UX**
   - [ ] Test responsive layout (mobile, tablet, desktop)
   - [ ] Test dark/light mode (if implemented)
   - [ ] Test loading states
   - [ ] Test empty states

3. **Internationalization**
   - [ ] Test language switching
   - [ ] Verify all UI text is translated

### Browser Testing

Test in the following browsers:
- Chrome/Chromium (latest)
- Firefox (latest)
- Safari (if available)

### Console Checks

Open browser developer tools and verify:
- No JavaScript errors
- No 404 errors for assets
- API calls return 200 status
- No CORS errors

## Configuration

### App Configuration

Edit `config/index.ts` to customize the application:

```typescript
export const APP_INFO: AppInfo = {
  title: 'Smart Retrieval Agent',
  description: 'AI-powered knowledge retrieval system',
  copyright: '© 2024',
  privacy_policy: '',
  default_language: 'zh-Hans'
};

// Show/hide prompt template
export const isShowPrompt = true;
export const promptTemplate = '';
```

### Next.js Configuration

Key settings in `next.config.js`:

```javascript
/** @type {import('next').NextConfig} */
const nextConfig = {
  // Enable standalone output for Docker
  output: 'standalone',
  
  // Disable strict ESLint during development
  eslint: {
    ignoreDuringBuilds: true,
  },
  
  // Disable TypeScript errors during development
  typescript: {
    ignoreBuildErrors: true,
  },
  
  // Custom headers for API routes
  async headers() {
    return [
      {
        source: '/api/:path*',
        headers: [
          { key: 'Access-Control-Allow-Credentials', value: 'true' },
          { key: 'Access-Control-Allow-Origin', value: '*' },
        ],
      },
    ];
  },
};

module.exports = nextConfig;
```

## Docker Deployment

### Building Docker Image

```bash
# Build image
docker build -t my-app:latest .

# Run container
docker run -d \
  --name my-app \
  -p 3000:3000 \
  --env-file .env.local \
  my-app:latest
```

### Dockerfile

```dockerfile
FROM node:18-alpine

WORKDIR /app

# Copy package files
COPY package*.json ./
RUN npm install

# Copy application code
COPY . .

# Build application
RUN npm run build

# Expose port
EXPOSE 3000

# Start application
CMD ["npm", "start"]
```

## Troubleshooting

### Common Issues

1. **Environment variables not loading**
   - Ensure `.env.local` exists in the my-app directory
   - Restart the dev server after changing env vars
   - Check variable names start with `NEXT_PUBLIC_` for client-side access

2. **API connection errors**
   - Verify Dify is running at the configured URL
   - Check API keys are correct
   - Check browser console for CORS errors

3. **Build failures**
   - Run `npm run lint` to check for errors
   - Check TypeScript types with `npx tsc --noEmit`

4. **Styling issues**
   - Ensure Tailwind CSS is properly configured
   - Check `globals.css` imports Tailwind directives

### Development Tips

1. Use React Developer Tools browser extension
2. Enable "Pause on exceptions" in browser dev tools
3. Use `console.log` sparingly; prefer debugger statements
4. Check Network tab for API request/response details

## References

- [Next.js Documentation](https://nextjs.org/docs)
- [Next.js App Router](https://nextjs.org/docs/app)
- [Tailwind CSS Documentation](https://tailwindcss.com/docs)
- [Zustand Documentation](https://docs.pmnd.rs/zustand)
- [i18next Documentation](https://www.i18next.com/)
- [Dify WebApp Conversation Template](https://github.com/langgenius/webapp-conversation)
