import api from './api'

export interface AiAskPayload {
  question: string
  analysis_session_id?: string
  session_id?: string | null  // explicit AI session ID; null or omit = new chat
}

export interface AiAskResponse {
  answer: string
  session_id: string
}

export interface AiSession {
  id: string
  analysis_session_id: string | null
  title: string | null
  created_at: string
  message_count: number
}

export interface AiMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  created_at: string
}

export interface AiDocument {
  source_file: string
  doc_type: string
  chunk_count: number
  created_at: string
}

export interface AiIngestResponse {
  chunks_indexed: number
  source_file: string
}

export const aiApi = {
  ask: (data: AiAskPayload) =>
    api.post<AiAskResponse>('/ai/ask', data),

  sessions: () =>
    api.get<AiSession[]>('/ai/sessions'),

  messages: (sessionId: string) =>
    api.get<AiMessage[]>(`/ai/sessions/${sessionId}/messages`),

  ingest: (file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post<AiIngestResponse>('/ai/ingest', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 300000,
    })
  },

  documents: () =>
    api.get<AiDocument[]>('/ai/documents'),

  deleteDocument: (sourceFile: string) =>
    api.delete(`/ai/documents/${encodeURIComponent(sourceFile)}`),

  deleteSession: (sessionId: string) =>
    api.delete(`/ai/sessions/${sessionId}`),
}
