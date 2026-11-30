import React, { useEffect, useState } from 'react';
import { ArrowLeft, ChevronRight, MessageCircle, Plus } from 'lucide-react';
import { lastActivity, listHistory } from '../chatHistory';
import MessageBubble from './MessageBubble';

function title(session) {
  return session.messages.find(message => message.sender === 'user')?.text || 'Travel chat';
}

export default function ChatHistory({ sessionId, messages, startChat, canStart, showChat }) {
  const [sessions, setSessions] = useState(() => listHistory({ sessionId, messages }));
  const [selectedId, setSelectedId] = useState(null);
  useEffect(() => {
    function refresh() { setSessions(listHistory({ sessionId, messages })); }
    refresh();
    window.addEventListener('storage', refresh);
    return () => window.removeEventListener('storage', refresh);
  }, [sessionId, messages]);
  const selected = sessions.find(session => session.sessionId === selectedId);

  if (selected) return (
    <>
      <div className="history-controls">
        <button onClick={() => setSelectedId(null)}><ArrowLeft size={15} /> All chats</button>
        {selectedId === sessionId && <button onClick={showChat}>Continue chat <ChevronRight size={15} /></button>}
      </div>
      <div className="chat-log history-transcript" role="region" tabIndex={0} aria-label="Saved conversation">
        <h3>{title(selected)}</h3>
        {selected.messages.map(message => <MessageBubble key={message.id} message={message} actionable={false} />)}
      </div>
    </>
  );

  return (
    <div className="history-list">
      <div className="history-controls"><h3>Saved chats</h3><button onClick={startChat} disabled={!canStart}><Plus size={15} /> New chat</button></div>
      {sessions.length === 0 ? <p className="history-empty">Your conversations will appear here after you send a message.</p> :
        <ul>{sessions.map(session => (
          <li key={session.sessionId}>
            <button className="history-item" onClick={() => setSelectedId(session.sessionId)}>
              <MessageCircle size={19} />
              <span><strong>{title(session)}</strong><small>{lastActivity(session).toLocaleString(undefined, { month: 'short', day: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit' })} · {session.messages.length} messages</small></span>
              <ChevronRight size={16} />
            </button>
          </li>
        ))}</ul>}
    </div>
  );
}
