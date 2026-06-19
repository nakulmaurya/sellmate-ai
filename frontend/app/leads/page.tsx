"use client"

import { useCallback, useEffect, useState } from "react"
import { api } from "@/lib/api"
import { getSeller } from "@/lib/auth"
import DashboardLayout from "../dashboard-layout"

interface Lead {
  id: string
  customer_name: string | null
  customer_id: string
  platform: string
  product_name: string | null
  estimated_value: number | null
  last_activity_at: string
  created_at: string
}

interface StageGroup {
  stage: string
  count: number
  leads: Lead[]
}

const STAGE_COLORS: Record<string, string> = {
  NEW: "bg-gray-100",
  INTERESTED: "bg-blue-50",
  NEGOTIATING: "bg-yellow-50",
  WON: "bg-green-50",
  LOST: "bg-red-50",
}

export default function LeadsPage() {
  const [groups, setGroups] = useState<StageGroup[]>([])
  const [selectedLead, setSelectedLead] = useState<Lead | null>(null)
  const [noteText, setNoteText] = useState("")
  const [history, setHistory] = useState<any[]>([])
  const seller = getSeller()

  const load = useCallback(async () => {
    if (!seller) return
    const data: any = await api.get("/api/dashboard/leads", { seller_id: seller.id })
    setGroups(data.grouped || [])
  }, [seller])

  useEffect(() => { load() }, [load])

  async function updateStage(leadId: string, stage: string) {
    if (!seller) return
    await api.patch(`/api/dashboard/leads/${leadId}/stage`, { seller_id: seller.id, stage })
    load()
    setSelectedLead(null)
  }

  async function addNote() {
    if (!seller || !selectedLead || !noteText.trim()) return
    await api.post(`/api/dashboard/leads/${selectedLead.id}/notes`, { seller_id: seller.id, note: noteText })
    setNoteText("")
    const data: any = await api.get(`/api/dashboard/leads/${selectedLead.id}/history`)
    setHistory(data)
  }

  async function showLeadInfo(lead: Lead) {
    setSelectedLead(lead)
    setNoteText("")
    const data: any = await api.get(`/api/dashboard/leads/${lead.id}/history`)
    setHistory(data || [])
  }

  return (
    <DashboardLayout>
      <h1 className="text-xl font-bold mb-4">Leads</h1>
      <div className="flex gap-4">
        <div className="flex-1 grid grid-cols-5 gap-3">
          {groups.map((g) => (
            <div key={g.stage} className={`rounded-lg p-3 ${STAGE_COLORS[g.stage] || "bg-gray-50"}`}>
              <div className="font-medium text-sm mb-2">{g.stage} ({g.count})</div>
              <div className="space-y-2">
                {g.leads.map((lead) => (
                  <div
                    key={lead.id}
                    onClick={() => showLeadInfo(lead)}
                    className="bg-white rounded border p-2 cursor-pointer hover:shadow text-xs"
                  >
                    <div className="font-medium">{lead.customer_name || lead.customer_id}</div>
                    {lead.product_name && <div className="text-gray-500">{lead.product_name}</div>}
                    {lead.estimated_value && <div className="text-gray-500">₹{lead.estimated_value}</div>}
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
        {selectedLead && (
          <div className="w-72 bg-white rounded-lg border p-4 space-y-3">
            <h3 className="font-medium">{selectedLead.customer_name || selectedLead.customer_id}</h3>
            <div className="text-xs text-gray-500 space-y-1">
              <p>Platform: {selectedLead.platform}</p>
              {selectedLead.product_name && <p>Product: {selectedLead.product_name}</p>}
              {selectedLead.estimated_value && <p>Value: ₹{selectedLead.estimated_value}</p>
}
            </div>
            <div className="flex gap-1 flex-wrap">
              {["NEW", "INTERESTED", "NEGOTIATING", "WON", "LOST"].map((s) => (
                <button key={s} onClick={() => updateStage(selectedLead.id, s)} className="text-xs px-2 py-1 bg-gray-100 rounded hover:bg-gray-200">
                  {s}
                </button>
              ))}
            </div>
            <div>
              <textarea
                value={noteText}
                onChange={(e) => setNoteText(e.target.value)}
                placeholder="Add note..."
                className="w-full border rounded px-2 py-1 text-xs"
                rows={2}
              />
              <button onClick={addNote} className="mt-1 text-xs px-3 py-1 bg-blue-600 text-white rounded">Add</button>
            </div>
            {history.length > 0 && (
              <div>
                <h4 className="text-xs font-medium mb-1">History</h4>
                {history.map((h: any) => (
                  <p key={h.id} className="text-xs text-gray-500">{h.from_stage || "?"} → {h.to_stage}</p>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </DashboardLayout>
  )
}
