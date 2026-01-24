/**
 * VAPI Web Client for browser-based voice calls.
 *
 * Usage:
 *   import { useVapi } from '@/lib/vapi';
 *
 *   function MyComponent() {
 *     const { start, stop, isCallActive, isMuted, toggleMute } = useVapi();
 *
 *     return (
 *       <button onClick={isCallActive ? stop : start}>
 *         {isCallActive ? 'End Call' : 'Start Call'}
 *       </button>
 *     );
 *   }
 */

import Vapi from "@vapi-ai/web";
import { useCallback, useEffect, useRef, useState } from "react";

// VAPI configuration from environment
const VAPI_PUBLIC_KEY = process.env.NEXT_PUBLIC_VAPI_PUBLIC_KEY || "";
const VAPI_ASSISTANT_ID = process.env.NEXT_PUBLIC_VAPI_ASSISTANT_ID || "";

// Debug logging
if (typeof window !== "undefined") {
  console.log("[VAPI Config] Public Key:", VAPI_PUBLIC_KEY ? `${VAPI_PUBLIC_KEY.slice(0, 8)}...` : "NOT SET");
  console.log("[VAPI Config] Assistant ID:", VAPI_ASSISTANT_ID || "NOT SET");
}

export interface VapiMessage {
  type: "transcript" | "function-call" | "hang" | "speech-start" | "speech-end";
  role?: "user" | "assistant";
  transcript?: string;
  transcriptType?: "partial" | "final";
  functionCall?: {
    name: string;
    parameters: Record<string, unknown>;
  };
}

export interface UseVapiOptions {
  assistantId?: string;
  onMessage?: (message: VapiMessage) => void;
  onError?: (error: Error) => void;
  onCallStart?: () => void;
  onCallEnd?: () => void;
  onSpeechStart?: () => void;
  onSpeechEnd?: () => void;
}

export interface UseVapiReturn {
  start: (assistantOverrides?: Record<string, unknown>) => Promise<void>;
  stop: () => void;
  toggleMute: () => void;
  isCallActive: boolean;
  isMuted: boolean;
  isConnecting: boolean;
  isSpeaking: boolean;
  transcript: string[];
  error: Error | null;
}

export function useVapi(options: UseVapiOptions = {}): UseVapiReturn {
  const {
    assistantId = VAPI_ASSISTANT_ID,
    onMessage,
    onError,
    onCallStart,
    onCallEnd,
    onSpeechStart,
    onSpeechEnd,
  } = options;

  const vapiRef = useRef<Vapi | null>(null);
  const [isCallActive, setIsCallActive] = useState(false);
  const [isConnecting, setIsConnecting] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [transcript, setTranscript] = useState<string[]>([]);
  const [error, setError] = useState<Error | null>(null);

  // Initialize VAPI client
  useEffect(() => {
    if (!VAPI_PUBLIC_KEY) {
      console.warn("VAPI public key not configured");
      return;
    }

    const vapi = new Vapi(VAPI_PUBLIC_KEY);
    vapiRef.current = vapi;

    // Event handlers
    vapi.on("call-start", () => {
      setIsCallActive(true);
      setIsConnecting(false);
      setError(null);
      onCallStart?.();
    });

    vapi.on("call-end", () => {
      setIsCallActive(false);
      setIsConnecting(false);
      setIsSpeaking(false);
      onCallEnd?.();
    });

    vapi.on("speech-start", () => {
      setIsSpeaking(true);
      onSpeechStart?.();
    });

    vapi.on("speech-end", () => {
      setIsSpeaking(false);
      onSpeechEnd?.();
    });

    vapi.on("message", (message: VapiMessage) => {
      // Handle transcript updates
      if (message.type === "transcript" && message.transcriptType === "final") {
        const text = message.transcript || "";
        const role = message.role === "user" ? "You" : "Agent";
        setTranscript((prev) => [...prev, `${role}: ${text}`]);
      }

      onMessage?.(message);
    });

    vapi.on("error", (err: unknown) => {
      // Log full error details
      console.error("VAPI error details:", JSON.stringify(err, null, 2));
      const errorObj = err instanceof Error ? err : new Error(JSON.stringify(err));
      setError(errorObj);
      setIsConnecting(false);
      onError?.(errorObj);
    });

    return () => {
      vapi.stop();
    };
  }, [onCallEnd, onCallStart, onError, onMessage, onSpeechEnd, onSpeechStart]);

  const start = useCallback(
    async (assistantOverrides?: Record<string, unknown>) => {
      if (!vapiRef.current) {
        setError(new Error("VAPI not initialized"));
        return;
      }

      if (!assistantId) {
        setError(new Error("No assistant ID configured"));
        return;
      }

      setIsConnecting(true);
      setError(null);
      setTranscript([]);

      try {
        console.log("[VAPI] Starting call with assistant:", assistantId);
        await vapiRef.current.start(assistantId, assistantOverrides);
      } catch (err) {
        console.error("[VAPI] Start call error:", err);
        setIsConnecting(false);
        const errorMessage = err instanceof Error
          ? err.message
          : typeof err === 'object'
            ? JSON.stringify(err)
            : String(err);
        setError(new Error(`Failed to start call: ${errorMessage}`));
      }
    },
    [assistantId]
  );

  const stop = useCallback(() => {
    vapiRef.current?.stop();
    setIsCallActive(false);
    setIsConnecting(false);
  }, []);

  const toggleMute = useCallback(() => {
    if (vapiRef.current && isCallActive) {
      const newMuted = !isMuted;
      vapiRef.current.setMuted(newMuted);
      setIsMuted(newMuted);
    }
  }, [isCallActive, isMuted]);

  return {
    start,
    stop,
    toggleMute,
    isCallActive,
    isMuted,
    isConnecting,
    isSpeaking,
    transcript,
    error,
  };
}

// Singleton VAPI instance for non-React usage
let vapiInstance: Vapi | null = null;

export function getVapiClient(): Vapi {
  if (!vapiInstance && VAPI_PUBLIC_KEY) {
    vapiInstance = new Vapi(VAPI_PUBLIC_KEY);
  }
  if (!vapiInstance) {
    throw new Error("VAPI not configured - missing NEXT_PUBLIC_VAPI_PUBLIC_KEY");
  }
  return vapiInstance;
}

export { VAPI_PUBLIC_KEY, VAPI_ASSISTANT_ID };
