"use client"

import { useCallback, useEffect, useState } from "react"
import { api } from "@/lib/api"
import { getSeller } from "@/lib/auth"
import DashboardLayout from "../dashboard-layout"

interface Analytics {
  total_conversations: number
  active_conversations: number
  total_leads: number
  won_leads: number
  total_revenue: number
  paused_conversations: number
}

export default function AnalyticsPage() {
  const [data, setData] = useState<Analytics | null>(null)
  const seller = getSeller()

  const load = useCallback(async () => {
    if (!seller) return
    const d: any = await api.get("/api/dashboard/analytics", { seller_id: seller.id })
    setData(d)
  }, [seller])

  useEffect(() => { load() }, [load])

  const cards = [
    { label: "Total Conversations", value: data?.total_conversations ?? "-" },
    { label: "Active Conversations", value: data?.active_conversations ?? "-" },
    { label: "Paused", value: data?.paused_conversations ?? "-" },
    { label: "Total Leads", value: data?.total_leads ?? "-" },
    { label: "Won Leads", value: data?.won_leads ?? "-" },
    { label: "Revenue", value: data ? `₹${data.total_revenue.toLocaleString()}` : "-" },
  ]

  return (
    <DashboardLayout>
      <h1 className="text-xl font-bold mb-4">Analytics</h1>
      <div className="grid grid-cols-3 gap-4">
        {cards.map((c) => (
          <div key={c.label} className="bg-white rounded-lg border p-4">
            <div className="text-sm text-gray-500">{c.label}</div>
            <div className="text-2xl font-bold mt-1">{c.value}</div>
          </div>
        ))}
      </div>
    </DashboardLayout>
  )
}
