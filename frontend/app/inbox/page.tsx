"use client"

import { useCallback, useEffect, useState } from "react"
import { api } from "@/lib/api"
import DashboardLayout from "../dashboard-layout"

interface Conversation {
  id: string
  customer_id: string
  platform: string
  state: string
  urgency: string
  ai_paused: boolean
  last_customer_message: string | null
  last_reply: string | null
  updated_at: string
}

interface Message {
  id: string
  role: string
  content: string
  created_at: string
}

export default function InboxPage() {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [selected, setSelected] = useState<string | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [replyText, setReplyText] = useState("")
  const [loading, setLoading] = useState(true)

  const loadConversations = useCallback(async () => {
    const data: any = await api.get("/api/conversations")
    setConversations(data.items || [])
    setLoading(false)
  }, [])

  const loadMessages = useCallback(async (convId: string) => {
    const data: any = await api.get(`/api/conversations/${convId}/messages`)
    setMessages(data.items || [])
  }, [])

  useEffect(() => { loadConversations() }, [loadConversations])

  function selectConversation(id: string) {
    setSelected(id)
    loadMessages(id)
  }

  async function handleTakeover(id: string) {
    await api.post(`/api/conversations/${id}/takeover`)
    loadConversations()
  }

  async function handleResume(id: string) {
    await api.post(`/api/conversations/${id}/resume`)
    loadConversations()
  }

  async function handleManualReply() {
    if (!selected || !replyText.trim()) return
    await api.post(`/api/conversations/${selected}/manual-reply`, { text: replyText })
    setReplyText("")
    loadMessages(selected)
    loadConversations()
  }

  const stateColors: Record<string, string> = {
    ESCALATED: "text-red-600",
    COMPLAINT: "text-orange-500",
    COMMITTED: "text-green-600",
    PAID: "text-green-700",
    HANDED_OFF: "text-blue-600",
    NEGOTIATING: "text-yellow-600",
  }

  return (
    <DashboardLayout>
      <h1 className="text-xl font-bold mb-4">Inbox</h1>
      <div className="flex gap-4 h-[calc(100vh-8rem)]">
        <div className="w-1/3 border rounded-lg overflow-y-auto bg-white">
          {loading ? (
            <p className="p-4 text-sm text-gray-500">Loading...</p>
          ) : conversations.length === 0 ? (
            <p className="p-4 text-sm text-gray-500">No conversations</p>
          ) : (
            conversations.map((c) => (
              <div
                key={c.id}
                onClick={() => selectConversation(c.id)}
                className={`p-3 border-b cursor-pointer hover:bg-gray-50 ${selected === c.id ? "bg-blue-50" : ""}`}
              >
                <div className="flex justify-between items-center">
                  <span className="font-medium text-sm">{c.customer_id}</span>
                  <span className={`text-xs font-medium ${stateColors[c.state] || "text-gray-500"}`}>{c.state}</span>
                </div>
                <p className="text-xs text-gray-500 truncate mt-1">{c.last_customer_message || "(no message)"}</p>
                {c.ai_paused && <span className="text-xs text-orange-500 font-medium">AI Paused</span>}
              </div>
            ))
          )}
        </div>
        <div className="flex-1 border rounded-lg bg-white flex flex-col">
          {selected ? (
            <>
              <div className="p-3 border-b flex gap-2">
                {conversations.find((c) => c.id === selected)?.ai_paused ? (
                  <button onClick={() => handleResume(selected)} className="text-xs px-3 py-1 bg-green-600 text-white rounded">
                    Resume AI
                  </button>
                ) : (
                  <button onClick={() => handleTakeover(selected)} className="text-xs px-3 py-1 bg-orange-500 text-white rounded">
                    Takeover
                  </button>
                )}
              </div>
              <div className="flex-1 overflow-y-auto p-3 space-y-3">
                {messages.map((m) => (
                  <div key={m.id} className={`flex ${m.role === "user" ? "justify-start" : "justify-end"}`}>
                    <div
                      className={`max-w-[70%] rounded-lg px-3 py-2 text-sm ${
                        m.role === "user" ? "bg-gray-100" : "bg-blue-100"
                      }`}
                    >
                      <p className="text-xs text-gray-500 mb-1">{m.role}</p>
                      <p>{m.content}</p>
                    </div>
                  </div>
                ))}
              </div>
              <div className="p-3 border-t flex gap-2">
                <input
                  value={replyText}
                  onChange={(e) => setReplyText(e.target.value)}
                  placeholder="Type a reply..."
                  className="flex-1 border rounded-md px-3 py-2 text-sm"
                  onKeyDown={(e) => e.key === "Enter" && handleManualReply()}
                />
                <button onClick={handleManualReply} className="px-4 py-2 bg-blue-600 text-white rounded-md text-sm">
                  Send
                </button>
              </div>
            </>
          ) : (
            <div className="flex-1 flex items-center justify-center text-sm text-gray-500">Select a conversation</div>
          )}
        </div>
      </div>
    </DashboardLayout>
  )
}
