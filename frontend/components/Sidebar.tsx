"use client"

import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import { clearAuth } from "@/lib/auth"

const links = [
  { href: "/inbox", label: "Inbox" },
  { href: "/products", label: "Products" },
  { href: "/leads", label: "Leads" },
  { href: "/analytics", label: "Analytics" },
  { href: "/settings", label: "Settings" },
]

export default function Sidebar() {
  const pathname = usePathname()
  const router = useRouter()

  function handleLogout() {
    clearAuth()
    router.push("/login")
  }

  return (
    <aside className="w-56 min-h-screen bg-white border-r border-gray-200 flex flex-col">
      <div className="p-4 font-bold text-lg border-b border-gray-200">SellMate</div>
      <nav className="flex-1 p-2 space-y-1">
        {links.map((link) => {
          const active = pathname.startsWith(link.href)
          return (
            <Link
              key={link.href}
              href={link.href}
              className={`block px-3 py-2 rounded-md text-sm ${
                active ? "bg-blue-50 text-blue-700 font-medium" : "text-gray-600 hover:bg-gray-50"
              }`}
            >
              {link.label}
            </Link>
          )
        })}
      </nav>
      <div className="p-3 border-t border-gray-200">
        <button onClick={handleLogout} className="text-sm text-gray-500 hover:text-red-600 w-full text-left">
          Logout
        </button>
      </div>
    </aside>
  )
}
