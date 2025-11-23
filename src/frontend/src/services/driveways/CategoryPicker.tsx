'use client';

import { useEffect, useState } from 'react';
import { getCategories, type Category } from './getCategories';

type Props = {
  value: number[];                     // 選択中 category IDs
  onChange: (ids: number[]) => void;   // 選択変更コールバック
};

export default function CategoryPicker({ value, onChange }: Props) {
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    (async () => {
      setLoading(true);
      try {
        const cats = await getCategories();
        setCategories(cats);
      } catch (e) {
        console.error('カテゴリ取得エラー:', e);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const toggle = (id: number) => {
    if (value.includes(id)) {
      onChange(value.filter((x) => x !== id));
    } else {
      onChange([...value, id]);
    }
  };

  if (loading && !categories.length) {
    return <div className="text-xs text-gray-500">カテゴリ取得中…</div>;
  }

  return (
    <div className="flex flex-wrap gap-2">
      {categories.map((cat) => {
        const active = value.includes(cat.id);
        return (
          <button
            key={cat.id}
            type="button"
            onClick={() => toggle(cat.id)}
            className={`px-3 py-1 rounded-full border text-sm transition ${
              active
                ? 'bg-blue-500 text-white border-blue-500'
                : 'bg-white text-gray-800 hover:bg-blue-50'
            }`}
          >
            {cat.name}
          </button>
        );
      })}
    </div>
  );
}

