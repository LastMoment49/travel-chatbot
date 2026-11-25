import React, { useState } from 'react';
import ChatInterface from './components/ChatInterface';

function App() {
  const [currentFlow, setCurrentFlow] = useState(null);

  return (
    <div className="min-h-screen bg-slate-100 flex items-center justify-center p-2 sm:p-4">
      <div className="w-full max-w-6xl h-[94vh] bg-white border border-slate-200 rounded-2xl shadow-lg overflow-hidden flex flex-col">
        <header className="bg-brand text-white px-5 py-4 border-b border-slate-800 flex justify-between items-center">
          <div className="flex items-center gap-3">
            <img
              src="/roamly-icon.svg"
              alt="Roamly Logo"
              className="w-9 h-9 rounded-lg shadow-sm"
            />
            <div>
              <h1 className="text-lg sm:text-xl font-bold tracking-tight leading-none">
                Roamly
              </h1>
              <p className="text-slate-300 text-xs mt-1">
                Your Journey, One Conversation Away.
              </p>
            </div>
          </div>

          {currentFlow && (
            <span
              className={`px-3 py-1 rounded-full text-xs font-semibold tracking-wide flex items-center gap-1.5 ${
                currentFlow === 'Flight Booking'
                  ? 'bg-blue-500/20 text-blue-200 border border-blue-400/30'
                  : currentFlow === 'Hotel Booking'
                  ? 'bg-amber-500/20 text-amber-200 border border-amber-400/30'
                  : 'bg-emerald-500/20 text-emerald-200 border border-emerald-400/30'
              }`}
            >
              {currentFlow === 'Flight Booking' && '✈️ '}
              {currentFlow === 'Hotel Booking' && '🏨 '}
              {currentFlow === 'Itinerary Plan' && '🗺️ '}
              {currentFlow}
            </span>
          )}
        </header>

        <main className="flex-1 overflow-hidden relative">
          <ChatInterface onFlowChange={setCurrentFlow} />
        </main>

        <footer className="bg-slate-50 border-t border-slate-200 px-5 py-2 text-center text-xs text-slate-400">
          Roamly – AI Travel Booking Assistant
        </footer>
      </div>
    </div>
  );
}

export default App;
