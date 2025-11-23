// src/services/driveways/getRecommendations.ts
export type DrivewayRec = {
  id: string;      // 👈 UUID なので string
  name: string;
  score: number;
};

export async function getRecommendationsByIds(
  categoryIds: number[],
): Promise<DrivewayRec[]> {
  const base = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (!base) {
    throw new Error('NEXT_PUBLIC_API_BASE_URL が設定されていません');
  }

  const params = new URLSearchParams();
  params.set('category_ids', categoryIds.join(','));

  const url = `${base}/recommend/driveways/?${params.toString()}`;
  console.log('fetch recommend:', url);

  const res = await fetch(url, { cache: 'no-store' });
  if (!res.ok) {
    throw new Error(`Failed to fetch recommend: ${res.status}`);
  }

  const data = await res.json();
  return data as DrivewayRec[];
}

