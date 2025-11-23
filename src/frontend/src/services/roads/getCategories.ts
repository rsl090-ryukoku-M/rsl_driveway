export type Category = { id:number; name:string };
const API = (process.env.NEXT_PUBLIC_API_BASE_URL || '').replace(/\/$/, '');
export async function getCategories(): Promise<Category[]> {
  try {
    const r = await fetch(`${API}/categories/`, { cache:'no-store' });
    if (!r.ok) return [];
    const j = await r.json();
    return Array.isArray(j?.categories) ? j.categories : [];
  } catch { return []; }
}
