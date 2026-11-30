import React from 'react';
import { ExternalLink } from 'lucide-react';
import destinations from '../../../../shared/destinations.json';
import TripMap from './TripMap';

const places = new Map(destinations.map(place => [place.name, place]));

export default function TripSuggestions({ suggestions }) {
  return <ul className="chat-suggestions" aria-label="Trip recommendations">
    {suggestions.map(({ destination, detail, website, map }) => {
      const place = places.get(destination);
      return <li key={destination}>
        {place && <img src={`/images/${place.image}.webp`} alt={place.alt} loading="lazy" />}
        <div className="chat-suggestion-body">
          <strong>{destination}</strong>
          {place && <span className="suggestion-location">{[place.region, place.country].filter(Boolean).join(' · ')}</span>}
          {detail && <p>{detail}</p>}
          <TripMap map={map} place={place} name={destination} />
          {website && <>
            <p>{website.reason}</p>
            <a href={website.url} target="_blank" rel="noopener noreferrer" aria-label={`Search ${website.name} for ${destination} (opens in a new tab)`}>
              Search {website.name} <ExternalLink size={14} aria-hidden="true" />
            </a>
          </>}
        </div>
      </li>;
    })}
  </ul>;
}
