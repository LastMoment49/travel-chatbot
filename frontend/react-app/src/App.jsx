import React, { useEffect, useRef, useState } from 'react';
import { ArrowDown, ArrowRight, Compass, MapPin, MessageCircle, X } from 'lucide-react';
import ChatInterface from './components/ChatInterface';
import DestinationExplorer from './components/DestinationExplorer';

export default function App() {
  const [open, setOpen] = useState(false);
  const [view, setView] = useState('chat');
  const [draft, setDraft] = useState('');
  const opener = useRef(null);
  const composer = useRef(null);

  function openChat(event, prompt) {
    opener.current = event.currentTarget;
    setView('chat');
    if (prompt) setDraft(prompt);
    setOpen(true);
    requestAnimationFrame(() => composer.current?.focus({ preventScroll: true }));
  }

  function openHistory(event) {
    opener.current = event.currentTarget;
    setView('history');
    setOpen(true);
    requestAnimationFrame(() => document.querySelector('.chat-tabs button[aria-pressed="true"]')?.focus({ preventScroll: true }));
  }

  function closeChat() {
    setOpen(false);
    opener.current?.focus({ preventScroll: true });
  }

  useEffect(() => {
    if (!open) return;
    const onKey = (event) => {
      if (event.key === 'Escape') closeChat();
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open]);

  return (
    <>
      <header className="site-header">
        <div className="shell header-row">
          <a className="wordmark" href="#top" aria-label="Sanchari home"><Compass aria-hidden="true" /><span>Sanchari<i>.</i></span></a>
          <nav className="primary-nav" aria-label="Main navigation">
            <a href="#top">Explore</a>
            <a href="#destinations">Destinations</a>
            <button onClick={openHistory}>Chat history</button>
          </nav>
          <button className="header-chat" aria-label="Travel assistant" onClick={openChat}><MessageCircle size={16} /><span>Travel assistant</span></button>
        </div>
      </header>
      <main id="top" className="shell">
        <section className="hero" aria-labelledby="hero-heading">
          <img className="hero-photo" src="/images/alpine-lake.webp" alt="Mountains and a lakeside boathouse reflected in Lago di Braies" fetchPriority="high" />
          <div className="hero-shade" />
          <div className="hero-copy">
            <div className="hero-kicker"><span /> PERSONAL TRAVEL PLANNER</div>
            <h1 id="hero-heading">Where to <em>next?</em></h1>
            <p>Explore places on a map, compare road travel options, and find flights and stays with Sanchari.</p>
            <button className="plan-button" onClick={openChat}>Plan my trip <ArrowRight size={17} /></button>
          </div>
          <div className="photo-caption"><MapPin size={17} /><div><strong>Lago di Braies</strong><span>Dolomites, Italy</span></div></div>
        </section>
        <DestinationExplorer onPlan={(event, place) => openChat(event, `Plan an itinerary for ${place.name}`)} />
      </main>
      <section id="roamly-chat" className="chat-window" hidden={!open} role="dialog" aria-label="Sanchari travel chat">
        <header className="chat-header">
          <div className="chat-emblem"><Compass size={26} /></div>
          <div><h2>Sanchari</h2><span>Travel assistant</span></div>
          <button className="chat-close" onClick={closeChat} aria-label="Close chat"><X size={21} /></button>
        </header>
        <ChatInterface open={open} view={view} setView={setView} input={draft} setInput={setDraft} inputRef={composer} />
      </section>
      <button className="chat-launcher" onClick={open ? closeChat : openChat} aria-expanded={open} aria-controls="roamly-chat" aria-label={open ? 'Minimize chat' : 'Open Sanchari chat'}>
        {open ? <ArrowDown size={23} /> : <MessageCircle size={23} />}<span>{open ? 'Minimize' : 'Ask Sanchari'}</span>
      </button>
    </>
  );
}
