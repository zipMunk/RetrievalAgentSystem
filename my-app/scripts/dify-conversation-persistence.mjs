#!/usr/bin/env node

import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { ChatClient } from 'dify-client'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const APP_ROOT = path.resolve(__dirname, '..')
const DEFAULT_ENV_FILE = path.join(APP_ROOT, '.env.local')

function parseArgs(argv) {
  const args = {
    preflight: false,
    execute: false,
    suffix: '',
    envFile: DEFAULT_ENV_FILE,
    query1: 'Remember this marker exactly: NODE-PERSIST-CHECK-001. Reply with ONLY the marker text and nothing else.',
    query2: 'What marker did I ask you to remember? Reply with ONLY the exact marker text.',
    limit: 20,
    help: false,
  }

  for (let index = 0; index < argv.length; index += 1) {
    const token = argv[index]
    if (token === '--preflight') {
      args.preflight = true
      continue
    }
    if (token === '--execute') {
      args.execute = true
      continue
    }
    if (token === '--help' || token === '-h') {
      args.help = true
      continue
    }
    if (token === '--suffix') {
      args.suffix = argv[index + 1] || ''
      index += 1
      continue
    }
    if (token === '--env-file') {
      args.envFile = argv[index + 1] || ''
      index += 1
      continue
    }
    if (token === '--query1') {
      args.query1 = argv[index + 1] || ''
      index += 1
      continue
    }
    if (token === '--query2') {
      args.query2 = argv[index + 1] || ''
      index += 1
      continue
    }
    if (token === '--limit') {
      const raw = argv[index + 1] || ''
      args.limit = Number.parseInt(raw, 10)
      index += 1
      continue
    }
    throw new Error(`Unknown argument: ${token}`)
  }

  return args
}

function printHelp() {
  console.log(`Usage:
  node scripts/dify-conversation-persistence.mjs --preflight --suffix compare-01
  node scripts/dify-conversation-persistence.mjs --execute --suffix compare-01 [--query1 ...] [--query2 ...]

Options:
  --preflight           Run zero-network validation only.
  --execute             Run real Dify API requests.
  --suffix VALUE        Required. Used to build user_<APP_ID>:<suffix>.
  --env-file PATH       Optional env file path. Defaults to my-app/.env.local.
  --query1 TEXT         First test prompt.
  --query2 TEXT         Second test prompt for context continuation.
  --limit NUMBER        Conversation/message list limit. Defaults to 20.
  --help, -h            Show this help message.
`)
}

function readEnvFile(envFilePath) {
  if (!fs.existsSync(envFilePath)) {
    throw new Error(`Env file not found: ${envFilePath}`)
  }

  const content = fs.readFileSync(envFilePath, 'utf8')
  const result = {}
  for (const rawLine of content.split(/\r?\n/u)) {
    const line = rawLine.trim()
    if (!line || line.startsWith('#') || !line.includes('=')) {
      continue
    }
    const separatorIndex = line.indexOf('=')
    const key = line.slice(0, separatorIndex).trim()
    const value = line.slice(separatorIndex + 1).trim().replace(/^['"]|['"]$/gu, '')
    result[key] = value
  }
  return result
}

function loadConfig(envValues) {
  const apiKey = envValues.DIFY_API_KEY || envValues.NEXT_PUBLIC_APP_KEY || ''
  const apiUrl = (envValues.DIFY_API_URL || envValues.NEXT_PUBLIC_API_URL || 'https://api.dify.ai/v1').replace(/\/$/u, '')
  const appId = envValues.NEXT_PUBLIC_APP_ID || ''

  const missing = []
  if (!apiKey) missing.push('DIFY_API_KEY or NEXT_PUBLIC_APP_KEY')
  if (!apiUrl) missing.push('DIFY_API_URL or NEXT_PUBLIC_API_URL')
  if (!appId) missing.push('NEXT_PUBLIC_APP_ID')
  if (missing.length > 0) {
    throw new Error(`Missing required config values: ${missing.join(', ')}`)
  }

  return { apiKey, apiUrl, appId }
}

function maskSecret(secret) {
  if (!secret) {
    return ''
  }
  if (secret.length <= 8) {
    return `${secret.slice(0, 2)}***`
  }
  return `${secret.slice(0, 4)}***${secret.slice(-4)}`
}

function buildUser(appId, suffix) {
  if (!suffix) {
    throw new Error('Missing required argument: --suffix')
  }
  return `user_${appId}:${suffix}`
}

function extractConversationItems(payload) {
  return Array.isArray(payload?.data) ? payload.data : []
}

function extractMessageItems(payload) {
  return Array.isArray(payload?.data) ? payload.data : []
}

function markerFromQuery(query) {
  const match = query.match(/([A-Z]+-PERSIST-CHECK-[0-9]+)/u)
  return match ? match[1] : ''
}

async function runExecute({ client, user, query1, query2, limit }) {
  const firstResponse = await client.createChatMessage({}, query1, user, false, null, null)
  const firstData = firstResponse.data
  const conversationId = firstData?.conversation_id || ''
  if (!conversationId) {
    throw new Error('No conversation_id returned from first chat request')
  }

  const conversationListResponse = await client.getConversations(user, null, limit, null)
  const conversations = extractConversationItems(conversationListResponse.data)
  const conversationFound = conversations.some(item => item?.id === conversationId)

  const firstMessagesResponse = await client.getConversationMessages(user, conversationId, null, limit)
  const firstMessages = extractMessageItems(firstMessagesResponse.data)
  const marker = markerFromQuery(query1)
  const markerSaved = firstMessages.some(item => {
    const queryText = String(item?.query || '')
    const answerText = String(item?.answer || '')
    return marker && (queryText.includes(marker) || answerText.includes(marker))
  })

  const secondResponse = await client.createChatMessage({}, query2, user, false, conversationId, null)
  const secondData = secondResponse.data
  const sameConversation = secondData?.conversation_id === conversationId
  const answerContainsMarker = marker ? String(secondData?.answer || '').includes(marker) : false

  const secondMessagesResponse = await client.getConversationMessages(user, conversationId, null, limit)
  const secondMessages = extractMessageItems(secondMessagesResponse.data)
  const messageCountGrew = secondMessages.length >= firstMessages.length

  return {
    user,
    conversationId,
    requestMap: [
      {
        endpoint: 'POST /chat-messages',
        bodyFields: ['inputs', 'query', 'user', 'response_mode', 'conversation_id(optional)', 'files(optional)'],
      },
      {
        endpoint: 'GET /conversations',
        queryFields: ['user', 'first_id(optional)', 'limit(optional)', 'pinned(optional)'],
      },
      {
        endpoint: 'GET /messages',
        queryFields: ['user', 'conversation_id', 'first_id(optional)', 'limit(optional)'],
      },
    ],
    firstAnswer: firstData?.answer || '',
    secondAnswer: secondData?.answer || '',
    checks: [
      {
        name: '历史会话列表获取',
        passed: conversationFound,
        details: `conversation_id=${conversationId} ${conversationFound ? 'found' : 'not found'} in GET /conversations`,
      },
      {
        name: '历史会话消息保存',
        passed: firstMessages.length > 0 && markerSaved,
        details: `message_count=${firstMessages.length}, marker_saved=${markerSaved}`,
      },
      {
        name: '基于历史上下文继续对话',
        passed: sameConversation && messageCountGrew && answerContainsMarker,
        details: `same_conversation=${sameConversation}, message_count_before=${firstMessages.length}, message_count_after=${secondMessages.length}, answer_contains_marker=${answerContainsMarker}`,
      },
    ],
  }
}

async function main() {
  const args = parseArgs(process.argv.slice(2))
  if (args.help) {
    printHelp()
    return 0
  }

  if (!args.preflight && !args.execute) {
    throw new Error('Choose one mode: --preflight or --execute')
  }
  if (args.preflight && args.execute) {
    throw new Error('Choose only one mode: --preflight or --execute')
  }
  if (!Number.isInteger(args.limit) || args.limit <= 0) {
    throw new Error('Argument --limit must be a positive integer')
  }

  const envValues = readEnvFile(path.resolve(args.envFile))
  const config = loadConfig(envValues)
  const user = buildUser(config.appId, args.suffix)
  const client = new ChatClient(config.apiKey, config.apiUrl)

  if (args.preflight) {
    const payload = {
      mode: 'preflight',
      envFile: path.resolve(args.envFile),
      apiUrl: config.apiUrl,
      apiKeyMasked: maskSecret(config.apiKey),
      appId: config.appId,
      user,
      sdkReady: typeof ChatClient === 'function',
      requestPlan: [
        'POST /chat-messages',
        'GET /conversations',
        'GET /messages',
        'POST /chat-messages with conversation_id',
      ],
    }
    console.log(JSON.stringify(payload, null, 2))
    return 0
  }

  const result = await runExecute({
    client,
    user,
    query1: args.query1,
    query2: args.query2,
    limit: args.limit,
  })

  console.log(JSON.stringify(result, null, 2))
  return result.checks.every(item => item.passed) ? 0 : 1
}

main().then(
  (code) => {
    process.exit(code)
  },
  (error) => {
    console.error(error?.stack || String(error))
    process.exit(1)
  },
)
