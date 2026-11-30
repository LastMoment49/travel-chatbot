import React, { useState } from 'react';
import { ArrowDown, ArrowUpRight, Landmark, Leaf, Search, Waves, X } from 'lucide-react';
import destinations from '../../../../shared/destinations.json';

const icons = { Coast: Waves, Culture: Landmark, Nature: Leaf };
const categories = ['All places', ...Object.keys(icons)];
const pageSize = 12;
const countryAliases = { 'United States': 'USA America', 'United Kingdom': 'UK Britain', 'United Arab Emirates': 'UAE', 'Türkiye': 'Turkey' };

function searchable(text) {
  return text.normalize('NFD').replace(/\p{Mark}/gu, '').toLowerCase();
}

export default function DestinationExplorer({ onPlan }) {
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('All places');
  const [limit, setLimit] = useState(pageSize);
  const words = searchable(query.trim()).split(/\s+/);
  const matches = destinations.filter(place => {
    if (category !== 'All places' && place.category !== category) return false;
    const content = searchable([place.name, place.country, countryAliases[place.country], place.region, place.category,
      ...place.highlights, ...(place.aliases || [])].join(' '));
    return words.every(word => content.includes(word));
  });
  const visible = matches.slice(0, limit);

  function changeQuery(value) {
    setQuery(value);
    setLimit(pageSize);
  }

  return (
    <section className="destinations" id="destinations" aria-labelledby="places-heading">
      <div className="dest-heading">
        <h2 id="places-heading">Destination inspiration</h2>
        <div className="filters" role="group" aria-label="Filter destinations">
          {categories.map(item => <button key={item} aria-pressed={category === item}
            onClick={() => { setCategory(item); setLimit(pageSize); }}>{item}</button>)}
        </div>
      </div>
      <div className="place-tools">
        <label className="place-search">
          <Search size={17} aria-hidden="true" />
          <input type="search" aria-label="Search destinations" placeholder="Search places, countries or landmarks"
            value={query} onChange={event => changeQuery(event.target.value)} />
        </label>
        <span className="place-count" role="status">{matches.length} {matches.length === 1 ? 'destination' : 'destinations'}</span>
      </div>
      <div className="destination-grid">
        {visible.map(place => {
          const Icon = icons[place.category];
          return (
            <button className="place-card" key={place.name}
              onClick={event => onPlan(event, place)} aria-label={`Plan a trip to ${place.name}, ${place.country}`}>
              <span className="place-visual">
                <img src={`/images/${place.image}.webp`} alt={place.alt} loading="lazy" decoding="async" />
                <span className="place-shade" />
                <span className="place-type"><Icon size={13} />{place.category}</span>
                <span className="card-bottom"><span><span className="place-country">{[place.region, place.country].filter(Boolean).join(' · ')}</span>
                  <strong>{place.name}</strong></span><span className="place-arrow"><ArrowUpRight size={18} /></span></span>
              </span>
              <span className="place-highlights">{place.highlights.join(' · ')}</span>
            </button>
          );
        })}
      </div>
      {matches.length === 0 && <div className="places-empty">
        <p>No destinations match your search.</p>
        <button onClick={() => { changeQuery(''); setCategory('All places'); }}><X size={14} /> Clear filters</button>
      </div>}
      {visible.length < matches.length && <div className="directory-more">
        <button onClick={() => setLimit(limit + pageSize)}>Show more places <ArrowDown size={15} /></button>
        <span>{visible.length} of {matches.length}</span>
      </div>}
      <a className="photo-credits-link" href="/photo-credits.html">Photo credits</a>
    </section>
  );
}
