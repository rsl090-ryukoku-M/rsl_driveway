// src/services/driveways/getCategories.ts
export type Category = {
  id: number;
  name: string;
};

export async function getCategories(): Promise<Category[]> {
  // デフォルト値も入れておく（env が無くても動くように）
  const base =
    process.env.NEXT_PUBLIC_API_BASE_URL ??
    'http://localhost:8000/api/online';

  // 末尾の "/" を消しておく（URL をきれいにするため）
  const normalizedBase = base.replace(/\/$/, '');
  const url = `${normalizedBase}/categories/`;

  console.log('getCategories: BASE =', base);
  console.log('getCategories: URL  =', url);

  const res = await fetch(url, {
    cache: 'no-store',
  });

  if (!res.ok) {
    throw new Error(`Failed to fetch categories: ${res.status}`);
  }

  const data = await res.json();

  // パターンA: ["温泉","夜景", ...] みたいに string[] の場合
  if (Array.isArray(data) && (data.length === 0 || typeof data[0] === 'string')) {
    return (data as string[]).map((name, idx) => ({
      id: idx + 1,
      name,
    }));
  }

  // パターンB: [{ id, name }, ...] みたいなオブジェクト配列の場合
  if (Array.isArray(data) && typeof data[0] === 'object') {
    return (data as any[]).map((item, idx) => ({
      id: item.id ?? idx + 1,
      name:
        item.name ??
        String(item.label ?? item.category ?? `カテゴリ${idx + 1}`),
    }));
  }

  throw new Error('カテゴリAPIのレスポンス形式が想定と異なります');
}

