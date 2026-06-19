"use client"

import { useCallback, useEffect, useState } from "react"
import { api } from "@/lib/api"
import DashboardLayout from "../dashboard-layout"

interface Product {
  id: string
  name: string
  description: string
  price: number
  floor_price: number
  stock: number
  created_at: string
}

export default function ProductsPage() {
  const [products, setProducts] = useState<Product[]>([])
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState<Product | null>(null)
  const [name, setName] = useState("")
  const [description, setDescription] = useState("")
  const [price, setPrice] = useState("")
  const [floorPrice, setFloorPrice] = useState("")
  const [stock, setStock] = useState("0")
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    const data: any = await api.get("/api/products")
    setProducts(data.items || [])
    setLoading(false)
  }, [])

  useEffect(() => { load() }, [load])

  function openCreate() {
    setEditing(null)
    setName(""); setDescription(""); setPrice(""); setFloorPrice(""); setStock("0")
    setShowForm(true)
  }

  function openEdit(p: Product) {
    setEditing(p)
    setName(p.name); setDescription(p.description)
    setPrice(String(p.price)); setFloorPrice(String(p.floor_price)); setStock(String(p.stock))
    setShowForm(true)
  }

  async function handleSave() {
    const body = { name, description, price: parseFloat(price), floor_price: parseFloat(floorPrice), stock: parseInt(stock) }
    if (editing) {
      await api.put(`/api/products/${editing.id}`, {}, body)
    } else {
      await api.post("/api/products", {}, body)
    }
    setShowForm(false)
    load()
  }

  async function handleDelete(id: string) {
    if (!confirm("Delete this product?")) return
    await api.delete(`/api/products/${id}`)
    load()
  }

  return (
    <DashboardLayout>
      <div className="flex justify-between items-center mb-4">
        <h1 className="text-xl font-bold">Products</h1>
        <button onClick={openCreate} className="px-4 py-2 bg-blue-600 text-white rounded-md text-sm">
          Add Product
        </button>
      </div>

      {showForm && (
        <div className="mb-6 bg-white p-4 rounded-lg border space-y-3">
          <input placeholder="Name" value={name} onChange={(e) => setName(e.target.value)} className="w-full border rounded-md px-3 py-2 text-sm" />
          <textarea placeholder="Description" value={description} onChange={(e) => setDescription(e.target.value)} className="w-full border rounded-md px-3 py-2 text-sm" rows={2} />
          <div className="flex gap-2">
            <input type="number" step="0.01" placeholder="Price" value={price} onChange={(e) => setPrice(e.target.value)} className="flex-1 border rounded-md px-3 py-2 text-sm" />
            <input type="number" step="0.01" placeholder="Floor Price" value={floorPrice} onChange={(e) => setFloorPrice(e.target.value)} className="flex-1 border rounded-md px-3 py-2 text-sm" />
            <input type="number" placeholder="Stock" value={stock} onChange={(e) => setStock(e.target.value)} className="w-20 border rounded-md px-3 py-2 text-sm" />
          </div>
          <div className="flex gap-2">
            <button onClick={handleSave} className="px-4 py-2 bg-blue-600 text-white rounded-md text-sm">Save</button>
            <button onClick={() => setShowForm(false)} className="px-4 py-2 bg-gray-200 rounded-md text-sm">Cancel</button>
          </div>
        </div>
      )}

      {loading ? (
        <p className="text-sm text-gray-500">Loading...</p>
      ) : products.length === 0 ? (
        <p className="text-sm text-gray-500">No products yet</p>
      ) : (
        <div className="grid gap-3">
          {products.map((p) => (
            <div key={p.id} className="bg-white rounded-lg border p-4 flex justify-between items-center">
              <div>
                <h3 className="font-medium">{p.name}</h3>
                <p className="text-sm text-gray-500">₹{p.price} · floor ₹{p.floor_price} · stock {p.stock}</p>
              </div>
              <div className="flex gap-2">
                <button onClick={() => openEdit(p)} className="text-sm text-blue-600">Edit</button>
                <button onClick={() => handleDelete(p.id)} className="text-sm text-red-600">Delete</button>
              </div>
            </div>
          ))}
        </div>
      )}
    </DashboardLayout>
  )
}
