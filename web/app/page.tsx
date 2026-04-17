'use client';

import { useState, useCallback } from 'react';
import dynamic from 'next/dynamic';
import SceneGraphPanel from '@/components/SceneGraphPanel';
import ChatPanel from '@/components/ChatPanel';

// SimViewer uses browser-only WebRTC SDK — load client-side only
const SimViewer = dynamic(() => import('@/components/SimViewer'), { ssr: false });

export default function Home() {
  const [hadEvent, setHadEvent] = useState(false);

  const handleSceneEvent = useCallback((_event: unknown) => {
    setHadEvent(true);
  }, []);

  return (
    <main style={{
      display: 'flex',
      flexDirection: 'column',
      height: '100vh',
      background: 'var(--bg-primary)',
      overflow: 'hidden',
    }}>
      {/* Header */}
      <header style={{
        height: '48px',
        borderBottom: '1px solid var(--border)',
        display: 'flex',
        alignItems: 'center',
        padding: '0 20px',
        gap: '12px',
        background: 'var(--bg-secondary)',
        flexShrink: 0,
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
            <path d="M12 2L2 7l10 5 10-5-10-5z" stroke="var(--accent)" strokeWidth="1.5" strokeLinejoin="round" />
            <path d="M2 17l10 5 10-5" stroke="var(--accent)" strokeWidth="1.5" strokeLinejoin="round" />
            <path d="M2 12l10 5 10-5" stroke="var(--accent-dim)" strokeWidth="1.5" strokeLinejoin="round" />
          </svg>
          <span style={{ fontSize: '14px', fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '-0.01em' }}>
            Omniverse Agent Studio
          </span>
        </div>
        <div style={{ flex: 1 }} />
        {hadEvent && (
          <div style={{
            fontSize: '11px',
            color: 'var(--text-muted)',
            padding: '2px 8px',
            background: 'var(--bg-elevated)',
            borderRadius: '4px',
            border: '1px solid var(--border)',
          }}>
            Scene event received
          </div>
        )}
      </header>

      {/* 3-column layout */}
      <div style={{
        flex: 1,
        display: 'grid',
        gridTemplateColumns: '220px 1fr 300px',
        gap: '8px',
        padding: '8px',
        overflow: 'hidden',
        minHeight: 0,
      }}>
        {/* Left: Scene Graph */}
        <div style={{ overflow: 'hidden', minHeight: 0 }}>
          <SceneGraphPanel />
        </div>

        {/* Center: Isaac Sim Viewer */}
        <div style={{ overflow: 'hidden', minHeight: 0 }}>
          <SimViewer onSceneEvent={handleSceneEvent} />
        </div>

        {/* Right: Chat */}
        <div style={{ overflow: 'hidden', minHeight: 0 }}>
          <ChatPanel />
        </div>
      </div>
    </main>
  );
}
