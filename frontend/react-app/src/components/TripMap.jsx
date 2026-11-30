import React, { lazy, Suspense, useState } from 'react';
import { ExternalLink, MapPin } from 'lucide-react';

const RouteMap = lazy(() => import('./RouteMap'));

function mapsLocation(place) {
  return [place.label, place.country].filter(Boolean).join(', ');
}

function TripMap({ map, place, name }) {
  const [open, setOpen] = useState(Boolean(map));
  const destination = map?.destination ?? { name, label: place?.mapCenter || name, country: place?.country, point: place?.coordinates };
  const { origin, route } = map || {};
  const transit = map?.mode === 'bus';
  const params = origin
    ? { origin: mapsLocation(origin), destination: mapsLocation(destination), travelmode: transit ? 'transit' : 'driving' }
    : { query: mapsLocation(destination) };
  const href = `https://www.google.com/maps/${origin ? 'dir' : 'search'}/?${new URLSearchParams({ api: '1', ...params })}`;
  const hours = Math.floor((route?.minutes || 0) / 60);
  const mins = (route?.minutes || 0) % 60;
  return <div className="trip-map">
    <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}>
      <MapPin size={14} aria-hidden="true" />{open ? 'Hide map' : 'Show map'}
    </button>
    {open && <>
      <Suspense fallback={<p>Loading map…</p>}>
        <RouteMap destination={destination} origin={origin} route={route} />
      </Suspense>
      {origin && <p className="trip-map-caption">{origin.label} → {destination.label}</p>}
      {!origin && destination.label !== name && <p>Map centered on {destination.label}.</p>}
      {route && <p>Driving estimate · {route.km.toLocaleString()} km · {hours > 0 && `${hours} hr `}{mins > 0 && `${mins} min`}</p>}
      {origin && !route && <p>Open directions to check the route and travel time.</p>}
      <a className="map-external" href={href} target="_blank" rel="noopener noreferrer">
        {origin ? (transit ? 'Open transit directions' : 'Open driving directions') : 'Open in Google Maps'} <ExternalLink size={12} aria-hidden="true" />
      </a>
    </>}
  </div>;
}

export default React.memo(TripMap);
