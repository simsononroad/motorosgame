// fájlból olvasó fetch a Node alatti arany mintákhoz
import { readFileSync } from 'node:fs';
(globalThis as any).fetch = async (u: string) => { try { const b = readFileSync(String(u)); return { ok: true, status: 200, headers: { get: () => '' }, json: async () => JSON.parse(b.toString()), arrayBuffer: async () => b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) }; } catch { return { ok: false, status: 404, headers: { get: () => '' } }; } };
