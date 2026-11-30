// The tab key also belongs to the previous release. Keep it to migrate active bookings.
const activeKey = 'roamly.chat.v1';
const archivePrefix = 'sanchari.history.v1.';
export const makeId = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), byte => byte.toString(16).padStart(2, '0')).join('');

export function newSession() {
  return {
    sessionId: makeId(),
    messages: [{
      id: Date.now(), sender: 'bot',
      text: 'Hi, I’m Sanchari. Where would you like to go? I can show you a map, plan a road trip, or help you find flights and stays.',
      quick_replies: ['Plan a road trip', 'Show a map', 'Suggest places', 'Find a booking website', 'Book a flight', 'Book a hotel', 'Plan an itinerary']
    }]
  };
}

function parseSession(raw) {
  try {
    const saved = JSON.parse(raw);
    if (typeof saved?.sessionId !== 'string' || !Array.isArray(saved.messages) || !saved.messages.length) return null;
    const valid = saved.messages.every(message => message?.id && ['user', 'bot'].includes(message.sender) &&
      typeof message.text === 'string' && Number.isFinite(new Date(message.time ?? message.id).getTime()));
    return valid ? saved : null;
  } catch {
    return null;
  }
}

export function loadSession() {
  try {
    const saved = parseSession(sessionStorage.getItem(activeKey));
    if (saved && saved.messages.length > 1) return saved;
  } catch { /* The conversation can still run in memory. */ }
  return newSession();
}

export function saveSession(session) {
  const raw = JSON.stringify(session);
  let savedTab = true;
  let savedArchive = true;
  try { sessionStorage.setItem(activeKey, raw); } catch { savedTab = false; }
  if (session.messages.some(message => message.sender === 'user')) {
    try { localStorage.setItem(archivePrefix + session.sessionId, raw); } catch { savedArchive = false; }
  }
  return savedTab && savedArchive;
}

export function listHistory(current) {
  const found = new Map();
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (!key?.startsWith(archivePrefix)) continue;
      const saved = parseSession(localStorage.getItem(key));
      if (saved) found.set(saved.sessionId, saved);
    }
  } catch { /* Show the active conversation even when storage is unavailable. */ }
  if (current.messages.some(message => message.sender === 'user')) found.set(current.sessionId, current);
  return [...found.values()].sort((a, b) => lastActivity(b) - lastActivity(a));
}

export function lastActivity(session) {
  const last = session.messages.at(-1);
  return new Date(last.time ?? last.id);
}
