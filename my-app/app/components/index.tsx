'use client'
import type { FC } from 'react'
import React, { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import produce, { setAutoFreeze } from 'immer'
import { useBoolean, useGetState } from 'ahooks'
import useConversation from '@/hooks/use-conversation'
import Toast from '@/app/components/base/toast'
import Sidebar from '@/app/components/sidebar'
import ConfigSence from '@/app/components/config-scence'
import Header from '@/app/components/header'
import { addMessageToSession, createSession, fetchAppParams, fetchSession, fetchSessions, mapSessionToConversationItem, sendChatMessage, updateFeedback, updateSession } from '@/service'
import type { ChatItem, ConversationItem, Feedbacktype, PromptConfig, SessionMessageData, VisionFile, VisionSettings } from '@/types/app'
import type { FileUpload } from '@/app/components/base/file-uploader-in-attachment/types'
import { Resolution, TransferMethod, WorkflowRunningStatus } from '@/types/app'
import Chat from '@/app/components/chat'
import { setLocaleOnClient } from '@/i18n/client'
import useBreakpoints, { MediaType } from '@/hooks/use-breakpoints'
import Loading from '@/app/components/base/loading'
import { replaceVarWithValues, userInputsFormToPromptVariables } from '@/utils/prompt'
import { saveRetrieverResources } from '@/utils/retriever-resource-cache'
import AppUnavailable from '@/app/components/app-unavailable'
import { APP_ID, APP_INFO, isShowPrompt, promptTemplate } from '@/config'
import type { Annotation as AnnotationType } from '@/types/log'
import { SupportUploadFileTypes } from '@/app/components/base/file-uploader-in-attachment/types'

export interface IMainProps {
  params: any
}

const buildSessionTitleFromMessage = (message: string, fallbackTitle: string) => {
  const normalized = message.trim().replace(/\s+/g, ' ')
  if (!normalized) { return fallbackTitle }
  return normalized.slice(0, 48)
}

const isDefaultConversationTitle = (title?: string | null) => {
  if (!title) { return true }
  const normalized = title.trim().toLowerCase()
  return ['new chat', 'new conversation', 'new session', 'browser session', '新对话', '新的对话', '浏览器会话'].includes(normalized)
}

const Main: FC<IMainProps> = () => {
  const { t } = useTranslation()
  const media = useBreakpoints()
  const isMobile = media === MediaType.mobile
  const hasSetAppConfig = APP_ID

  /*
  * app info
  */
  const [appUnavailable, setAppUnavailable] = useState<boolean>(false)
  const [isUnknownReason, setIsUnknownReason] = useState<boolean>(false)
  const [promptConfig, setPromptConfig] = useState<PromptConfig | null>(null)
  const [inited, setInited] = useState<boolean>(false)
  // in mobile, show sidebar by click button
  const [isShowSidebar, { setTrue: showSidebar, setFalse: hideSidebar }] = useBoolean(false)
  const [visionConfig, setVisionConfig] = useState<VisionSettings | undefined>({
    enabled: false,
    number_limits: 2,
    detail: Resolution.low,
    transfer_methods: [TransferMethod.local_file],
  })
  const [fileConfig, setFileConfig] = useState<FileUpload | undefined>()
  const defaultFileConfig: FileUpload = {
    enabled: true,
    allowed_file_types: [SupportUploadFileTypes.document, SupportUploadFileTypes.image],
    allowed_file_upload_methods: [TransferMethod.local_file],
    number_limits: 5,
    fileUploadConfig: {
      batch_count_limit: 5,
      file_size_limit: 15,
      workflow_file_upload_limit: 5,
    },
  }

  useEffect(() => {
    if (APP_INFO?.title) { document.title = `${APP_INFO.title} - Powered by Dify` }
  }, [APP_INFO?.title])

  // onData change thought (the produce obj). https://github.com/immerjs/immer/issues/576
  useEffect(() => {
    setAutoFreeze(false)
    return () => {
      setAutoFreeze(true)
    }
  }, [])

  /*
  * conversation info
  */
  const {
    conversationList,
    setConversationList,
    currConversationId,
    getCurrConversationId,
    setCurrConversationId,
    getConversationIdFromStorage,
    isNewConversation,
    currConversationInfo,
    currInputs,
    newConversationInputs,
    resetNewConversationInputs,
    setCurrInputs,
    setNewConversationInfo,
    setExistConversationInfo,
  } = useConversation()

  const [conversationIdChangeBecauseOfNew, setConversationIdChangeBecauseOfNew, getConversationIdChangeBecauseOfNew] = useGetState(false)
  const creatingConversationRef = useRef<Promise<ConversationItem | null> | null>(null)
  const [isChatStarted, { setTrue: setChatStarted, setFalse: setChatNotStarted }] = useBoolean(false)
  const handleStartChat = (inputs: Record<string, any>) => {
    setCurrInputs(inputs)
    setChatStarted()
    if (currConversationId === '-1') {
      void createNewChat(inputs)
    }
  }
  const hasSetInputs = (() => {
    if (!isNewConversation) { return true }

    return isChatStarted
  })()

  const conversationName = currConversationInfo?.name || t('app.chat.newChatDefaultName') as string
  const conversationIntroduction = currConversationInfo?.introduction || ''
  const suggestedQuestions = currConversationInfo?.suggested_questions || []

  const handleConversationSwitch = () => {
    if (!inited) { return }

    // update inputs of current conversation
    let notSyncToStateIntroduction = ''
    let notSyncToStateInputs: Record<string, any> | undefined | null = {}
    if (!isNewConversation) {
      const item = conversationList.find(item => item.id === currConversationId)
      notSyncToStateInputs = item?.inputs || {}
      setCurrInputs(notSyncToStateInputs as any)
      notSyncToStateIntroduction = item?.introduction || ''
      setExistConversationInfo({
        name: item?.name || '',
        introduction: notSyncToStateIntroduction,
        suggested_questions: suggestedQuestions,
      })
    }
    else {
      notSyncToStateInputs = newConversationInputs
      setCurrInputs(notSyncToStateInputs)
    }

    // update chat list of current conversation from local session
    if (!isNewConversation && !conversationIdChangeBecauseOfNew && !isResponding) {
      fetchSession(currConversationId).then((session: any) => {
        const messages: SessionMessageData[] = session?.messages || []
        const newChatList: ChatItem[] = generateNewChatListWithOpenStatement(notSyncToStateIntroduction, notSyncToStateInputs)

        messages.forEach((msg: SessionMessageData) => {
          newChatList.push({
            id: msg.id,
            content: msg.content,
            isAnswer: msg.role === 'assistant',
            message_files: [],
          })
        })
        setChatList(newChatList)
      }).catch(() => {
        // Session not found locally; fall back to empty chat list
        setChatList(generateNewChatListWithOpenStatement(notSyncToStateIntroduction, notSyncToStateInputs))
      })
    }

    if (isNewConversation && isChatStarted) { setChatList(generateNewChatListWithOpenStatement()) }
  }
  useEffect(handleConversationSwitch, [currConversationId, inited])

  const handleConversationIdChange = async (id: string) => {
    if (id === '-1') {
      setConversationIdChangeBecauseOfNew(false)
      setCurrConversationId('-1', APP_ID, false)
      setNewConversationInfo({
        name: t('app.chat.newChatDefaultName'),
        introduction: conversationIntroduction,
        suggested_questions: suggestedQuestions,
      })
      setChatStarted()
      setChatList(generateNewChatListWithOpenStatement('', currInputs))
      hideSidebar()
      return
    }
    setConversationIdChangeBecauseOfNew(false)
    setCurrConversationId(id, APP_ID)
    hideSidebar()
  }

  /*
  * chat info. chat is under conversation.
  */
  const [chatList, setChatList, getChatList] = useGetState<ChatItem[]>([])
  const chatListDomRef = useRef<HTMLDivElement>(null)
  useEffect(() => {
    // scroll to bottom with page-level scrolling
    if (chatListDomRef.current) {
      setTimeout(() => {
        chatListDomRef.current?.scrollIntoView({
          behavior: 'auto',
          block: 'end',
        })
      }, 50)
    }
  }, [chatList, currConversationId])
  // user can not edit inputs if user had send message
  const canEditInputs = !chatList.some(item => item.isAnswer === false) && isNewConversation
  const createNewChat = async (inputs?: Record<string, any>) => {
    if (creatingConversationRef.current) { return creatingConversationRef.current }

    const nextInputs = inputs || currInputs || null
    setChatStarted()

    creatingConversationRef.current = (async () => {
      try {
        const created: any = await createSession(t('app.chat.newChatDefaultName'))
        const conversation = mapSessionToConversationItem(created) as ConversationItem
        setConversationList(currentList => produce(currentList.filter(item => item.id !== created.id), (draft) => {
          draft.unshift(conversation)
        }))
        setConversationIdChangeBecauseOfNew(true)
        setCurrConversationId(created.id, APP_ID, true)
        setExistConversationInfo({
          name: conversation.name,
          introduction: conversationIntroduction,
          suggested_questions: suggestedQuestions,
        })
        setChatList(generateNewChatListWithOpenStatement('', nextInputs))
        return conversation
      }
      catch (e) {
        console.error('Failed to create local conversation:', e)
        notify({ type: 'error', message: '新建对话失败，请稍后重试。' })
        setChatNotStarted()
        return null
      }
      finally {
        creatingConversationRef.current = null
      }
    })()

    return creatingConversationRef.current
  }

  const renameConversationLocally = (conversationId: string, title: string) => {
    setConversationList(currentList => produce(currentList, (draft) => {
      const current = draft.find(item => item.id === conversationId)
      if (!current) { return }

      current.name = title
      current.updated_at = new Date().toISOString()
    }))
    setExistConversationInfo({
      name: title,
      introduction: conversationIntroduction,
      suggested_questions: suggestedQuestions,
    })
  }

  const persistConversationTitle = async (conversationId: string, title: string) => {
    try {
      await updateSession(conversationId, { title })
    }
    catch (e) {
      console.error('Failed to auto rename local session:', e)
    }
  }

  // sometime introduction is not applied to state
  const generateNewChatListWithOpenStatement = (introduction?: string, inputs?: Record<string, any> | null) => {
    let calculatedIntroduction = introduction || conversationIntroduction || ''
    const calculatedPromptVariables = inputs || currInputs || null
    if (calculatedIntroduction && calculatedPromptVariables) { calculatedIntroduction = replaceVarWithValues(calculatedIntroduction, promptConfig?.prompt_variables || [], calculatedPromptVariables) }

    const openStatement = {
      id: `${Date.now()}`,
      content: calculatedIntroduction,
      isAnswer: true,
      feedbackDisabled: true,
      isOpeningStatement: isShowPrompt,
      suggestedQuestions,
    }
    if (calculatedIntroduction) { return [openStatement] }

    return []
  }

  // init: load local sessions and app parameters
  useEffect(() => {
    if (!hasSetAppConfig) {
      setAppUnavailable(true)
      return
    }
    (async () => {
      try {
        const [sessions, appParams] = await Promise.all([fetchSessions(), fetchAppParams()])
        const conversations: ConversationItem[] = toConversationItems(sessions as any[])

        // Restore last active session from localStorage
        const _conversationId = getConversationIdFromStorage(APP_ID)
        const currentConversation = conversations.find(item => item.id === _conversationId)
        const isNotNewConversation = !!currentConversation

        // fetch new conversation info
        const { user_input_form, opening_statement: introduction, file_upload, system_parameters, suggested_questions = [] }: any = appParams
        setLocaleOnClient(APP_INFO.default_language, true)
        setNewConversationInfo({
          name: t('app.chat.newChatDefaultName'),
          introduction,
          suggested_questions,
        })
        if (isNotNewConversation) {
          setExistConversationInfo({
            name: currentConversation.name || t('app.chat.newChatDefaultName'),
            introduction,
            suggested_questions,
          })
        }
        const prompt_variables = userInputsFormToPromptVariables(user_input_form)
        setPromptConfig({
          prompt_template: promptTemplate,
          prompt_variables,
        } as PromptConfig)
        const outerFileUploadEnabled = !!file_upload?.enabled
        setVisionConfig({
          ...file_upload?.image,
          enabled: !!(outerFileUploadEnabled && file_upload?.image?.enabled),
          image_file_size_limit: system_parameters?.system_parameters || 0,
        })
        setFileConfig({
          ...defaultFileConfig,
          enabled: true,
          allowed_file_types: file_upload?.allowed_file_types || defaultFileConfig.allowed_file_types,
          allowed_file_extensions: file_upload?.allowed_file_extensions || defaultFileConfig.allowed_file_extensions,
          allowed_file_upload_methods: file_upload?.allowed_file_upload_methods || defaultFileConfig.allowed_file_upload_methods,
          number_limits: file_upload?.number_limits || defaultFileConfig.number_limits,
          fileUploadConfig: file_upload?.fileUploadConfig || defaultFileConfig.fileUploadConfig,
        })
        setConversationList(conversations)

        if (isNotNewConversation) {
          setCurrConversationId(_conversationId, APP_ID, false)
        }
        else if (!conversations.length) { setChatStarted() }

        setInited(true)
      }
      catch (e: any) {
        if (e.status === 404) {
          setAppUnavailable(true)
        }
        else {
          setIsUnknownReason(true)
          setAppUnavailable(true)
        }
      }
    })()
  }, [])

  const [isResponding, { setTrue: setRespondingTrue, setFalse: setRespondingFalse }] = useBoolean(false)
  const [abortController, setAbortController] = useState<AbortController | null>(null)
  const { notify } = Toast
  const logError = (message: string) => {
    notify({ type: 'error', message })
  }

  const checkCanSend = () => {
    if (currConversationId !== '-1') { return true }

    if (!currInputs || !promptConfig?.prompt_variables) { return true }

    const inputLens = Object.values(currInputs).length
    const promptVariablesLens = promptConfig.prompt_variables.length

    const emptyInput = inputLens < promptVariablesLens || Object.values(currInputs).find(v => !v)
    if (emptyInput) {
      logError(t('app.errorMessage.valueOfVarRequired'))
      return false
    }
    return true
  }

  const [controlFocus, setControlFocus] = useState(0)
  const [openingSuggestedQuestions, setOpeningSuggestedQuestions] = useState<string[]>([])
  const [messageTaskId, setMessageTaskId] = useState('')
  const [hasStopResponded, setHasStopResponded, getHasStopResponded] = useGetState(false)
  const [isRespondingConIsCurrCon, setIsRespondingConCurrCon, getIsRespondingConIsCurrCon] = useGetState(true)
  const [userQuery, setUserQuery] = useState('')
  const toConversationItems = (sessions: any[]): ConversationItem[] => sessions.map(mapSessionToConversationItem)

  const reconcileCurrentConversation = ({
    conversationId,
    title,
    difyConversationId,
    messageIncrement,
  }: {
    conversationId: string
    title?: string
    difyConversationId?: string | null
    messageIncrement?: number
  }) => {
    setConversationList(currentList => produce(currentList, (draft) => {
      const current = draft.find(item => item.id === conversationId)
      if (!current) { return }

      if (title) { current.name = title }
      if (typeof difyConversationId !== 'undefined') { current.dify_conversation_id = difyConversationId }
      if (messageIncrement) { current.message_count = (current.message_count || 0) + messageIncrement }
      current.updated_at = new Date().toISOString()
    }))
  }

  const updateCurrentQA = ({
    responseItem,
    questionId,
    placeholderAnswerId,
    questionItem,
    responseItemIds,
  }: {
    responseItem: ChatItem
    questionId: string
    placeholderAnswerId: string
    questionItem: ChatItem
    responseItemIds?: Set<string>
  }) => {
    const answerIds = new Set<string>([responseItem.id, placeholderAnswerId])
    responseItemIds?.forEach(id => answerIds.add(id))

    // closesure new list is outdated.
    const newListWithAnswer = produce(
      getChatList().filter(item => !answerIds.has(item.id)),
      (draft) => {
        if (!draft.find(item => item.id === questionId)) { draft.push({ ...questionItem }) }

        draft.push({ ...responseItem })
      },
    )
    setChatList(newListWithAnswer)
  }

  const transformToServerFile = (fileItem: any) => {
    return {
      type: 'image',
      transfer_method: fileItem.transferMethod,
      url: fileItem.url,
      upload_file_id: fileItem.id,
    }
  }

  const getCurrentConversation = () => {
    const activeId = getCurrConversationId()
    return conversationList.find(item => item.id === activeId)
  }

  const handleSend = async (message: string, files?: VisionFile[]) => {
    if (isResponding) {
      notify({ type: 'info', message: t('app.errorMessage.waitForResponse') })
      return
    }
    const toServerInputs: Record<string, any> = {}
    if (currInputs) {
      Object.keys(currInputs).forEach((key) => {
        const value = currInputs[key]
        if (value.supportFileType) { toServerInputs[key] = transformToServerFile(value) }

        else if (value[0]?.supportFileType) { toServerInputs[key] = value.map((item: any) => transformToServerFile(item)) }

        else { toServerInputs[key] = value }
      })
    }

    let activeConversation = getCurrentConversation()
    const isDraftConversation = getCurrConversationId() === '-1'
    if (isDraftConversation) {
      activeConversation = await createNewChat(currInputs || undefined) || undefined
      if (!activeConversation) { return }
    }
    const activeConversationId = activeConversation?.id || getCurrConversationId()
    const nextTitle = buildSessionTitleFromMessage(message, t('app.chat.newChatDefaultName'))
    const shouldRenameBeforeSend = activeConversationId !== '-1' && isDefaultConversationTitle(activeConversation?.name)
    if (shouldRenameBeforeSend) {
      renameConversationLocally(activeConversationId, nextTitle)
      void persistConversationTitle(activeConversationId, nextTitle)
    }
    const data: Record<string, any> = {
      inputs: toServerInputs,
      query: message,
      conversation_id: activeConversation?.dify_conversation_id || null,
    }

    if (files && files?.length > 0) {
      data.files = files.map((item) => {
        if (item.transfer_method === TransferMethod.local_file) {
          return {
            ...item,
            url: '',
          }
        }
        return item
      })
    }

    // question
    const questionId = `question-${Date.now()}`
    const questionItem = {
      id: questionId,
      content: message,
      isAnswer: false,
      message_files: (files || []).filter((f: any) => f.type === 'image'),
    }

    const placeholderAnswerId = `answer-placeholder-${Date.now()}`
    const placeholderAnswerItem = {
      id: placeholderAnswerId,
      content: '',
      isAnswer: true,
    }

    const newList = [...getChatList(), questionItem, placeholderAnswerItem]
    setChatList(newList)

    let isAgentMode = false

    // answer
    const responseItem: ChatItem = {
      id: `${Date.now()}`,
      content: '',
      agent_thoughts: [],
      message_files: [],
      isAnswer: true,
    }
    const responseItemIds = new Set<string>([placeholderAnswerId, responseItem.id])
    let hasSetResponseId = false

    const prevTempNewConversationId = activeConversationId || getCurrConversationId() || '-1'
    let tempNewConversationId = ''
    let latestTaskId = ''

    const mergeResponseItem = (draftItem?: ChatItem) => ({
      ...(draftItem || {}),
      ...responseItem,
      workflowProcess: responseItem.workflowProcess || draftItem?.workflowProcess,
    })

    const updateResponseInCurrentChat = () => {
      setChatList(produce(getChatList(), (draft) => {
        const currentIndex = draft.findIndex(item =>
          responseItemIds.has(item.id),
        )
        if (currentIndex >= 0) {
          draft[currentIndex] = mergeResponseItem(draft[currentIndex])
          draft[currentIndex].id = responseItem.id
          for (let index = draft.length - 1; index >= 0; index--) {
            if (index !== currentIndex && responseItemIds.has(draft[index].id)) {
              draft.splice(index, 1)
            }
          }
          return
        }

        if (!draft.find(item => item.id === questionId)) { draft.push({ ...questionItem }) }
        draft.push({ ...responseItem })
      }))
    }

    setRespondingTrue()
    sendChatMessage(data, {
      getAbortController: (abortController) => {
        setAbortController(abortController)
      },
      onData: (message: string, isFirstMessage: boolean, { conversationId: newConversationId, messageId, taskId }: any) => {
        if (!isAgentMode) {
          responseItem.content = responseItem.content + message
        }
        else {
          const lastThought = responseItem.agent_thoughts?.[responseItem.agent_thoughts?.length - 1]
          if (lastThought) { lastThought.thought = lastThought.thought + message } // need immer setAutoFreeze
        }
        if (messageId && !hasSetResponseId) {
          responseItemIds.add(responseItem.id)
          responseItem.id = messageId
          responseItemIds.add(messageId)
          hasSetResponseId = true
        }

        if (isFirstMessage && newConversationId) { tempNewConversationId = newConversationId }

        if (taskId) { latestTaskId = taskId }
        setMessageTaskId(taskId)
        // has switched to other conversation
        if (prevTempNewConversationId !== getCurrConversationId()) {
          setIsRespondingConCurrCon(false)
          return
        }
        updateCurrentQA({
          responseItem,
          questionId,
          placeholderAnswerId,
          questionItem,
          responseItemIds,
        })
      },
      async onCompleted(hasError?: boolean) {
        if (hasError) { return }

        const userMsg = message
        const assistantMsg = responseItem.content || ''
        const persistedConversationId = activeConversationId
        const persistedConversation = getCurrentConversation() || activeConversation
        const shouldRenameLocalSession = shouldRenameBeforeSend || isDraftConversation || isDefaultConversationTitle(persistedConversation?.name)
        const nextDifyConversationId = tempNewConversationId || persistedConversation?.dify_conversation_id || null
        const messageIncrement = (userMsg ? 1 : 0) + (assistantMsg ? 1 : 0)

        // Persist messages to local session
        const persistMessages = async (sessionId: string) => {
          try {
            if (userMsg) {
              await addMessageToSession(sessionId, {
                role: 'user',
                content: userMsg,
                metadata: {
                  inputs: toServerInputs,
                  files: data.files || [],
                },
              })
            }
            if (assistantMsg) {
              await addMessageToSession(sessionId, {
                role: 'assistant',
                content: assistantMsg,
                dify_message_id: responseItem.id,
                metadata: {
                  retriever_resources: responseItem.retriever_resources || [],
                  workflow_run_id: responseItem.workflow_run_id || null,
                  task_id: latestTaskId || messageTaskId || null,
                },
              })
            }
          }
          catch (e) { console.error('Failed to save messages to session:', e) }
        }

        if (persistedConversationId === '-1') {
          console.error('Cannot persist messages before a local session is created.')
        }
        else if (getConversationIdChangeBecauseOfNew()) {
          try {
            if (tempNewConversationId && persistedConversationId !== '-1') {
              await updateSession(persistedConversationId, { dify_conversation_id: tempNewConversationId })
            }
            if (shouldRenameLocalSession) {
              await persistConversationTitle(persistedConversationId, nextTitle)
            }
            await persistMessages(persistedConversationId)
            reconcileCurrentConversation({
              conversationId: persistedConversationId,
              title: shouldRenameLocalSession ? nextTitle : undefined,
              difyConversationId: nextDifyConversationId,
              messageIncrement,
            })
            setExistConversationInfo({
              name: shouldRenameLocalSession ? nextTitle : (persistedConversation?.name || nextTitle),
              introduction: conversationIntroduction,
              suggested_questions: suggestedQuestions,
            })
            await refreshConversationList(persistedConversationId)
          }
          catch (e) { console.error('Failed to persist new local conversation:', e) }
        }
        else {
          // Existing conversation - persist messages and update Dify link if needed
          await persistMessages(persistedConversationId)
          if (tempNewConversationId && persistedConversationId !== '-1') {
            const currentItem = conversationList.find(item => item.id === persistedConversationId)
            if (!currentItem?.dify_conversation_id) {
              try { await updateSession(persistedConversationId, { dify_conversation_id: tempNewConversationId }) }
              catch (e) { console.error('Failed to update dify_conversation_id:', e) }
            }
          }
          if (shouldRenameLocalSession) {
            await persistConversationTitle(persistedConversationId, nextTitle)
            setExistConversationInfo({
              name: nextTitle,
              introduction: conversationIntroduction,
              suggested_questions: suggestedQuestions,
            })
          }
          reconcileCurrentConversation({
            conversationId: persistedConversationId,
            title: shouldRenameLocalSession ? nextTitle : undefined,
            difyConversationId: nextDifyConversationId,
            messageIncrement,
          })
          await refreshConversationList(persistedConversationId)
        }
        setConversationIdChangeBecauseOfNew(false)
        resetNewConversationInputs()
        setChatNotStarted()
        setRespondingFalse()
      },
      onFile(file) {
        const lastThought = responseItem.agent_thoughts?.[responseItem.agent_thoughts?.length - 1]
        if (lastThought) { lastThought.message_files = [...(lastThought as any).message_files, { ...file }] }

        updateCurrentQA({
          responseItem,
          questionId,
          placeholderAnswerId,
          questionItem,
          responseItemIds,
        })
      },
      onThought(thought) {
        isAgentMode = true
        const response = responseItem as any
        if (thought.message_id && !hasSetResponseId) {
          responseItemIds.add(responseItem.id)
          response.id = thought.message_id
          responseItemIds.add(thought.message_id)
          hasSetResponseId = true
        }
        // responseItem.id = thought.message_id;
        if (response.agent_thoughts.length === 0) {
          response.agent_thoughts.push(thought)
        }
        else {
          const lastThought = response.agent_thoughts[response.agent_thoughts.length - 1]
          // thought changed but still the same thought, so update.
          if (lastThought.id === thought.id) {
            thought.thought = lastThought.thought
            thought.message_files = lastThought.message_files
            responseItem.agent_thoughts![response.agent_thoughts.length - 1] = thought
          }
          else {
            responseItem.agent_thoughts!.push(thought)
          }
        }
        // has switched to other conversation
        if (prevTempNewConversationId !== getCurrConversationId()) {
          setIsRespondingConCurrCon(false)
          return false
        }

        updateCurrentQA({
          responseItem,
          questionId,
          placeholderAnswerId,
          questionItem,
          responseItemIds,
        })
      },
      onMessageEnd: (messageEnd) => {
        if (messageEnd.metadata?.annotation_reply) {
          responseItemIds.add(responseItem.id)
          responseItem.id = messageEnd.id
          responseItemIds.add(messageEnd.id)
          responseItem.annotation = ({
            id: messageEnd.metadata.annotation_reply.id,
            authorName: messageEnd.metadata.annotation_reply.account.name,
          } as AnnotationType)
          updateCurrentQA({
            responseItem,
            questionId,
            placeholderAnswerId,
            questionItem,
            responseItemIds,
          })
          return
        }
        if (messageEnd.id) {
          responseItemIds.add(responseItem.id)
          responseItem.id = messageEnd.id
          responseItemIds.add(messageEnd.id)
        }
        // save citations
        if (messageEnd.metadata?.retriever_resources) {
          responseItem.retriever_resources = messageEnd.metadata.retriever_resources as any

          const persistedConversationId = messageEnd.conversation_id || tempNewConversationId || currConversationId
          saveRetrieverResources(APP_ID, persistedConversationId, messageEnd.id, responseItem.retriever_resources || [])
        }

        updateCurrentQA({
          responseItem,
          questionId,
          placeholderAnswerId,
          questionItem,
          responseItemIds,
        })
      },
      onMessageReplace: (messageReplace) => {
        setChatList(produce(
          getChatList(),
          (draft) => {
            const current = draft.find(item => item.id === messageReplace.id)

            if (current) { current.content = messageReplace.answer }
          },
        ))
      },
      onError() {
        setRespondingFalse()
        // role back placeholder answer
        setChatList(produce(getChatList(), (draft) => {
          draft.splice(draft.findIndex(item => item.id === placeholderAnswerId), 1)
        }))
      },
      onWorkflowStarted: ({ workflow_run_id, task_id }) => {
        // taskIdRef.current = task_id
        if (task_id) { latestTaskId = task_id }
        responseItem.workflow_run_id = workflow_run_id
        responseItem.workflowProcess = {
          status: WorkflowRunningStatus.Running,
          tracing: [],
        }
        updateResponseInCurrentChat()
      },
      onWorkflowFinished: ({ data }) => {
        responseItem.workflowProcess = responseItem.workflowProcess || {
          status: WorkflowRunningStatus.Running,
          tracing: [],
        }
        responseItem.workflowProcess.status = data.status as WorkflowRunningStatus
        updateResponseInCurrentChat()
      },
      onNodeStarted: ({ data }) => {
        responseItem.workflowProcess = responseItem.workflowProcess || {
          status: WorkflowRunningStatus.Running,
          tracing: [],
        }
        responseItem.workflowProcess.tracing!.push(data as any)
        updateResponseInCurrentChat()
      },
      onNodeFinished: ({ data }) => {
        responseItem.workflowProcess = responseItem.workflowProcess || {
          status: WorkflowRunningStatus.Running,
          tracing: [],
        }
        const currentIndex = responseItem.workflowProcess.tracing!.findIndex(item => item.node_id === data.node_id)
        if (currentIndex >= 0) {
          responseItem.workflowProcess.tracing![currentIndex] = data as any
        }
        else {
          responseItem.workflowProcess.tracing!.push(data as any)
        }
        updateResponseInCurrentChat()
      },
    })
  }

  const handleFeedback = async (messageId: string, feedback: Feedbacktype) => {
    await updateFeedback({ url: `/messages/${messageId}/feedbacks`, body: { rating: feedback.rating } })
    const newChatList = chatList.map((item) => {
      if (item.id === messageId) {
        return {
          ...item,
          feedback,
        }
      }
      return item
    })
    setChatList(newChatList)
    notify({ type: 'success', message: t('common.api.success') })
  }

  // Refresh conversation list from local session store
  const refreshConversationList = async (preferredConversationId?: string) => {
    try {
      const sessions: any[] = await fetchSessions()
      const conversations: ConversationItem[] = toConversationItems(sessions)
      setConversationList(conversations)

      if (preferredConversationId && conversations.find(item => item.id === preferredConversationId)) {
        setCurrConversationId(preferredConversationId, APP_ID, true)
        return
      }

      // If current session was deleted, switch to new conversation
      if (!conversations.find(item => item.id === currConversationId) && currConversationId !== '-1') {
        if (conversations[0]) {
          setCurrConversationId(conversations[0].id, APP_ID, true)
        }
        else {
          setCurrConversationId('-1', APP_ID, false)
          setChatStarted()
          setChatList(generateNewChatListWithOpenStatement('', currInputs))
        }
      }
    }
    catch (e) { console.error('Failed to refresh session list:', e) }
  }

  const renderSidebar = () => {
    if (!APP_ID || !APP_INFO || !promptConfig) { return null }
    return (
      <Sidebar
        list={conversationList}
        onCurrentIdChange={handleConversationIdChange}
        currentId={currConversationId}
        copyRight={APP_INFO.copyright || APP_INFO.title}
        onSessionDeleted={refreshConversationList}
        onSessionRenamed={refreshConversationList}
      />
    )
  }

  if (appUnavailable) { return <AppUnavailable isUnknownReason={isUnknownReason} errMessage={!hasSetAppConfig ? 'Please set APP_ID in config/index.tsx' : ''} /> }

  if (!APP_ID || !APP_INFO || !promptConfig) { return <Loading type='app' /> }

  const totalMessages = conversationList.reduce((sum, item) => sum + (item.message_count || 0), 0)

  return (
    <div className='min-h-screen bg-[#eef5f1] text-slate-900'>
      <Header
        title={APP_INFO.title}
        isMobile={isMobile}
        onShowSideBar={showSidebar}
        onCreateNewChat={() => handleConversationIdChange('-1')}
      />
      <div className="relative flex overflow-hidden bg-[radial-gradient(circle_at_16%_0%,rgba(45,212,191,0.22),transparent_32%),radial-gradient(circle_at_84%_10%,rgba(14,165,233,0.16),transparent_34%),linear-gradient(135deg,#f8fffc_0%,#edf6f2_50%,#e8f0ee_100%)]">
        <div className='pointer-events-none absolute inset-0 opacity-[0.28]' style={{ backgroundImage: 'linear-gradient(rgba(15,23,42,0.08) 1px, transparent 1px), linear-gradient(90deg, rgba(15,23,42,0.08) 1px, transparent 1px)', backgroundSize: '36px 36px' }} />
        {/* sidebar */}
        {!isMobile && renderSidebar()}
        {isMobile && isShowSidebar && (
          <div className='fixed inset-0 z-50' style={{ backgroundColor: 'rgba(35, 56, 118, 0.2)' }} onClick={hideSidebar} >
            <div className='inline-block' onClick={e => e.stopPropagation()}>
              {renderSidebar()}
            </div>
          </div>
        )}
        {/* main */}
        <div className='relative flex h-[calc(100vh_-_4rem)] flex-grow flex-col overflow-y-auto'>
          <section className='mx-auto w-full max-w-[1120px] px-4 pt-5 pc:px-8'>
            <div className='overflow-hidden rounded-[2rem] border border-white/80 bg-white/72 p-5 shadow-[0_22px_70px_rgba(15,23,42,0.08)] backdrop-blur-xl'>
              <div className='flex flex-col gap-4 pc:flex-row pc:items-center pc:justify-between'>
                <div>
                  <div className='inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-800'>
                    <span className='h-2 w-2 rounded-full bg-emerald-500 shadow-[0_0_12px_rgba(16,185,129,0.8)]' />
                    智能检索系统
                  </div>
                  <h1 className='mt-3 text-2xl font-black tracking-[-0.03em] text-slate-950 pc:text-3xl'>面向本地知识库的智能问答与证据召回</h1>
                  <p className='mt-2 max-w-2xl text-sm leading-6 text-slate-600'>从上传文档、向量入库到多轮对话恢复，系统会把本地 Qdrant 检索结果与 Dify 工作流回答连接在同一条链路里。</p>
                </div>
                <div className='flex flex-col gap-3 pc:min-w-[360px]'>
                  <div className='grid grid-cols-3 gap-2'>
                  <div className='rounded-2xl border border-slate-100 bg-slate-50 px-3 py-3'>
                    <div className='text-xl font-black text-slate-900'>{conversationList.length}</div>
                    <div className='mt-1 text-[11px] font-medium text-slate-500'>本地会话</div>
                  </div>
                  <div className='rounded-2xl border border-emerald-100 bg-emerald-50 px-3 py-3'>
                    <div className='text-xl font-black text-emerald-800'>{totalMessages}</div>
                    <div className='mt-1 text-[11px] font-medium text-emerald-700'>历史消息</div>
                  </div>
                  <div className='rounded-2xl border border-cyan-100 bg-cyan-50 px-3 py-3'>
                    <div className='text-xl font-black text-cyan-800'>RAG</div>
                    <div className='mt-1 text-[11px] font-medium text-cyan-700'>检索链路</div>
                  </div>
                  </div>
                  <button
                    type='button'
                    aria-label='新建检索对话'
                    className='flex h-11 items-center justify-center rounded-2xl border border-slate-950 bg-slate-950 px-4 text-sm font-black text-emerald-100 shadow-[0_14px_34px_rgba(15,23,42,0.18)] transition hover:-translate-y-0.5 hover:bg-emerald-950'
                    onClick={() => handleConversationIdChange('-1')}
                  >
                    新建检索对话
                  </button>
                </div>
              </div>
            </div>
          </section>
          <ConfigSence
            conversationName={conversationName}
            hasSetInputs={hasSetInputs}
            isPublicVersion={isShowPrompt}
            siteInfo={APP_INFO}
            promptConfig={promptConfig}
            onStartChat={handleStartChat}
            canEditInputs={canEditInputs}
            savedInputs={currInputs as Record<string, any>}
            onInputsChange={setCurrInputs}
          ></ConfigSence>

          {
            hasSetInputs && (
              <div className='relative mx-auto mb-3.5 grow mobile:w-full pc:w-[860px] max-w-full px-3.5 pb-[188px]' ref={chatListDomRef}>
                <Chat
                  chatList={chatList}
                  onSend={handleSend}
                  onFeedback={handleFeedback}
                  isResponding={isResponding}
                  checkCanSend={checkCanSend}
                  visionConfig={visionConfig}
                  fileConfig={fileConfig}
                />
              </div>)
          }
        </div>
      </div>
    </div>
  )
}

export default React.memo(Main)
