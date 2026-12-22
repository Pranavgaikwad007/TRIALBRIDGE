'use client';

import 'leaflet/dist/leaflet.css';
import 'leaflet.markercluster/dist/MarkerCluster.css';
import 'leaflet.markercluster/dist/MarkerCluster.Default.css';

import L from 'leaflet';
import 'leaflet.markercluster';
import * as React from 'react';

import {
  type SiteMarker,
  WORLD_VIEW,
  boundsFor,
  isValidCoordinates,
} from '@/lib/geo';

// Neutral, accessible SVG marker icons (avoids broken default PNG asset paths in Next.js builds).
function createPinIcon(selected: boolean) {
  const fill = selected ? '#0d4f5c' : '#1b6d7c';
  const stroke = '#ffffff';
  const size = selected ? 32 : 26;
  return L.divIcon({
    className: 'trialbridge-map-pin',
    html: `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="${fill}" stroke="${stroke}" stroke-width="1.8" xmlns="http://www.w3.org/2000/svg" aria-hidden="true"><path d="M12 22s7-6.2 7-12a7 7 0 1 0-14 0c0 5.8 7 12 7 12Z"/><circle cx="12" cy="10" r="2.6" fill="#ffffff" stroke="none"/></svg>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size],
    popupAnchor: [0, -size + 4],
  });
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function buildPopupHtml(marker: SiteMarker): string {
  const parts = [
    `<div style="min-width:190px;max-width:260px;font-family:inherit">`,
    `<p style="margin:0 0 4px;font-weight:600;font-size:13px;line-height:1.3">${escapeHtml(marker.name)}</p>`,
  ];
  if (marker.address) {
    parts.push(
      `<p style="margin:0 0 6px;font-size:12px;color:#51606d">${escapeHtml(marker.address)}</p>`,
    );
  }
  const badges: string[] = [];
  if (marker.distanceLabel) {
    badges.push(escapeHtml(marker.distanceLabel));
  }
  badges.push(escapeHtml(marker.verificationLabel));
  parts.push(
    `<p style="margin:0 0 6px;font-size:11px;color:#2f4858">${badges.join(' · ')}</p>`,
  );
  parts.push(
    `<p style="margin:0 0 8px;font-size:11px;color:#6b7785">Site availability is not confirmed by listing.</p>`,
  );
  parts.push(
    `<a href="${escapeHtml(marker.href)}" style="font-size:12px;font-weight:600;color:#0d4f5c;text-decoration:underline">View centre details →</a>`,
  );
  parts.push(`</div>`);
  return parts.join('');
}

export interface ResearchMapCanvasProps {
  markers: SiteMarker[];
  selectedId?: string | null;
  onSelectMarker?: (marker: SiteMarker) => void;
  userLocation?: { latitude: number; longitude: number } | null;
  radiusKm?: number;
  className?: string;
}

const DEFAULT_TILE_URL = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png';
const DEFAULT_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors';

export default function ResearchMapCanvas({
  markers,
  selectedId,
  onSelectMarker,
  userLocation,
  radiusKm,
  className,
}: ResearchMapCanvasProps) {
  const containerRef = React.useRef<HTMLDivElement | null>(null);
  const mapRef = React.useRef<L.Map | null>(null);
  const clusterRef = React.useRef<L.MarkerClusterGroup | null>(null);
  const userLayerRef = React.useRef<L.LayerGroup | null>(null);
  const onSelectRef = React.useRef(onSelectMarker);
  onSelectRef.current = onSelectMarker;

  // Initialize Leaflet map once.
  React.useEffect(() => {
    const el = containerRef.current;
    if (!el || mapRef.current) return;

    const map = L.map(el, {
      center: [WORLD_VIEW.latitude, WORLD_VIEW.longitude],
      zoom: WORLD_VIEW.zoom,
      scrollWheelZoom: true,
    });

    const tileUrl = process.env.NEXT_PUBLIC_MAP_TILE_URL || DEFAULT_TILE_URL;
    const attribution = process.env.NEXT_PUBLIC_MAP_ATTRIBUTION || DEFAULT_ATTRIBUTION;

    L.tileLayer(tileUrl, {
      attribution,
      maxZoom: 18,
    }).addTo(map);

    const cluster = L.markerClusterGroup({
      showCoverageOnHover: false,
      maxClusterRadius: 48,
    });
    const userLayer = L.layerGroup();

    map.addLayer(userLayer);
    map.addLayer(cluster);

    mapRef.current = map;
    clusterRef.current = cluster;
    userLayerRef.current = userLayer;

    return () => {
      map.remove();
      mapRef.current = null;
      clusterRef.current = null;
      userLayerRef.current = null;
    };
  }, []);

  // Update markers & user location overlays whenever inputs change.
  React.useEffect(() => {
    const map = mapRef.current;
    const cluster = clusterRef.current;
    const userLayer = userLayerRef.current;
    if (!map || !cluster || !userLayer) return;

    cluster.clearLayers();
    userLayer.clearLayers();

    const fitPoints: { latitude: number; longitude: number }[] = [];

    for (const markerData of markers) {
      if (!isValidCoordinates(markerData.latitude, markerData.longitude)) continue;
      const isSelected = Boolean(selectedId && markerData.id === selectedId);
      const leafletMarker = L.marker([markerData.latitude, markerData.longitude], {
        icon: createPinIcon(isSelected),
        title: markerData.name,
        zIndexOffset: isSelected ? 1000 : 0,
      });
      leafletMarker.bindPopup(buildPopupHtml(markerData));
      leafletMarker.on('click', () => onSelectRef.current?.(markerData));
      cluster.addLayer(leafletMarker);
      fitPoints.push({ latitude: markerData.latitude, longitude: markerData.longitude });
    }

    if (userLocation && isValidCoordinates(userLocation.latitude, userLocation.longitude)) {
      L.circleMarker([userLocation.latitude, userLocation.longitude], {
        radius: 7,
        color: '#0d4f5c',
        fillColor: '#2ea089',
        fillOpacity: 0.9,
        weight: 2,
      })
        .bindPopup('Approximate selected location (~1 km precision)')
        .addTo(userLayer);

      if (radiusKm && radiusKm > 0) {
        L.circle([userLocation.latitude, userLocation.longitude], {
          radius: radiusKm * 1000,
          color: '#1b6d7c',
          weight: 1.2,
          fillColor: '#1b6d7c',
          fillOpacity: 0.06,
        }).addTo(userLayer);
      }

      fitPoints.push({ latitude: userLocation.latitude, longitude: userLocation.longitude });
    }

    const bounds = boundsFor(fitPoints);
    if (bounds) {
      if (
        bounds.minLatitude === bounds.maxLatitude &&
        bounds.minLongitude === bounds.maxLongitude
      ) {
        map.setView([bounds.minLatitude, bounds.minLongitude], 12);
      } else {
        map.fitBounds(
          [
            [bounds.minLatitude, bounds.minLongitude],
            [bounds.maxLatitude, bounds.maxLongitude],
          ],
          { padding: [36, 36], maxZoom: 13 },
        );
      }
    } else {
      map.setView([WORLD_VIEW.latitude, WORLD_VIEW.longitude], WORLD_VIEW.zoom);
    }
  }, [markers, selectedId, userLocation, radiusKm]);

  return (
    <div
      ref={containerRef}
      className={className}
      role="region"
      aria-label="Interactive map of clinical research centres"
    />
  );
}
