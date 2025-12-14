'use client';

import 'leaflet/dist/leaflet.css';
import { useEffect, useMemo, useRef, useState } from 'react';
import L, {
  Map as LeafletMap,
  GeoJSON as LeafletGeoJSON,
  LayerGroup,
  LeafletMouseEvent,
} from 'leaflet';

import type { Spot } from './MainPage';

const API_BASE = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://localhost:8000/api/online'
).replace(/\/$/, '');

const TILE_URL =
  process.env.NEXT_PUBLIC_TILE_URL ??
  'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png';

type Props = {
  recommendedIds: Array<string | number> | null; // recommendで返る「ドライブウェイ名」配列
  spotCategoryIds: number[]; // 選択カテゴリID
  onSpotsLoaded: (payload: {
    drivewayId: string;
    drivewayName?: string;
    spots: Spot[];
  }) => void;
};

const EMPTY_FC: GeoJSON.FeatureCollection = {
  type: 'FeatureCollection',
  features: [],
};

function preserveView(map: LeafletMap) {
  const center = map.getCenter();
  const zoom = map.getZoom();
  return () => map.setView(center, zoom, { animate: false });
}

async function fetchSpotsByDrivewayName(drivewayName: string): Promise<Spot[]> {
  const dn = encodeURIComponent(drivewayName);

  const candidates = [
    `${API_BASE}/spots/?driveway_name=${dn}`,
    `${API_BASE}/spots?driveway_name=${dn}`,
    `${API_BASE}/driveway_spots/?driveway_name=${dn}`,
    `${API_BASE}/driveway_spots?driveway_name=${dn}`,
  ];

  for (const url of candidates) {
    console.log('[MainMap] fetch spots try:', url);
    const res = await fetch(url);
    if (!res.ok) {
      console.warn('[MainMap] spots non-200:', res.status, 'url=', url);
      continue;
    }

    const json = (await res.json()) as {
      name: string;
      lat: any;
      lon: any;
      category?: string;
    }[];

    const spots = json
      .map((s, idx) => ({
        id: idx,
        name: s.name,
        lat: Number(s.lat),
        lon: Number(s.lon),
        category: s.category,
      }))
      .filter((s) => Number.isFinite(s.lat) && Number.isFinite(s.lon));

    console.log('[MainMap] spots OK url=', url, 'len=', spots.length);
    return spots;
  }

  console.error('[MainMap] spots all candidates failed');
  return [];
}


export default function MainMap({
  recommendedIds,
  spotCategoryIds,
  onSpotsLoaded,
}: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<LeafletMap | null>(null);

  const drivewaysLayerRef = useRef<LeafletGeoJSON | null>(null);
  const spotsLayerRef = useRef<LayerGroup | null>(null);
  const popupRef = useRef<L.Popup | null>(null);

  // ✅ 親の再レンダーで effect が暴発しないよう callback を ref に逃がす
  const onSpotsLoadedRef = useRef(onSpotsLoaded);
  useEffect(() => {
    onSpotsLoadedRef.current = onSpotsLoaded;
  }, [onSpotsLoaded]);

  // ✅ ユーザーが手でズーム/ドラッグしたら、以後自動で視点を変えない
  const userMovedRef = useRef(false);

  const [initError, setInitError] = useState<string | null>(null);

  const recNames = useMemo(
    () => (recommendedIds ?? []).map(String).filter(Boolean),
    [recommendedIds],
  );

  function clearDriveways(map: LeafletMap) {
    if (drivewaysLayerRef.current) {
      map.removeLayer(drivewaysLayerRef.current);
      drivewaysLayerRef.current = null;
    }
  }

  function clearSpots(map: LeafletMap) {
    if (spotsLayerRef.current) {
      map.removeLayer(spotsLayerRef.current);
      spotsLayerRef.current = null;
    }
  }

  function closePopup(map: LeafletMap) {
    if (popupRef.current) map.closePopup(popupRef.current);
  }

  function renderSpots(map: LeafletMap, spots: Spot[]) {
    clearSpots(map);

    const layer = L.layerGroup();
    for (const s of spots) {
      const lat = Number(s.lat);
      const lon = Number(s.lon);
      if (!Number.isFinite(lat) || !Number.isFinite(lon)) continue;

      const marker = L.circleMarker([lat, lon], {
        radius: 6,
        color: '#ffffff',
        weight: 2,
        fillColor: '#ff6600',
        fillOpacity: 1,
      });

      marker.on('mouseover', () => {
        const popup =
          popupRef.current ??
          L.popup({ closeButton: false, autoClose: false, closeOnClick: false });
        popupRef.current = popup;

        popup
          .setLatLng([lat, lon])
          .setContent(`<div style="font-weight:600">${s.name}</div>`)
          .openOn(map);
      });
      marker.on('mouseout', () => closePopup(map));

      marker.addTo(layer);
    }

    layer.addTo(map);
    spotsLayerRef.current = layer;
  }

  // 地図初期化
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    try {
      const map = L.map(containerRef.current, {
        center: [35.0, 135.5],
        zoom: 7,
        zoomControl: true,
      });

      L.tileLayer(TILE_URL, {
        attribution:
          '&copy; <a href="https://www.openstreetmap.org/">OpenStreetMap</a> contributors',
        maxZoom: 18,
      }).addTo(map);

      // ユーザー操作を検知（以後勝手にズームしない）
      map.on('zoomstart', () => (userMovedRef.current = true));
      map.on('dragstart', () => (userMovedRef.current = true));

      mapRef.current = map;
    } catch (e) {
      console.error('[MainMap] Leaflet map init failed:', e);
      setInitError('地図コンポーネントの初期化に失敗しました。');
      return;
    }

    return () => {
      mapRef.current?.remove();
      mapRef.current = null;
    };
  }, []);

  // 線の描画（ズームは維持）
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const hasCategory = Array.isArray(spotCategoryIds) && spotCategoryIds.length > 0;
    const hasRecommended = recNames.length > 0;

    if (!hasCategory && !hasRecommended) {
      clearDriveways(map);
      clearSpots(map);
      closePopup(map);
      return;
    }

    const fetchDriveways = async () => {
      const restore = preserveView(map); // ✅ 今の視点を保存
      const params = new URLSearchParams();

      // 上位9件を出したいなら recommended を優先（あなたの今の運用に合わせる）
      if (hasRecommended) {
        params.set('driveway_ids', recNames.join(','));
      } else {
        params.set('category_ids', spotCategoryIds.map(String).join(','));
      }

      const url = `${API_BASE}/driveways_geojson/?${params.toString()}`;
      console.log('[MainMap] fetch driveways_geojson:', url);

      let geojson: GeoJSON.FeatureCollection = EMPTY_FC;
      try {
        const res = await fetch(url);
        if (!res.ok) {
          console.error('[MainMap] driveways_geojson error:', res.status);
          return;
        }
        geojson = (await res.json()) as GeoJSON.FeatureCollection;
      } catch (e) {
        console.error('[MainMap] driveways_geojson fetch failed:', e);
        return;
      }

      clearDriveways(map);
      closePopup(map);

      if (!geojson?.features?.length) return;

      const drivewaysLayer = L.geoJSON(geojson, {
        style: () => ({
          color: '#ff5500',
          weight: 10,
        }),
        onEachFeature: (feature, layer) => {
          layer.on('mouseover', (e: LeafletMouseEvent) => {
            const props: any = feature.properties ?? {};
            const drivewayName = props.driveway_name ?? props.name ?? '(名称不明)';

            const popup =
              popupRef.current ??
              L.popup({ closeButton: false, autoClose: false, closeOnClick: false });
            popupRef.current = popup;

            popup.setLatLng(e.latlng).setContent(`<div>${drivewayName}</div>`).openOn(map);
          });

          layer.on('mouseout', () => closePopup(map));

          // クリックは「その道だけ見たい」用途として残す
          layer.on('click', async () => {
            const props: any = feature.properties ?? {};
            const drivewayName = String(props.driveway_name ?? props.name ?? '');
            if (!drivewayName) return;

            const spots = await fetchSpotsByDrivewayName(drivewayName);
            renderSpots(map, spots);

            onSpotsLoadedRef.current({
              drivewayId: drivewayName,
              drivewayName,
              spots,
            });
          });
        },
      });

      drivewaysLayer.addTo(map);
      drivewaysLayerRef.current = drivewaysLayer;

      // ✅ 自動で fitBounds しない（縮小の原因）
      // ただし「初回だけ合わせたい」なら、userMovedRef.current が false のときだけ fitBounds を入れる

      restore(); // ✅ レイヤ更新後も視点復元（縮小防止の保険）
    };

    fetchDriveways();
  }, [recNames, spotCategoryIds]);

  // ✅ クリック不要：カテゴリ選択時に、上位ドライブウェイ群のスポットを自動表示
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const hasCategory = Array.isArray(spotCategoryIds) && spotCategoryIds.length > 0;
    const hasRecommended = recNames.length > 0;

    if (!hasCategory || !hasRecommended) return;

    const autoLoad = async () => {
      const restore = preserveView(map);

      // 上位N件のスポットを全部まとめて表示
      const all: Spot[] = [];
      for (const name of recNames) {
        const spots = await fetchSpotsByDrivewayName(name);
        all.push(...spots);
      }

      // 重複除去（同名+座標）
      const uniq = new Map<string, Spot>();
      for (const s of all) {
        const key = `${s.name}|${s.lat}|${s.lon}`;
        if (!uniq.has(key)) uniq.set(key, s);
      }
      const merged = Array.from(uniq.values());

      console.log('[MainMap] auto spots merged:', merged.length);

      renderSpots(map, merged);

      onSpotsLoadedRef.current({
        drivewayId: '__AUTO__',
        drivewayName: 'AUTO',
        spots: merged,
      });

      // ✅ 自動ズームしない（拡大維持）
      restore();
    };

    autoLoad();
  }, [recNames, spotCategoryIds]);

  return (
    <div className="w-full h-[600px] relative">
      <div ref={containerRef} className="w-full h-full" />
      {initError && (
        <div className="absolute inset-0 flex items-center justify-center bg-white/80 text-xs text-red-600 text-center px-4">
          {initError}
        </div>
      )}
    </div>
  );
}
