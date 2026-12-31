import {
  Component,
  ElementRef,
  afterNextRender,
  effect,
  inject,
  input,
  output,
  viewChild,
} from '@angular/core';
import * as L from 'leaflet';
import { Evidence, Kind } from '../../core/api';
import { I18n } from '../../core/i18n';
import { LEVEL_COLORS, YEAR_STEPS, levelOf } from '../../core/levels';
import { MapArea, MapData } from '../../core/map-data';

export interface Focus {
  areaId: number;
  /** Set for an exact address. */
  point: [number, number] | null;
}

const STREET_ZOOM = 14;
/** Below this zoom a kelurahan is too small to aim at, so a click on Jakarta zooms in first. */
const KELURAHAN_ZOOM = 9.5;

function size(box: L.LatLngBounds): number {
  return (box.getNorth() - box.getSouth()) * (box.getEast() - box.getWest());
}

@Component({
  selector: 'app-flood-map',
  template: '<div #host class="map" role="region" [attr.aria-label]="i18n.t(\'mapLabel\')"></div>',
  styles: ':host, .map { display: block; position: absolute; inset: 0; }',
})
export class FloodMap {
  protected readonly i18n = inject(I18n);
  private readonly host = viewChild.required<ElementRef<HTMLElement>>('host');

  readonly data = input<MapData | null>(null);
  readonly year = input<number | null>(null);
  readonly focus = input<Focus | null>(null);
  readonly evidence = input<Evidence[]>([]);
  readonly areaPicked = output<number>();
  readonly pointPicked = output<[number, number]>();

  private map?: L.Map;
  private readonly shapes = new Map<number, L.Polygon>();
  private readonly areas = new Map<number, MapArea>();
  private readonly extras = L.layerGroup();
  private everything?: L.LatLngBounds;
  private jakarta?: L.LatLngBounds;
  private shown: string | null = null;

  constructor() {
    afterNextRender(() => {
      this.create();
      this.draw();
      this.paint();
      this.show();
      this.mark();
    });

    effect(() => {
      this.data();
      this.draw();
      this.paint();
      this.show();
    });

    effect(() => {
      this.year();
      this.focus();
      this.i18n.language();
      this.paint();
    });

    effect(() => {
      this.focus();
      this.show();
    });

    effect(() => {
      this.focus();
      this.evidence();
      this.mark();
    });
  }

  private create(): void {
    const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

    const map = L.map(this.host().nativeElement, {
      zoomControl: false,
      // The page scrolls past the map, so the wheel zooms only after a click on it.
      scrollWheelZoom: false,
      minZoom: 4,
      // Half steps, so all of Indonesia fits on a phone.
      zoomSnap: 0.5,
      zoomDelta: 1,
      maxZoom: 18,
      preferCanvas: true,
      zoomAnimation: !calm,
      fadeAnimation: !calm,
      attributionControl: false,
    }).setView([-2.5, 118], 5);

    L.control.attribution({ position: 'bottomright', prefix: false }).addTo(map);
    L.control.zoom({ position: 'topright' }).addTo(map);
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      className: 'paper-tiles',
      attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(map);
    this.extras.addTo(map);
    map.on('zoomend', () => this.paint());
    map.on('focus', () => map.scrollWheelZoom.enable());
    map.on('blur', () => map.scrollWheelZoom.disable());
    this.map = map;
    new ResizeObserver(() => map.invalidateSize({ animate: false })).observe(
      this.host().nativeElement,
    );
  }

  private draw(): void {
    const data = this.data();
    if (!this.map || !data || this.shapes.size) {
      return;
    }

    // A city can lie inside a regency, so the larger one goes underneath.
    const bySize = data.areas
      .map((area) => ({ area, box: L.latLngBounds(area.rings.flat()) }))
      .sort((a, b) => size(b.box) - size(a.box));

    for (const { area } of bySize) {
      const shape = L.polygon(area.rings, { weight: 1, color: '#fffdfa', opacity: 0.9 });
      shape.bindTooltip('', {
        sticky: true,
        className: 'area-tip',
        direction: 'top',
        offset: [0, -6],
      });
      shape.on('click', (e: L.LeafletMouseEvent) => {
        L.DomEvent.stopPropagation(e);
        // Close up you mean this street; from afar you mean this area.
        if (area.kind === 'kelurahan' && this.map!.getZoom() < KELURAHAN_ZOOM) {
          this.map!.fitBounds(this.jakarta!, this.padding());
        } else if (this.map!.getZoom() >= STREET_ZOOM) {
          this.pointPicked.emit([e.latlng.lat, e.latlng.lng]);
        } else {
          this.areaPicked.emit(area.id);
        }
      });
      shape.addTo(this.map);
      this.shapes.set(area.id, shape);
      this.areas.set(area.id, area);
    }
    this.everything = L.latLngBounds(
      bySize.flatMap((a) => [a.box.getSouthWest(), a.box.getNorthEast()]),
    );
    this.jakarta = L.latLngBounds(
      bySize
        .filter((a) => a.area.kind === 'kelurahan')
        .flatMap((a) => [a.box.getSouthWest(), a.box.getNorthEast()]),
    );
  }

  private paint(): void {
    if (!this.map) {
      return;
    }
    const year = this.year();
    const index = year === null ? -1 : (this.data()?.years.indexOf(year) ?? -1);
    const focused = this.focus()?.areaId;
    const zoom = this.map.getZoom();
    for (const [id, shape] of this.shapes) {
      const area = this.areas.get(id)!;
      const events = index < 0 ? area.events.reduce((a, b) => a + b, 0) : area.events[index];
      const level = index < 0 ? area.level : levelOf(events, YEAR_STEPS[area.kind]);
      const chosen = id === focused;
      shape.setStyle({
        fillColor: LEVEL_COLORS[level],
        fillOpacity: fillOpacity(area.kind, zoom, focused !== undefined && !chosen),
        weight: borderWidth(area.kind, zoom, chosen),
        color: chosen ? '#1a1916' : '#fffdfa',
      });
      const text = area.kind === 'kelurahan' ? 'eventsCount' : 'newsDaysCount';
      const count = this.i18n.t(text, { n: this.i18n.number(events) });
      shape.setTooltipContent(`<b>${area.name}</b><br>${count}`);
      // A regency on top would hide the cities inside it.
      if (chosen && area.kind === 'kelurahan') {
        shape.bringToFront();
      }
    }
  }

  private show(): void {
    if (!this.map || !this.everything) {
      return;
    }
    const focus = this.focus();

    const target = focus?.point
      ? L.latLng(focus.point).toBounds(1300)
      : focus
        ? this.shapes.get(focus.areaId)?.getBounds()
        : this.everything;

    if (!target) {
      return;
    }
    // Leaflet ignores a move that starts during another one, so the first is instant
    // and nothing moves again until the place changes.
    const key = focus ? `${focus.areaId}/${focus.point}` : 'all';
    if (key === this.shown) {
      return;
    }
    this.map.fitBounds(target, { ...this.padding(), maxZoom: 16, animate: this.shown !== null });
    this.shown = key;
  }

  /** Leaves room for the panel that lies over the map. */
  private padding(): L.FitBoundsOptions {
    return matchMedia('(min-width: 900px)').matches
      ? { paddingTopLeft: [500, 96], paddingBottomRight: [50, 140] }
      : { paddingTopLeft: [16, 76], paddingBottomRight: [16, 134] };
  }

  private mark(): void {
    if (!this.map) {
      return;
    }
    this.extras.clearLayers();
    for (const item of this.evidence()) {
      L.circleMarker([item.lat, item.lon], {
        radius: 6,
        weight: 2,
        color: '#fffdfa',
        fillColor: '#d9541f',
        fillOpacity: 1,
        interactive: false,
      }).addTo(this.extras);
    }
    const point = this.focus()?.point;
    if (point) {
      L.circle(point, {
        radius: 500,
        weight: 2,
        color: '#1a1916',
        dashArray: '5 6',
        fill: false,
        interactive: false,
      }).addTo(this.extras);
      L.marker(point, {
        icon: L.divIcon({ className: 'pin', iconSize: [30, 38], iconAnchor: [15, 36] }),
        interactive: false,
        keyboard: false,
      }).addTo(this.extras);
    }
  }
}

/** Streets must stay readable up close, and regency borders are too coarse to show there. */
function fillOpacity(kind: Kind, zoom: number, faded: boolean): number {
  if (zoom >= STREET_ZOOM) {
    return kind === 'regency' ? 0 : 0.22;
  }
  return faded ? 0.55 : 0.82;
}

function borderWidth(kind: Kind, zoom: number, chosen: boolean): number {
  if (kind === 'regency' && zoom >= STREET_ZOOM) {
    return 0;
  }
  if (chosen) {
    return 3;
  }
  if (zoom < KELURAHAN_ZOOM) {
    return kind === 'kelurahan' ? 0 : 0.5;
  }
  return 1;
}
