import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

export type Level = 'NONE' | 'LOW' | 'MEDIUM' | 'HIGH';

export interface YearCount {
  year: number;
  events: number;
}

export interface Evidence {
  id: string;
  kind: 'REPORT' | 'POST';
  date: string;
  source: string;
  depthCm: number | null;
  distanceM: number | null;
  lat: number;
  lon: number;
  photo: string | null;
  link: string | null;
}

export type Kind = 'kelurahan' | 'regency';

export interface RiskBand {
  fromMm: number;
  chance: number | null;
  daysPerYear: number;
}

export interface NewsFlood {
  date: string;
  name: string;
}

export interface Place {
  area: {
    id: number;
    kind: Kind;
    name: string;
    district: string | null;
    city: string;
    lat: number;
    lon: number;
    level: Level;
    total: number;
    perYear: number;
    rank: number;
    areas: number;
    years: YearCount[];
  };
  risk: {
    place: string;
    bands: RiskBand[];
    highTide: { chance: number; daysPerYear: number } | null;
  };
  nearby: {
    radiusM: number | null;
    floodDays: number;
    deepestCm: number | null;
    evidenceTotal: number;
    evidence: Evidence[];
    newsDays: number;
    news: NewsFlood[];
  };
}

export interface SearchResult {
  areaId: number | null;
  name: string;
  detail: string;
  lat: number;
  lon: number;
}

export interface SearchResults {
  results: SearchResult[];
  addressSearchFailed: boolean;
  onlySimilar: boolean;
}

export interface Summary {
  updated: string;
  newsUntil: string;
  reports: number;
  news: number;
  kelurahan: number;
  regencies: number;
  years: YearCount[];
}

export interface PendingPost {
  id: string;
  url: string;
  platform: string;
  lat: number;
  lon: number;
  date: string;
  flags: number;
  area: string;
  floodsThatYear: number | null;
}

export type PostStatus = 'PENDING' | 'APPROVED' | 'REJECTED';

@Injectable({ providedIn: 'root' })
export class Api {
  private readonly http = inject(HttpClient);

  place(lat: number, lon: number) {
    return firstValueFrom(this.http.get<Place>('/api/place', { params: { lat, lon } }));
  }

  area(id: number) {
    return firstValueFrom(this.http.get<Place>(`/api/areas/${id}`));
  }

  search(q: string, full: boolean) {
    return firstValueFrom(this.http.get<SearchResults>('/api/search', { params: { q, full } }));
  }

  summary() {
    return firstValueFrom(this.http.get<Summary>('/api/summary'));
  }

  map() {
    return firstValueFrom(this.http.get('/api/map.bin', { responseType: 'arraybuffer' }));
  }

  sendPost(post: { url: string; date: string; lat: number; lon: number }) {
    return firstValueFrom(this.http.post<void>('/api/posts', post));
  }

  flagPost(id: string) {
    return firstValueFrom(this.http.post<void>(`/api/posts/${id}/flag`, null));
  }

  posts(token: string, status: PostStatus) {
    return firstValueFrom(
      this.http.get<PendingPost[]>('/api/admin/posts', {
        params: { status },
        headers: { Authorization: `Bearer ${token}` },
      }),
    );
  }

  decide(token: string, id: string, status: PostStatus) {
    return firstValueFrom(
      this.http.patch<void>(
        `/api/admin/posts/${id}`,
        { status },
        { headers: { Authorization: `Bearer ${token}` } },
      ),
    );
  }
}
