import React, { useEffect, useLayoutEffect, useRef, useState } from 'react';
import axios from 'axios';
import { Send } from 'lucide-react';
import MessageBubble from './MessageBubble';
import TypingIndicator from './TypingIndicator';

import ChatHistory from './ChatHistory';
import { loadSession, makeId, newSession, saveSession } from '../chatHistory';

function botReplies(data) {
  const now = Date.now();
  const replies = [{
    id: now, sender: 'bot', text: data.message, suggestions: data.suggestions,
    options: data.followup_message ? [] : data.options,
    quick_replies: data.followup_message ? [] : data.quick_replies,
    ticket: data.ticket
  }];
  if (data.followup_message) replies.push({
    id: now + 1, sender: 'bot', text: data.followup_message,
    options: data.options, quick_replies: data.followup_quick_replies?.length ? data.followup_quick_replies : data.quick_replies
  });
  return replies;
}

export default function ChatInterface({ open, view, setView, input, setInput, inputRef }) {
  const [initial] = useState(loadSession);
  const [sessionId, setSessionId] = useState(initial.sessionId);
  const [messages, setMessages] = useState(initial.messages);
  const [failedId, setFailedId] = useState(null);
  const [storageFailed, setStorageFailed] = useState(false);
  const logRef = useRef(null);
  const pending = messages.at(-1)?.pending ? messages.at(-1) : null;
  const isTyping = Boolean(pending && failedId !== pending.id);

  useLayoutEffect(() => {
    setStorageFailed(!saveSession({ sessionId, messages }));
  }, [sessionId, messages]);

  useEffect(() => {
    const log = logRef.current;
    if (!open || view !== 'chat' || !log) return;
    const lastRow = log.querySelector('.message-row:last-child');
    if (lastRow && lastRow.offsetHeight > log.clientHeight) {
      log.scrollTop += lastRow.getBoundingClientRect().top - log.getBoundingClientRect().top - 10;
    } else {
      log.scrollTop = log.scrollHeight;
    }
  }, [open, view, messages, isTyping, failedId]);

  useEffect(() => {
    if (!pending || failedId === pending.id) return;
    let active = true;
    axios.post('/api/chat', { session_id: sessionId, request_id: pending.id, message: pending.text }, { timeout: 90000 })
      .then(({ data }) => {
        if (typeof data?.message !== 'string') throw new Error('Invalid chat response');
        if (active) setMessages(prev => [...prev.map(m => m.id === pending.id ? { ...m, pending: false } : m), ...botReplies(data)]);
      })
      .catch(() => { if (active) setFailedId(pending.id); });
    return () => { active = false; };
  }, [sessionId, pending, failedId]);

  function sendMessage(text) {
    const value = text.trim();
    if (!value || pending) return;
    const message = { id: makeId(), time: Date.now(), sender: 'user', text: value, pending: true };
    setMessages(prev => prev.at(-1)?.pending ? prev : [...prev, message]);
    setInput('');
  }

  function showChat() {
    setView('chat');
    requestAnimationFrame(() => inputRef.current?.focus({ preventScroll: true }));
  }

  function startChat() {
    const next = newSession();
    setSessionId(next.sessionId);
    setMessages(next.messages);
    setFailedId(null);
    setInput('');
    showChat();
  }

  function selectOption(option, selectedClass, price) {
    if (option.type === 'hotel') {
      sendMessage(`I would like to select hotel ${option.name} for ${price}`);
    } else {
      sendMessage(`I would like to select ${selectedClass} class on ${option.airline_name} ${option.flight_numbers} for ${price}`);
    }
  }

  return (
    <>
      <div className="chat-tabs" role="group" aria-label="Chat views">
        <button aria-pressed={view === 'chat'} onClick={showChat}>Chat</button>
        <button aria-pressed={view === 'history'} onClick={() => setView('history')}>History</button>
      </div>
      {view === 'history' ? <ChatHistory sessionId={sessionId} messages={messages}
        startChat={startChat} canStart={!isTyping} showChat={showChat} /> : <>
      <div className="chat-log" ref={logRef} role="log" aria-label="Conversation" aria-live="polite">
        {messages.map((message, index) => {
          const date = new Date(message.time ?? message.id);
          const previous = messages[index - 1];
          const showDate = !previous || date.toDateString() !== new Date(previous.time ?? previous.id).toDateString();
          return <React.Fragment key={message.id}>
            {showDate && <div className="chat-date">{date.toDateString() === new Date().toDateString() ? 'Today' : date.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })}</div>}
            <MessageBubble message={message} actionable={index === messages.length - 1 && !isTyping}
              onQuickReply={sendMessage} onOptionSelect={selectOption} />
          </React.Fragment>;
        })}
        {isTyping && <div role="status" aria-label="Sanchari is typing"><TypingIndicator /></div>}
        {failedId && pending && <div className="chat-error" role="alert">Sanchari couldn’t get a reply. <button onClick={() => setFailedId(null)}>Retry</button></div>}
      </div>
      <form className="composer" onSubmit={e => { e.preventDefault(); sendMessage(input); }}>
        <input ref={inputRef} value={input} onChange={e => setInput(e.target.value)} placeholder="Message Sanchari…" aria-label="Your message" autoComplete="off" />
        <button type="submit" aria-label="Send message" disabled={!input.trim() || Boolean(pending)}><Send size={18} /></button>
      </form>
      </>}
      {storageFailed && <p className="chat-error" role="status">Your browser couldn’t save this chat. Keep this page open to continue.</p>}
    </>
  );
}
