'use client';

import { useEffect, useRef, useState } from 'react';
import { AppStreamer } from '@nvidia/omniverse-webrtc-streaming-library';

interface StreamConfig {
  source: 'local' | 'stream';
  server: string;
  signalingPort: number;
  mediaPort: number;
}

interface SimViewerProps {
  onSceneEvent?: (event: unknown) => void;
}

type ConnectionState = 'disconnected' | 'connecting' | 'connected' | 'error';

export default function SimViewer({ onSceneEvent }: SimViewerProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [connState, setConnState] = useState<ConnectionState>('disconnected');
  const [error, setError] = useState<string | null>(null);

  const isaacHost = process.env.NEXT_PUBLIC_ISAAC_HOST ?? 'localhost';
  const signalingPort = parseInt(process.env.NEXT_PUBLIC_ISAAC_SIGNAL_PORT ?? '49100', 10);
  const mediaPort = parseInt(process.env.NEXT_PUBLIC_ISAAC_MEDIA_PORT ?? '47998', 10);

  useEffect(() => {
    const cfg: StreamConfig = {
      source: 'local',
      server: isaacHost,
      signalingPort,
      mediaPort,
    };

    setConnState('connecting');
    setError(null);

    try {
      AppStreamer.connect(cfg, {
        onCustomEvent: (msg: unknown) => {
          onSceneEvent?.(msg);
        },
        onStateChange: (msg: { state?: string }) => {
          if (msg?.state === 'connected') setConnState('connected');
          else if (msg?.state === 'error') {
            setConnState('error');
            setError('Stream connection failed');
          } else if (msg?.state === 'disconnected') {
            setConnState('disconnected');
          }
        },
      });
    } catch (e) {
      setConnState('error');
      setError(e instanceof Error ? e.message : 'Failed to initialize streamer');
    }
  }, [isaacHost, signalingPort, mediaPort, onSceneEvent]);

  return (
    <div className="sim-viewer" style={{
      position: 'relative',
      width: '100%',
      height: '100%',
      background: 'var(--bg-secondary)',
      borderRadius: '8px',
      overflow: 'hidden',
      border: '1px solid var(--border)',
    }}>
      <div ref={containerRef} id="nvidia-webrtc-canvas" style={{ width: '100%', height: '100%' }} />

      <div style={{
        position: 'absolute',
        top: '12px',
        left: '12px',
        display: 'flex',
        alignItems: 'center',
        gap: '6px',
        padding: '4px 10px',
        background: 'rgba(0,0,0,0.6)',
        borderRadius: '20px',
        backdropFilter: 'blur(8px)',
        border: '1px solid var(--border)',
        fontSize: '11px',
        fontWeight: 500,
        color: connState === 'connected' ? 'var(--green)' : connState === 'error' ? 'var(--red)' : 'var(--yellow)',
      }}>
        <span style={{
          width: '6px', height: '6px', borderRadius: '50%',
          background: connState === 'connected' ? 'var(--green)' : connState === 'error' ? 'var(--red)' : 'var(--yellow)',
          boxShadow: connState === 'connected' ? '0 0 6px var(--green)' : 'none',
        }} />
        {connState === 'connected' ? 'Isaac Sim Live'
          : connState === 'connecting' ? 'Connecting...'
          : connState === 'error' ? 'Stream Error'
          : 'Disconnected'}
      </div>

      {(connState === 'disconnected' || connState === 'connecting') && (
        <div style={{
          position: 'absolute',
          inset: 0,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: '16px',
          color: 'var(--text-secondary)',
        }}>
          <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path d="M15 10l4.553-2.277A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M3 8a2 2 0 012-2h8a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2V8z" />
          </svg>
          <div style={{ textAlign: 'center' }}>
            <div style={{ fontSize: '14px', fontWeight: 600, color: 'var(--text-primary)', marginBottom: '4px' }}>
              {connState === 'connecting' ? 'Connecting to Isaac Sim...' : 'Isaac Sim Not Connected'}
            </div>
            <div style={{ fontSize: '12px' }}>
              {isaacHost}:{signalingPort}
            </div>
          </div>
        </div>
      )}

      {connState === 'error' && error && (
        <div style={{
          position: 'absolute',
          inset: 0,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: '12px',
          color: 'var(--red)',
        }}>
          <div style={{ fontSize: '14px', fontWeight: 600 }}>Stream Error</div>
          <div style={{ fontSize: '12px', color: 'var(--text-secondary)', maxWidth: '280px', textAlign: 'center' }}>{error}</div>
        </div>
      )}
    </div>
  );
}
