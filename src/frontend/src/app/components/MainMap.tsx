'use client';

import 'maplibre-gl/dist/maplibre-gl.css';
import { useEffect, useRef } from 'react';
import maplibregl, { GeoJSONSource, MapMouseEvent } from 'maplibre-gl';
import type { Spot } from './MainPage';

const API_BASE = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://localhost:8000/api/online'
).replace(/\/$/, '');

const MAP_STYLE_URL =
  process.env.NEXT_PUBLIC_MAP_STYLE_URL ??
  'https://demotiles.maplibre.org/style.json';

type Props = {
  // レコメンド結果から渡される「表示対象のドライブウェイID」
  // ここでは「ドライブウェイ名」が入ってくる想定（例: "あじさいレインボーライン"）
  recommendedIds: Array<string | number> | null;
  // 今は使わないけど型だけ合わせておく（将来の拡張用）
  spotCategoryIds: number[];
  // 線クリック時にスポットを返す
  onSpotsLoaded: (payload: {
    drivewayId: string;
    drivewayName?: string;
    spots: Spot[];
  }) => void;
};

const EMPTY_FC = { type: 'FeatureCollection', features: [] as any[] };

export default function MainMap({
  recommendedIds,
  spotCategoryIds, // eslint-disable-line @typescript-eslint/no-unused-vars
  onSpotsLoaded,
}: Props) {
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);

  // 地図初期化（1回だけ）
  useEffect(() => {
    if (!mapContainerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: mapContainerRef.current,
      style: MAP_STYLE_URL,
      center: [135.5, 35.0],
      zoom: 7,
    });

    mapRef.current = map;

    map.on('load', () => {
      // ドライブウェイ用の空ソース & レイヤーだけ先に作っておく
      if (!map.getSource('driveways')) {
        map.addSource('driveways', {
          type: 'geojson',
          data: EMPTY_FC,
        });
      }

      if (!map.getLayer('driveways-line')) {
        map.addLayer({
          id: 'driveways-line',
          type: 'line',
          source: 'driveways',
          layout: {
            'line-cap': 'round',
            'line-join': 'round',
          },
          paint: {
            'line-width': 4,
            'line-color': '#ff5500',
          },
        });

        // 他のレイヤーより前面に
        map.moveLayer('driveways-line');
      }
    });

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // recommendedIds が変わるたびに /driveways_geojson を叩いて表示
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    // IDが無いときは線を消す
    if (!recommendedIds || !recommendedIds.length) {
      const src = map.getSource('driveways') as GeoJSONSource | undefined;
      if (src) {
        src.setData(EMPTY_FC);
      }
      return;
    }

    const fetchDriveways = async () => {
      const m = mapRef.current;
      if (!m) return;

      const params = new URLSearchParams();
      params.set(
        'driveway_ids',
        recommendedIds.map((x) => String(x)).join(','),
      );

      const url = `${API_BASE}/driveways_geojson/?${params.toString()}`;
      console.log('fetch driveways_geojson:', url);

      const res = await fetch(url);
      if (!res.ok) {
        console.error('driveways_geojson error:', res.status);
        return;
      }
      const geojson = await res.json();
      console.log('driveways geojson:', geojson);

      const src = m.getSource('driveways') as GeoJSONSource | undefined;
      if (!src) {
        console.warn('driveways source not found');
        return;
      }

      src.setData(geojson);

      // 描画範囲にフィット
      const features = geojson.features ?? [];
      if (features.length > 0) {
        const bounds = new maplibregl.LngLatBounds();
        for (const f of features) {
          if (!f.geometry) continue;
          const geom = f.geometry;
          const collect = (coords: any) => {
            for (const c of coords) {
              if (Array.isArray(c[0])) {
                collect(c);
              } else {
                const [lng, lat] = c;
                bounds.extend([lng, lat]);
              }
            }
          };
          collect(geom.coordinates);
        }
        if (!bounds.isEmpty()) {
          m.fitBounds(bounds, { padding: 40 });
          console.log('map zoom after fitBounds:', m.getZoom());
        }
      }
    };

    // スタイル未ロードのときは load 後に一回だけ実行
    if (!map.isStyleLoaded()) {
      const onLoad = () => {
        fetchDriveways();
        map.off('load', onLoad);
      };
      map.on('load', onLoad);
      return;
    }

    // もうロード済みなら即実行
    fetchDriveways();
  }, [recommendedIds]);

  // 線クリック → 親に伝える（spots は後で実装）
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const handleClick = (e: MapMouseEvent) => {
      if (!map.getLayer('driveways-line')) return;

      const features = map.queryRenderedFeatures(e.point, {
        layers: ['driveways-line'],
      });
      if (!features.length) return;

      const f = features[0];
      const props = f.properties ?? {};
      const drivewayId =
        (props.driveway_name ?? props.driveway_id ?? props.id ?? '') as
          | string
          | number;
      if (!drivewayId) return;

      const drivewayName =
        (props.driveway_name ?? props.name ?? '') as string | undefined;

      onSpotsLoaded({
        drivewayId: String(drivewayId),
        drivewayName,
        spots: [],
      });
    };

    map.on('click', 'driveways-line', handleClick);
    return () => {
      map.off('click', 'driveways-line', handleClick);
    };
  }, [onSpotsLoaded]);

  return <div ref={mapContainerRef} className="w-full h-[600px]" />;
}

