import type { Scoring } from "@/lib/stream"

const DB_NAME = "jetso_chat_storage"
const DB_VERSION = 1
const STORE_NAME = "conversations"

export type LocalTurnStatus = "streaming" | "interrupted" | "complete"

export type LocalTurn = {
  id: string
  question: string
  reformulatedIdea?: string
  searchQuery?: string
  searchQueries?: string[]
  response: string
  competitorAnalysis?: unknown[]
  evidenceUrls?: string[]
  scoring?: Scoring
  features?: string
  fromCache?: boolean
  status: LocalTurnStatus
  createdAt: string
  updatedAt: string
}

export type LocalConversation = {
  chatId: string
  title: string
  turns: LocalTurn[]
  createdAt: string
  updatedAt: string
}

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === "undefined") {
      reject(new Error("IndexedDB is not available in this environment"))
      return
    }
    const req = indexedDB.open(DB_NAME, DB_VERSION)
    req.onupgradeneeded = () => {
      const db = req.result
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: "chatId" })
      }
    }
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error ?? new Error("Failed to open IndexedDB"))
  })
}

export async function getLocalChat(chatId: string): Promise<LocalConversation | null> {
  const db = await openDb()
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readonly")
    const req = tx.objectStore(STORE_NAME).get(chatId)
    req.onsuccess = () => resolve((req.result as LocalConversation | undefined) ?? null)
    req.onerror = () => reject(req.error ?? new Error("Failed to read conversation"))
  })
}

export async function listLocalChats(): Promise<LocalConversation[]> {
  const db = await openDb()
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readonly")
    const req = tx.objectStore(STORE_NAME).getAll()
    req.onsuccess = () => {
      const items = (req.result as LocalConversation[]) ?? []
      items.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
      resolve(items)
    }
    req.onerror = () => reject(req.error ?? new Error("Failed to list conversations"))
  })
}

/**
 * Upserts a turn inside a local conversation, deduplicating by `turn.id`
 * so streaming updates never create duplicate messages.
 */
export async function saveLocalTurn(
  chatId: string,
  turn: LocalTurn,
  title?: string
): Promise<LocalConversation> {
  const now = new Date().toISOString()
  const existing = await getLocalChat(chatId)
  const turns = existing ? [...existing.turns] : []
  const idx = turns.findIndex((t) => t.id === turn.id)

  if (idx >= 0) {
    turns[idx] = { ...turns[idx], ...turn, updatedAt: now }
  } else {
    turns.push({ ...turn, createdAt: turn.createdAt || now, updatedAt: now })
  }

  const conversation: LocalConversation = {
    chatId,
    title: title ?? existing?.title ?? (turn.question.slice(0, 60) || "New Chat"),
    turns,
    createdAt: existing?.createdAt ?? now,
    updatedAt: now,
  }

  const db = await openDb()
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readwrite")
    const req = tx.objectStore(STORE_NAME).put(conversation)
    req.onsuccess = () => resolve(conversation)
    req.onerror = () => reject(req.error ?? new Error("Failed to save conversation"))
  })
}

export async function deleteLocalChat(chatId: string): Promise<void> {
  const db = await openDb()
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readwrite")
    const req = tx.objectStore(STORE_NAME).delete(chatId)
    req.onsuccess = () => resolve()
    req.onerror = () => reject(req.error ?? new Error("Failed to delete conversation"))
  })
}
