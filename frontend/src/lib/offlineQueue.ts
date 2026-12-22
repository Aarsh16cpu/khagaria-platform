/**
 * Native IndexedDB offline queue for field officer task updates and evidence uploads.
 * Zero external dependencies — uses the standard browser IndexedDB API.
 */

import { updateTaskStatus, uploadTaskEvidence } from "./api";

const DB_NAME = "khagaria_offline_queue";
const DB_VERSION = 1;
const STORE_NAME = "pending_actions";

export interface QueuedStatusAction {
  id?: number;
  kind: "status";
  taskId: number;
  taskTitle: string;
  status: string;
  blockerReason?: string | null;
  createdAt: string;
}

export interface QueuedEvidenceAction {
  id?: number;
  kind: "evidence";
  taskId: number;
  taskTitle: string;
  evidenceKind: "photo" | "document";
  fileName: string;
  mimeType: string;
  blob: Blob;
  createdAt: string;
}

export type QueuedAction = QueuedStatusAction | QueuedEvidenceAction;

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: "id", autoIncrement: true });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error("Failed to open IndexedDB"));
  });
}

export async function enqueueAction(
  action: Omit<QueuedStatusAction, "id" | "createdAt"> | Omit<QueuedEvidenceAction, "id" | "createdAt">
): Promise<number> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readwrite");
    const store = tx.objectStore(STORE_NAME);
    const record: QueuedAction = { ...action, createdAt: new Date().toISOString() } as QueuedAction;
    const req = store.add(record);
    req.onsuccess = () => resolve(Number(req.result));
    req.onerror = () => reject(req.error ?? new Error("Failed to queue offline action"));
    tx.oncomplete = () => db.close();
  });
}

export async function listQueuedActions(): Promise<QueuedAction[]> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readonly");
    const store = tx.objectStore(STORE_NAME);
    const req = store.getAll();
    req.onsuccess = () => {
      const items = (req.result as QueuedAction[]) ?? [];
      items.sort((a, b) => (a.id ?? 0) - (b.id ?? 0));
      resolve(items);
    };
    req.onerror = () => reject(req.error ?? new Error("Failed to read offline queue"));
    tx.oncomplete = () => db.close();
  });
}

export async function removeQueuedAction(id: number): Promise<void> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readwrite");
    const store = tx.objectStore(STORE_NAME);
    const req = store.delete(id);
    req.onsuccess = () => resolve();
    req.onerror = () => reject(req.error ?? new Error("Failed to remove synced action"));
    tx.oncomplete = () => db.close();
  });
}

export interface SyncResult {
  synced: number;
  failed: number;
  remaining: number;
  errors: string[];
}

export async function flushOfflineQueue(): Promise<SyncResult> {
  const items = await listQueuedActions();
  let synced = 0;
  let failed = 0;
  const errors: string[] = [];

  for (const item of items) {
    try {
      if (item.kind === "status") {
        await updateTaskStatus(item.taskId, {
          status: item.status,
          blocker_reason: item.blockerReason,
        });
      } else {
        const file = new File([item.blob], item.fileName, {
          type: item.mimeType || "application/octet-stream",
        });
        await uploadTaskEvidence(item.taskId, file, item.evidenceKind);
      }
      if (item.id !== undefined) {
        await removeQueuedAction(item.id);
      }
      synced += 1;
    } catch (err) {
      failed += 1;
      const msg = err instanceof Error ? err.message : "Sync failed";
      errors.push(`${item.taskTitle} (${item.kind}): ${msg}`);
    }
  }

  const remainingItems = await listQueuedActions();
  return {
    synced,
    failed,
    remaining: remainingItems.length,
    errors,
  };
}
