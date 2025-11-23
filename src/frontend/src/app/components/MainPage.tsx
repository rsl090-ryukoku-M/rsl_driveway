'use client';

import React, { useEffect, useMemo, useState } from 'react';
import dynamic from 'next/dynamic';
import CategoryPicker from '@/services/driveways/CategoryPicker';
import { getRecommendationsByIds, type DrivewayRec } from '@/services/driveways/getRecommendations';

const MainMap = dynamic(() => import('./MainMap'), { ssr: false });

export type Spot = {
  id: number;
  name: string;
  lat: number;
  lon: number;
};

export type DwSpots = {
  drivewayId: string;
  drivewayName?: string;
  spots: Spot[];
};

export default function MainPage() {
  // 選択中カテゴリ ID 群
  const [categoryIds, setCategoryIds] = useState<number[]>([]);
  // 推薦されたドライブウェイ一覧
  const [recs, setRecs] = useState<DrivewayRec[]>([]);
  const [loading, setLoading] = useState(false);

  // 最後に地図でクリックしたドライブウェイのスポット一覧
  const [lastSelected, setLastSelected] = useState<DwSpots | null>(null);

  // 地図に渡す“表示対象ドライブウェイIDリスト”
  const recommendedIds = useMemo(
    () => (recs?.length ? recs.map((r) => r.name) : null),
    [recs],
  );

  // カテゴリ変更時に推薦を取り直す
  useEffect(() => {
    (async () => {
      if (!categoryIds.length) {
        setRecs([]);
        return;
      }
      setLoading(true);
      try {
        const result = await getRecommendationsByIds(categoryIds);
        setRecs(result);
      } finally {
        setLoading(false);
      }
    })();
  }, [categoryIds]);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 p-4">
      {/* 左カラム: カテゴリ & 推薦情報 */}
      <aside className="rounded border p-2 space-y-3">
        <h2 className="text-sm font-semibold">カテゴリ</h2>
        <CategoryPicker value={categoryIds} onChange={setCategoryIds} />

        <div className="text-xs text-gray-500">
          {loading
            ? '推薦を計算中…'
            : recs.length
              ? `推薦: ${recs.length}件`
              : 'カテゴリを選んでください'}
        </div>

        <div className="text-xs text-gray-400">
          ヒント: Shift+クリックでスポット取得時のカテゴリ条件を無効化できます。
        </div>
      </aside>

      {/* 右カラム: 選択中ドライブウェイ情報 + 地図 */}
      <section className="lg:col-span-2 grid grid-rows-[auto_1fr] gap-3">
        {/* 選択中ドライブウェイ */}
        <div className="rounded border p-2">
          <h2 className="text-sm font-semibold mb-1">選択中のドライブウェイ</h2>
          {lastSelected ? (
            <div className="text-sm">
              <div className="font-medium">
                {lastSelected.drivewayName?.trim() ||
                  `#${lastSelected.drivewayId}`}
              </div>

              {lastSelected.spots.length ? (
                <ul className="mt-2 list-disc pl-5 space-y-1">
                  {lastSelected.spots.map((s) => (
                    <li key={s.id} className="text-sm">
                      {s.name}{' '}
                      <span className="text-gray-400">
                        ({s.lat.toFixed(4)}, {s.lon.toFixed(4)})
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <div className="text-xs text-gray-500">スポットがありません</div>
              )}
            </div>
          ) : (
            <div className="text-xs text-gray-500">
              地図の線をクリックすると、ここにスポット一覧が出ます。
            </div>
          )}
        </div>

        {/* 地図 */}
        <div className="rounded border overflow-hidden">
          <MainMap
            recommendedIds={recommendedIds ?? null}
            spotCategoryIds={categoryIds}
            onSpotsLoaded={({ drivewayId, drivewayName, spots }) => {
              setLastSelected({ drivewayId, drivewayName, spots });
            }}
          />
        </div>
      </section>
    </div>
  );
}

