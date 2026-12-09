import { useEffect, useRef, useState } from 'react';
import { WS_BASE_URL } from '../services/api';
import { WsEnvelope } from '../types';

export function useLiveWs(
  onEvent: (event: WsEnvelope) => void,
  onReconnect?: () => void
) {
  const [connected, setConnected] = useState(false);
  const onEventRef = useRef(onEvent);
  const onReconnectRef = useRef(onReconnect);
  onEventRef.current = onEvent;
  onReconnectRef.current = onReconnect;

  useEffect(() => {
    let ws: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let pingTimer: number | null = null;
    let closedByUser = false;
    let hadConnectedOnce = false;

    const connect = () => {
      try {
        ws = new WebSocket(WS_BASE_URL);
      } catch {
        reconnectTimer = window.setTimeout(connect, 3000);
        return;
      }

      ws.onopen = () => {
        setConnected(true);
        if (hadConnectedOnce && onReconnectRef.current) {
          // Resync full REST state on reconnect so no missed events cause drift
          onReconnectRef.current();
        }
        hadConnectedOnce = true;
        pingTimer = window.setInterval(() => {
          if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send('ping');
          }
        }, 20000);
      };

      ws.onmessage = (evt) => {
        try {
          const parsed = JSON.parse(evt.data) as WsEnvelope;
          if (parsed.event_type && parsed.event_type !== 'pong') {
            onEventRef.current(parsed);
          }
        } catch {
          // ignore malformed frames
        }
      };

      ws.onclose = () => {
        setConnected(false);
        if (pingTimer) window.clearInterval(pingTimer);
        if (!closedByUser) {
          reconnectTimer = window.setTimeout(connect, 2500);
        }
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();

    return () => {
      closedByUser = true;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      if (pingTimer) window.clearInterval(pingTimer);
      ws?.close();
    };
  }, []);

  return { connected };
}
