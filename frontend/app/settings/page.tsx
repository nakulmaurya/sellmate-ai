"use client"

import { useCallback, useEffect, useState } from "react"
import { api } from "@/lib/api"
import { getSeller } from "@/lib/auth"
import DashboardLayout from "../dashboard-layout"

interface Settings {
  id: string
  name: string
  email: string
  n8n_webhook_url: string | null
  upi_id: string | null
  bank_account: string | null
  payment_mode: string
  instagram_enabled: boolean
  floor_price_buffer: number
}

export default function SettingsPage() {
  const [settings, setSettings] = useState<Settings | null>(null)
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState("")
  const seller = getSeller()

  const load = useCallback(async () => {
    const s: any = await api.get("/api/auth/me")
    setSettings(s)
  }, [])

  useEffect(() => { load() }, [load])

  async function handleSave() {
    if (!settings) return
    setSaving(true)
    setMessage("")
    try {
      const updated: any = await api.put("/api/auth/me", {
        name: settings.name,
        n8n_webhook_url: settings.n8n_webhook_url || undefined,
        upi_id: settings.upi_id || undefined,
        bank_account: settings.bank_account || undefined,
        payment_mode: settings.payment_mode,
        instagram_enabled: settings.instagram_enabled,
        floor_price_buffer: settings.floor_price_buffer,
      })
      setSettings(updated)
      setMessage("Saved!")
    } catch (err: any) {
      setMessage(err.message)
    } finally {
      setSaving(false)
    }
  }

  if (!settings) return <DashboardLayout><p className="text-sm text-gray-500">Loading...</p></DashboardLayout>

  return (
    <DashboardLayout>
      <h1 className="text-xl font-bold mb-4">Settings</h1>
      <div className="max-w-lg space-y-4">
        <div>
          <label className="block text-sm font-medium text-gray-700">Name</label>
          <input value={settings.name} onChange={(e) => setSettings({ ...settings, name: e.target.value })}
            className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">Email</label>
          <input value={settings.email} disabled
            className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-sm bg-gray-50" />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">n8n Webhook URL</label>
          <input value={settings.n8n_webhook_url || ""} onChange={(e) => setSettings({ ...settings, n8n_webhook_url: e.target.value || null })}
            className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">UPI ID</label>
          <input value={settings.upi_id || ""} onChange={(e) => setSettings({ ...settings, upi_id: e.target.value || null })}
            className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">Bank Account</label>
          <input value={settings.bank_account || ""} onChange={(e) => setSettings({ ...settings, bank_account: e.target.value || null })}
            className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">Payment Mode</label>
          <select value={settings.payment_mode} onChange={(e) => setSettings({ ...settings, payment_mode: e.target.value })}
            className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-sm">
            <option value="manual">Manual</option>
            <option value="auto">Auto</option>
          </select>
        </div>
        <div className="flex items-center gap-2">
          <input type="checkbox" checked={settings.instagram_enabled}
            onChange={(e) => setSettings({ ...settings, instagram_enabled: e.target.checked })} />
          <label className="text-sm font-medium text-gray-700">Instagram Enabled</label>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">Floor Price Buffer ({settings.floor_price_buffer})</label>
          <input type="range" min="0" max="0.5" step="0.01" value={settings.floor_price_buffer}
            onChange={(e) => setSettings({ ...settings, floor_price_buffer: parseFloat(e.target.value) })}
            className="mt-1 block w-full" />
        </div>
        {message && <p className="text-sm text-green-600">{message}</p>}
        <button onClick={handleSave} disabled={saving}
          className="px-4 py-2 bg-blue-600 text-white rounded-md text-sm disabled:opacity-50">
          {saving ? "Saving..." : "Save"}
        </button>
      </div>
    </DashboardLayout>
  )
}
