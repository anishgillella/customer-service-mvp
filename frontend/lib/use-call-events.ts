"use client";

import { useEffect, useRef, useCallback, useState } from "react";

interface CallEventData {
  call_id: string;
  event_type: string;
  timestamp: string;
  is_active: boolean;
  status: string;
  ended_reason?: string;
  duration_seconds?: number;
  transcript?: string;
  summary?: string;
  outcome?: string;
  key_topics?: string[];
  recording_url?: string;
  cost?: number;
}

interface UseCallEventsOptions {
  callId: string;
  onStatusChange?: (data: CallEventData) => void;
  onCallEnded?: (data: CallEventData) => void;
  onError?: (error: Error) => void;
  enabled?: boolean;
}

/**
 * Hook to subscribe to real-time call status updates via Server-Sent Events.
 *
 * This is more efficient than polling and provides immediate updates when:
 * - Call status changes (ringing, in-progress, etc.)
 * - Call ends (with transcript, summary, duration, etc.)
 *
 * @example
 * ```tsx
 * const { isConnected, lastEvent } = useCallEvents({
 *   callId: "call-123",
 *   onCallEnded: (data) => {
 *     console.log("Call ended:", data.summary);
 *     setCallActive(false);
 *   },
 * });
 * ```
 */
export function useCallEvents({
  callId,
  onStatusChange,
  onCallEnded,
  onError,
  enabled = true,
}: UseCallEventsOptions) {
  const [isConnected, setIsConnected] = useState(false);
  const [lastEvent, setLastEvent] = useState<CallEventData | null>(null);
  const eventSourceRef = useRef<EventSource | null>(null);

  const connect = useCallback(() => {
    if (!callId || !enabled) return;

    // Close existing connection
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
    }

    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    const url = `${apiUrl}/api/v1/vapi/calls/${callId}/events`;

    console.log(`[CallEvents] Connecting to SSE stream: ${url}`);

    const eventSource = new EventSource(url);
    eventSourceRef.current = eventSource;

    eventSource.onopen = () => {
      console.log("[CallEvents] SSE connection opened");
      setIsConnected(true);
    };

    eventSource.addEventListener("call_status", (event) => {
      try {
        const data: CallEventData = JSON.parse(event.data);
        console.log("[CallEvents] Received event:", data);
        setLastEvent(data);

        onStatusChange?.(data);

        // Check if call ended
        if (!data.is_active || data.event_type === "ended") {
          console.log("[CallEvents] Call ended, closing SSE stream");
          onCallEnded?.(data);
          eventSource.close();
          setIsConnected(false);
        }
      } catch (e) {
        console.error("[CallEvents] Error parsing event:", e);
      }
    });

    eventSource.onerror = (error) => {
      console.error("[CallEvents] SSE error:", error);
      setIsConnected(false);

      // EventSource will automatically try to reconnect
      // But if the call ended, we should close it
      if (eventSource.readyState === EventSource.CLOSED) {
        console.log("[CallEvents] SSE connection closed");
        onError?.(new Error("SSE connection closed"));
      }
    };
  }, [callId, enabled, onStatusChange, onCallEnded, onError]);

  const disconnect = useCallback(() => {
    if (eventSourceRef.current) {
      console.log("[CallEvents] Disconnecting SSE stream");
      eventSourceRef.current.close();
      eventSourceRef.current = null;
      setIsConnected(false);
    }
  }, []);

  // Connect when callId changes or enabled changes
  useEffect(() => {
    if (enabled && callId) {
      connect();
    }

    return () => {
      disconnect();
    };
  }, [callId, enabled, connect, disconnect]);

  return {
    isConnected,
    lastEvent,
    connect,
    disconnect,
  };
}
