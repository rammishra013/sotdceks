import { useState, useRef, useEffect, useCallback } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import {
  Send,
  Bot,
  User,
  Upload,
  Trash2,
  FileText,
  MessageSquare,
  Database,
  Loader2,
} from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import { aiApi } from '@/services/aiApi'
import type { AiMessage, AiSession } from '@/services/aiApi'
import { useAuthStore } from '@/stores/authStore'
import toast from 'react-hot-toast'

// ---------------------------------------------------------------------------
// Chat message bubble
// ---------------------------------------------------------------------------
function ChatBubble({ message }: { message: AiMessage }) {
  const isUser = message.role === 'user'
  return (
    <div className={`flex gap-3 ${isUser ? 'flex-row-reverse' : ''}`}>
      <div
        className={`w-8 h-8 rounded-full flex-shrink-0 flex items-center justify-center ${
          isUser ? 'bg-v-blue/20' : 'bg-v-purple/20'
        }`}
      >
        {isUser ? (
          <User size={16} className="text-v-blue" />
        ) : (
          <Bot size={16} className="text-v-purple" />
        )}
      </div>
      <div
        className={`max-w-[75%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
          isUser
            ? 'bg-v-blue text-white rounded-br-md'
            : 'bg-v-panel border border-v-grid/30 text-v-text rounded-bl-md'
        }`}
      >
        {isUser ? (
          <div className="whitespace-pre-wrap">{message.content}</div>
        ) : (
          <ReactMarkdown
            components={{
              p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,
              strong: ({ children }) => <strong className="font-semibold text-v-text">{children}</strong>,
              em: ({ children }) => <em className="italic">{children}</em>,
              ul: ({ children }) => <ul className="mb-2 pl-4 list-disc space-y-0.5">{children}</ul>,
              ol: ({ children }) => <ol className="mb-2 pl-4 list-decimal space-y-0.5">{children}</ol>,
              li: ({ children }) => <li className="text-sm">{children}</li>,
              h3: ({ children }) => <h3 className="font-semibold text-v-text mt-3 mb-1">{children}</h3>,
              h4: ({ children }) => <h4 className="font-medium text-v-text mt-2 mb-1">{children}</h4>,
              code: ({ children }) => <code className="bg-v-bg px-1 py-0.5 rounded text-xs font-mono">{children}</code>,
            }}
          >
            {message.content}
          </ReactMarkdown>
        )}
        <p
          className={`text-[10px] mt-1 ${
            isUser ? 'text-white/60' : 'text-v-muted'
          }`}
        >
          {new Date(message.created_at).toLocaleTimeString([], {
            hour: '2-digit',
            minute: '2-digit',
          })}
        </p>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Main page
// ---------------------------------------------------------------------------
export default function AiChatPage() {
  const queryClient = useQueryClient()
  const { user } = useAuthStore()
  const [searchParams] = useSearchParams()
  const isDeveloper = user?.roles?.includes('developer')

  const [activeTab, setActiveTab] = useState<'chat' | 'knowledge'>(
    searchParams.get('tab') === 'knowledge' && isDeveloper ? 'knowledge' : 'chat',
  )
  const [question, setQuestion] = useState('')
  const [localMessages, setLocalMessages] = useState<AiMessage[]>([])
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  // ── Sessions ──
  const { data: sessions } = useQuery({
    queryKey: ['ai-sessions'],
    queryFn: () => aiApi.sessions().then((r) => r.data),
    staleTime: 30000,
  })

  // ── Messages for active session ──
  const { data: sessionMessages } = useQuery({
    queryKey: ['ai-messages', activeSessionId],
    queryFn: () =>
      activeSessionId
        ? aiApi.messages(activeSessionId).then((r) => r.data)
        : Promise.resolve([]),
    enabled: !!activeSessionId,
    staleTime: 10000,
  })

  // ── Documents (admin) ──
  const { data: documents } = useQuery({
    queryKey: ['ai-documents'],
    queryFn: () => aiApi.documents().then((r) => r.data),
    enabled: isDeveloper === true,
    staleTime: 30000,
  })

  // When server messages are loaded for the active session, prefer them.
  // Fall back to local optimistic messages while the query is in-flight or for new chats.
  const displayMessages =
    activeSessionId && sessionMessages && sessionMessages.length > 0
      ? sessionMessages
      : localMessages

  // Auto-scroll
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [displayMessages])

  // ── Ask mutation ──
  const askMutation = useMutation({
    mutationFn: (q: string) =>
      aiApi.ask({ question: q, session_id: activeSessionId }),
    onSuccess: (res) => {
      const sessionId = res.data.session_id
      // Switch to the (possibly new) session so messages are loaded from server
      setActiveSessionId(sessionId)
      // Keep local optimistic messages until server messages load
      setLocalMessages((prev) => [
        ...prev,
        {
          id: crypto.randomUUID(),
          role: 'assistant' as const,
          content: res.data.answer,
          created_at: new Date().toISOString(),
        },
      ])
      queryClient.invalidateQueries({ queryKey: ['ai-sessions'] })
      queryClient.invalidateQueries({
        queryKey: ['ai-messages', sessionId],
      })
    },
    onError: () => {
      toast.error('Failed to get AI response')
    },
  })

  const handleSend = useCallback(() => {
    const q = question.trim()
    if (!q || askMutation.isPending) return

    // Add user message optimistically
    setLocalMessages((prev) => [
      ...prev,
      {
        id: crypto.randomUUID(),
        role: 'user',
        content: q,
        created_at: new Date().toISOString(),
      },
    ])
    setQuestion('')
    askMutation.mutate(q)
  }, [question, askMutation])

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const startNewChat = () => {
    // Reset to a blank slate — the next ask will create a fresh backend session
    setActiveSessionId(null)
    setLocalMessages([])
  }

  const selectSession = (s: AiSession) => {
    // Load an existing session; clear local messages so server messages show
    setActiveSessionId(s.id)
    setLocalMessages([])
  }

  // ── Ingest mutation ──
  const ingestMutation = useMutation({
    mutationFn: (file: File) => aiApi.ingest(file),
    onSuccess: (res) => {
      toast.success(
        `Indexed ${res.data.chunks_indexed} chunks from ${res.data.source_file}`,
      )
      queryClient.invalidateQueries({ queryKey: ['ai-documents'] })
    },
    onError: () => toast.error('Failed to ingest document'),
  })

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) {
      ingestMutation.mutate(file)
      e.target.value = ''
    }
  }

  // ── Delete document mutation ──
  const deleteMutation = useMutation({
    mutationFn: (sourceFile: string) => aiApi.deleteDocument(sourceFile),
    onSuccess: () => {
      toast.success('Document removed')
      queryClient.invalidateQueries({ queryKey: ['ai-documents'] })
    },
    onError: () => toast.error('Failed to delete document'),
  })

  // ── Delete session mutation ──
  const deleteSessionMutation = useMutation({
    mutationFn: (sessionId: string) => aiApi.deleteSession(sessionId),
    onSuccess: (_res, sessionId) => {
      toast.success('Chat session deleted')
      if (activeSessionId === sessionId) {
        setActiveSessionId(null)
        setLocalMessages([])
      }
      queryClient.invalidateQueries({ queryKey: ['ai-sessions'] })
    },
    onError: () => toast.error('Failed to delete session'),
  })

  const [deleteSessionConfirm, setDeleteSessionConfirm] = useState<string | null>(null)

  // ── RENDER ──
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-v-text">AI Agent</h1>
          <p className="text-sm text-v-muted mt-1">
            Ask questions about bearing analysis, equipment health &amp; maintenance
          </p>
        </div>
        {isDeveloper && (
          <div className="flex gap-2">
            <button
              onClick={() => setActiveTab('chat')}
              className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
                activeTab === 'chat'
                  ? 'bg-v-blue text-white'
                  : 'bg-v-panel text-v-muted border border-v-grid/30 hover:text-v-text'
              }`}
            >
              <MessageSquare size={14} className="inline mr-1.5 -mt-0.5" />
              Chat
            </button>
            <button
              onClick={() => setActiveTab('knowledge')}
              className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
                activeTab === 'knowledge'
                  ? 'bg-v-blue text-white'
                  : 'bg-v-panel text-v-muted border border-v-grid/30 hover:text-v-text'
              }`}
            >
              <Database size={14} className="inline mr-1.5 -mt-0.5" />
              Knowledge Base
            </button>
          </div>
        )}
      </div>

      {/* ── CHAT TAB ── */}
      {activeTab === 'chat' && (
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-4" style={{ height: 'calc(100vh - 200px)' }}>
          {/* Session sidebar */}
          <div className="card p-3 overflow-y-auto lg:col-span-1 hidden lg:block">
            <button
              onClick={startNewChat}
              className="btn-primary w-full text-sm mb-3 flex items-center justify-center gap-2"
            >
              <MessageSquare size={14} /> New Chat
            </button>
            <div className="space-y-1">
              {sessions?.map((s) => (
                <div
                  key={s.id}
                  className={`group w-full text-left px-3 py-2.5 rounded-lg text-sm transition-colors cursor-pointer ${
                    activeSessionId === s.id
                      ? 'bg-v-blue/10 text-v-blue font-medium'
                      : 'text-v-muted hover:text-v-text hover:bg-v-grid/20'
                  }`}
                  onClick={() => selectSession(s)}
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 min-w-0">
                      <MessageSquare size={14} className="flex-shrink-0" />
                      <span className="truncate">
                        {s.title || (s.analysis_session_id ? 'Analysis session' : 'Chat session')}
                      </span>
                    </div>
                    {deleteSessionConfirm === s.id ? (
                      <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
                        <button
                          className="text-[10px] px-1.5 py-0.5 bg-v-red text-white rounded"
                          onClick={() => deleteSessionMutation.mutate(s.id)}
                          disabled={deleteSessionMutation.isPending}
                        >
                          {deleteSessionMutation.isPending ? '...' : 'Yes'}
                        </button>
                        <button
                          className="text-[10px] px-1.5 py-0.5 bg-v-panel text-v-muted rounded border border-v-grid/30"
                          onClick={() => setDeleteSessionConfirm(null)}
                        >
                          No
                        </button>
                      </div>
                    ) : (
                      <button
                        className="opacity-0 group-hover:opacity-100 p-1 text-v-muted hover:text-v-red hover:bg-v-red/10 rounded transition-all"
                        onClick={(e) => {
                          e.stopPropagation()
                          setDeleteSessionConfirm(s.id)
                        }}
                        title="Delete session"
                      >
                        <Trash2 size={12} />
                      </button>
                    )}
                  </div>
                  <p className="text-[10px] text-v-muted mt-0.5">
                    {s.message_count} messages ·{' '}
                    {new Date(s.created_at).toLocaleDateString()}
                  </p>
                </div>
              ))}
              {!sessions?.length && (
                <p className="text-xs text-v-muted text-center py-6">
                  No conversations yet
                </p>
              )}
            </div>
          </div>

          {/* Chat area */}
          <div className="card p-0 flex flex-col lg:col-span-3 overflow-hidden">
            {/* Messages */}
            <div className="flex-1 overflow-y-auto p-4 space-y-4">
              {displayMessages.length === 0 && (
                <div className="flex flex-col items-center justify-center h-full text-center py-20">
                  <div className="w-16 h-16 rounded-2xl bg-v-purple/10 flex items-center justify-center mb-4">
                    <Bot size={32} className="text-v-purple" />
                  </div>
                  <h3 className="text-lg font-semibold text-v-text mb-1">
                    NEXORA AI Assistant
                  </h3>
                  <p className="text-sm text-v-muted max-w-md">
                    Ask me about bearing conditions, vibration analysis results,
                    fault diagnosis, or maintenance recommendations.
                  </p>
                </div>
              )}
              {displayMessages.map((msg) => (
                <ChatBubble key={msg.id} message={msg} />
              ))}
              {askMutation.isPending && (
                <div className="flex gap-3">
                  <div className="w-8 h-8 rounded-full bg-v-purple/20 flex items-center justify-center">
                    <Bot size={16} className="text-v-purple" />
                  </div>
                  <div className="bg-v-panel border border-v-grid/30 rounded-2xl rounded-bl-md px-4 py-3">
                    <Loader2 size={18} className="animate-spin text-v-purple" />
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>

            {/* Input */}
            <div className="border-t border-v-grid/30 p-4">
              <div className="flex gap-2">
                <textarea
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="Ask a question..."
                  rows={1}
                  className="input-field resize-none min-h-[42px] max-h-32"
                />
                <button
                  onClick={handleSend}
                  disabled={!question.trim() || askMutation.isPending}
                  className="btn-primary px-4 flex-shrink-0"
                >
                  <Send size={18} />
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ── KNOWLEDGE BASE TAB ── */}
      {activeTab === 'knowledge' && isDeveloper && (
        <div className="space-y-4">
          {/* Upload area */}
          <div className="card">
            <h2 className="text-lg font-semibold text-v-text mb-3">
              Upload Document
            </h2>
            <p className="text-sm text-v-muted mb-4">
              Upload PDF, DOCX, CSV, TXT or MD files to grow the AI knowledge
              base.
            </p>
            <div
              className="border-2 border-dashed border-v-grid/50 rounded-xl p-8 text-center cursor-pointer hover:border-v-blue/50 transition-colors"
              onClick={() => fileInputRef.current?.click()}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault()
                const file = e.dataTransfer.files[0]
                if (file) ingestMutation.mutate(file)
              }}
            >
              <input
                ref={fileInputRef}
                type="file"
                className="hidden"
                accept=".pdf,.docx,.csv,.txt,.md"
                onChange={handleFileUpload}
              />
              {ingestMutation.isPending ? (
                <Loader2
                  size={32}
                  className="animate-spin text-v-blue mx-auto mb-2"
                />
              ) : (
                <Upload size={32} className="text-v-muted mx-auto mb-2" />
              )}
              <p className="text-sm text-v-muted">
                {ingestMutation.isPending
                  ? 'Processing document...'
                  : 'Click or drag a file here to upload'}
              </p>
            </div>
          </div>

          {/* Document list */}
          <div className="card">
            <h2 className="text-lg font-semibold text-v-text mb-3">
              Indexed Documents
            </h2>
            {documents && documents.length > 0 ? (
              <div className="space-y-2">
                {documents.map((doc) => (
                  <div
                    key={doc.source_file}
                    className="flex items-center justify-between py-3 px-4 rounded-lg bg-v-bg border border-v-grid/20"
                  >
                    <div className="flex items-center gap-3">
                      <FileText size={18} className="text-v-blue" />
                      <div>
                        <p className="text-sm font-medium text-v-text">
                          {doc.source_file}
                        </p>
                        <p className="text-xs text-v-muted">
                          {doc.doc_type} · {doc.chunk_count} chunks ·{' '}
                          {new Date(doc.created_at).toLocaleDateString()}
                        </p>
                      </div>
                    </div>
                    <button
                      onClick={() => deleteMutation.mutate(doc.source_file)}
                      disabled={deleteMutation.isPending}
                      className="p-2 text-v-red hover:bg-v-red/10 rounded-lg transition-colors"
                    >
                      <Trash2 size={16} />
                    </button>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-v-muted text-center py-8">
                No documents indexed yet. Upload a file to get started.
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
