import L from 'leaflet';
import { Feature, GeoJsonObject } from 'geojson';
/**
 * RSLレイヤクラス
 * @public
 */
export abstract class RslLayer {
  map: L.Map | undefined; // マップ
  layer: L.GeoJSON | undefined; // レイヤ
  /**
   * @param map - マップ
   */
  constructor(map: L.Map) {
    this.map = map;
  }
  /**
   * レイヤを更新する。
   * @param geojson - GeoJSONオブジェクト
   * @param onEachFeature - レイヤ内の各マーカのクリック
   */
  abstract update(
    geojson: GeoJsonObject,
    onEachFeature?: (feature: Feature, layer: L.Layer) => void
  ): void;
  /**
   * レイヤを描画する。
   */
  abstract draw(): void;
}
