import React, { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

export default function RouteMap({ destination, origin, route }) {
  const element = useRef(null);
  const [tileFailure, setTileFailure] = useState(false);

  useEffect(() => {
    if (!element.current || !destination.point) return;
    const map = L.map(element.current, { scrollWheelZoom: false, zoomControl: true });
    map.attributionControl.setPrefix(false);
    const tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> · <a href="https://www.geonames.org/">GeoNames</a>',
    }).addTo(map);
    let loaded = false;
    tiles.on('tileload', () => { loaded = true; setTileFailure(false); });
    tiles.on('tileerror', () => { if (!loaded) setTileFailure(true); });
    const points = [];
    if (route?.line?.length) {
      L.polyline(route.line, { weight: 4, color: '#186a93' }).addTo(map);
      points.push(...route.line);
    }
    for (const [place, color] of [[origin, '#285a44'], [destination, '#bd592e']]) {
      if (!place?.point) continue;
      const label = document.createElement('span');
      label.textContent = place.label;
      L.circleMarker(place.point, { radius: 7, color: '#fff', weight: 2, fillColor: color, fillOpacity: 1 })
        .bindTooltip(label).addTo(map);
      points.push(place.point);
    }
    function frame() {
      if (!element.current?.clientWidth) return;
      map.invalidateSize();
      if (points.length > 1) map.fitBounds(L.latLngBounds(points), { padding: [15, 16], maxZoom: 14, animate: false });
      else map.setView(destination.point, 12);
    }
    frame();
    const observer = new ResizeObserver(frame);
    observer.observe(element.current);
    return () => { observer.disconnect(); map.remove(); };
  }, [destination, origin, route]);

  if (!destination.point) {
    const query = [destination.label, destination.country].filter(Boolean).join(', ');
    return <iframe className="trip-map-frame" title={`Map of ${destination.name}`}
      loading="lazy" src={`https://maps.google.com/maps?${new URLSearchParams({ q: query, output: 'embed' })}`} />;
  }
  return <>
    <div ref={element} className="trip-map-frame" role="region" aria-label={`Interactive map of ${destination.name}`} />
    {tileFailure && <p>Map tiles couldn’t load. Open Google Maps below to see the area.</p>}
  </>;
}
