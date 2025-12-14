'use client';

import React, { useEffect, useMemo, useState } from 'react';
import categoryToBig from '../../offline/data/category_to_big.json';


type ApiCategory = { id: number; name: string };

type Props = {
  value: number[];
  onChange: (next: number[]) => void;
};

const API_BASE = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://localhost:8000/api/online'
).replace(/\/$/, '');

export default function CategoryPicker({ value, onChange }: Props) {
  const [all, setAll] = useState<ApiCategory[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // いま選択している大カテゴリ（nullなら大カテゴリ一覧画面）
  const [selectedBig, setSelectedBig] = useState<string | null>(null);

  // 小カテゴリ一覧取得（APIはこれでOK）
  useEffect(() => {
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await fetch(`${API_BASE}/categories/`, { cache: 'no-store' });
        if (!res.ok) throw new Error(`categories fetch failed: ${res.status}`);
        const json = (await res.json()) as ApiCategory[];
        setAll(json);
      } catch (e: any) {
        setError(e?.message ?? 'カテゴリ取得に失敗しました');
        setAll([]);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  // APIの小カテゴリを「大カテゴリ付与」した配列にする
  const enriched = useMemo(() => {
    return all.map((c) => ({
      ...c,
      big: (categoryToBig as Record<string, string>)[c.name] ?? '未分類',
    }));
  }, [all]);

  // 大カテゴリ一覧
  const bigList = useMemo(() => {
    const set = new Set(enriched.map((c) => c.big));
    return Array.from(set).sort((a, b) => a.localeCompare(b, 'ja'));
  }, [enriched]);

  // 選択中の大カテゴリに属する小カテゴリ一覧
  const smallList = useMemo(() => {
    if (!selectedBig) return [];
    return enriched
      .filter((c) => c.big === selectedBig)
      .sort((a, b) => a.name.localeCompare(b.name, 'ja'));
  }, [enriched, selectedBig]);

  const toggle = (id: number) => {
    if (value.includes(id)) onChange(value.filter((x) => x !== id));
    else onChange([...value, id]);
  };

  const clearThisBig = () => {
    const ids = new Set(smallList.map((c) => c.id));
    onChange(value.filter((id) => !ids.has(id)));
  };

  if (loading) return <div className="text-xs text-gray-500">カテゴリ読込中…</div>;
  if (error) return <div className="text-xs text-red-600">カテゴリ取得エラー: {error}</div>;

  // ① 最初：大カテゴリ一覧だけ
  if (!selectedBig) {
    return (
      <div className="space-y-2">
        <div className="text-xs text-gray-500">大カテゴリを選んでください</div>

        <div className="grid grid-cols-2 gap-2">
          {bigList.map((big) => (
            <button
              key={big}
              type="button"
              onClick={() => setSelectedBig(big)}
              className="rounded border px-2 py-2 text-sm hover:bg-gray-50 text-left"
            >
              {big}
            </button>
          ))}
        </div>

        {!!value.length && (
          <div className="text-xs text-gray-500">選択中の小カテゴリ: {value.length} 件</div>
        )}
      </div>
    );
  }

  // ② 大カテゴリ選択後：小カテゴリ一覧
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-2">
        <button
          type="button"
          className="text-xs text-blue-600 hover:underline"
          onClick={() => setSelectedBig(null)}
        >
          ← 大カテゴリ一覧に戻る
        </button>

        <button
          type="button"
          className="text-xs text-gray-600 hover:underline"
          onClick={clearThisBig}
        >
          この大カテゴリを全解除
        </button>
      </div>

      <div className="text-sm font-semibold">{selectedBig}</div>

      <div className="max-h-[260px] overflow-auto rounded border">
        {smallList.map((c) => (
          <label
            key={c.id}
            className="flex items-center gap-2 px-2 py-2 border-b last:border-b-0 cursor-pointer hover:bg-gray-50"
          >
            <input type="checkbox" checked={value.includes(c.id)} onChange={() => toggle(c.id)} />
            <span className="text-sm">{c.name}</span>
          </label>
        ))}
      </div>
    </div>
  );
}
