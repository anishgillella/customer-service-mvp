"use client";

import * as React from "react";
import { Phone, PhoneOff, Mic, MicOff, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { useVapi, VapiMessage } from "@/lib/vapi";
import { cn } from "@/lib/utils";
import { VoiceCallOptionsDialog } from "./voice-call-options-dialog";
import { voiceApi } from "@/lib/api";
import { useCallEvents } from "@/lib/use-call-events";

interface CallEndData {
  transcript?: string;
  summary?: string;
  outcome?: string;
  key_topics?: string[];
  duration?: number;
  recording_url?: string;
}

interface VoiceCallButtonProps {
  onTranscript?: (role: "user" | "assistant", text: string) => void;
  onCallStart?: () => void;
  onCallEnd?: (callData?: CallEndData) => void;
  onOutboundCallStart?: (callId: string) => void;
  className?: string;
  size?: "default" | "sm" | "lg" | "icon";
  customerPhone?: string | null;
  customerName?: string | null;
  bookingPnr?: string | null;
  tenantId?: string;
}

export function VoiceCallButton({
  onTranscript,
  onCallStart,
  onCallEnd,
  onOutboundCallStart,
  className,
  size = "default",
  customerPhone,
  customerName,
  bookingPnr,
  tenantId,
}: VoiceCallButtonProps) {
  const [showOptionsDialog, setShowOptionsDialog] = React.useState(false);
  const [isCallingPhone, setIsCallingPhone] = React.useState(false);
  const [outboundCallId, setOutboundCallId] = React.useState<string | null>(null);
  const [outboundCallStatus, setOutboundCallStatus] = React.useState<string>("calling");
  const eventSourceRef = React.useRef<EventSource | null>(null);

  const handleMessage = React.useCallback(
    (message: VapiMessage) => {
      if (
        message.type === "transcript" &&
        message.transcriptType === "final" &&
        message.transcript &&
        message.role
      ) {
        onTranscript?.(message.role, message.transcript);
      }
    },
    [onTranscript]
  );

  const {
    start,
    stop,
    toggleMute,
    isCallActive,
    isMuted,
    isConnecting,
    isSpeaking,
    error,
  } = useVapi({
    onMessage: handleMessage,
    onCallStart,
    onCallEnd: () => onCallEnd?.(),
  });

  // Subscribe to call status updates via Server-Sent Events (SSE)
  // This is more efficient than polling and provides immediate updates
  React.useEffect(() => {
    if (!outboundCallId) {
      // Close SSE connection when no outbound call
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
        eventSourceRef.current = null;
      }
      return;
    }

    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    const sseUrl = `${apiUrl}/api/v1/vapi/calls/${outboundCallId}/events`;

    console.log("[VoiceCall] Connecting to SSE stream:", sseUrl);

    const eventSource = new EventSource(sseUrl);
    eventSourceRef.current = eventSource;

    eventSource.addEventListener("call_status", (event) => {
      try {
        const data = JSON.parse(event.data);
        console.log("[VoiceCall] SSE event received:", data);

        // Update status
        setOutboundCallStatus(data.status);

        // Check if call ended
        if (!data.is_active || data.event_type === "ended") {
          console.log("[VoiceCall] Call ended via SSE:", data);

          // Close SSE connection
          eventSource.close();
          eventSourceRef.current = null;

          // Clear outbound call state
          setOutboundCallId(null);
          setOutboundCallStatus("calling");

          // Notify parent with call data including AI-generated summary
          onCallEnd?.({
            transcript: typeof data.transcript === "string"
              ? data.transcript
              : JSON.stringify(data.transcript),
            summary: data.summary,
            outcome: data.outcome,
            key_topics: data.key_topics,
            duration: data.duration_seconds,
            recording_url: data.recording_url,
          });
        }
      } catch (error) {
        console.error("[VoiceCall] Error parsing SSE event:", error);
      }
    });

    eventSource.onerror = (error) => {
      console.error("[VoiceCall] SSE error:", error);

      // If connection closed, fall back to polling the status once
      if (eventSource.readyState === EventSource.CLOSED) {
        console.log("[VoiceCall] SSE connection closed, checking call status...");

        // Check call status one more time via API
        voiceApi.getCallStatus(outboundCallId).then((status) => {
          if (!status.is_active) {
            console.log("[VoiceCall] Call already ended:", status);
            setOutboundCallId(null);
            setOutboundCallStatus("calling");
            onCallEnd?.({
              transcript: typeof status.transcript === "string"
                ? status.transcript
                : JSON.stringify(status.transcript),
              summary: status.summary,
              outcome: status.outcome,
              key_topics: status.key_topics,
              duration: status.duration_seconds,
              recording_url: status.recording_url,
            });
          }
        }).catch((err) => {
          console.error("[VoiceCall] Failed to check call status:", err);
          // Assume call ended if we can't check
          setOutboundCallId(null);
          setOutboundCallStatus("calling");
          onCallEnd?.();
        });
      }
    };

    return () => {
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
        eventSourceRef.current = null;
      }
    };
  }, [outboundCallId, onCallEnd]);

  // Handle browser call selection
  const handleSelectBrowser = React.useCallback(() => {
    start();
  }, [start]);

  // Handle phone call selection
  const handleSelectPhone = React.useCallback(async () => {
    if (!customerPhone) return;

    setIsCallingPhone(true);
    try {
      const result = await voiceApi.initiateOutboundCall({
        phone_number: customerPhone,
        reason: "proactive_support",
        context: {
          customer_name: customerName || undefined,
          booking_pnr: bookingPnr || undefined,
          airline: "SkyWay Airlines",
        },
        tenant_id: tenantId,
      });

      setOutboundCallId(result.call_id);
      onOutboundCallStart?.(result.call_id);
      onCallStart?.();
    } catch (error) {
      console.error("Failed to initiate outbound call:", error);
      alert("Failed to initiate call. Please try again.");
    } finally {
      setIsCallingPhone(false);
    }
  }, [customerPhone, customerName, bookingPnr, tenantId, onOutboundCallStart, onCallStart]);

  // Handle button click - show options dialog
  const handleClick = React.useCallback(async () => {
    if (isCallActive) {
      stop();
    } else if (outboundCallId) {
      // End outbound call
      try {
        await voiceApi.endCall(outboundCallId);
      } catch (error) {
        console.error("Error ending call (may already be ended):", error);
      }
      // Always clear state, whether end succeeded or call was already ended
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
        eventSourceRef.current = null;
      }
      setOutboundCallId(null);
      setOutboundCallStatus("calling");
      onCallEnd?.();
    } else {
      setShowOptionsDialog(true);
    }
  }, [isCallActive, outboundCallId, stop, onCallEnd]);

  // Show error tooltip if there's an error
  if (error) {
    return (
      <>
        <TooltipProvider>
          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                variant="outline"
                size={size}
                className={cn("text-destructive", className)}
                onClick={() => setShowOptionsDialog(true)}
              >
                <Phone className="h-4 w-4" />
                {size !== "icon" && <span className="ml-2">Retry Call</span>}
              </Button>
            </TooltipTrigger>
            <TooltipContent>
              <p>Error: {error.message}</p>
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>
        <VoiceCallOptionsDialog
          open={showOptionsDialog}
          onOpenChange={setShowOptionsDialog}
          onSelectBrowser={handleSelectBrowser}
          onSelectPhone={handleSelectPhone}
          customerPhone={customerPhone}
          customerName={customerName}
          isCallingPhone={isCallingPhone}
        />
      </>
    );
  }

  // Connecting state (browser call)
  if (isConnecting) {
    return (
      <Button
        variant="outline"
        size={size}
        className={className}
        disabled
      >
        <Loader2 className="h-4 w-4 animate-spin" />
        {size !== "icon" && <span className="ml-2">Connecting...</span>}
      </Button>
    );
  }

  // Outbound call in progress
  if (outboundCallId) {
    // Determine status message
    const statusMessages: Record<string, string> = {
      calling: `Calling ${customerName || "customer"}...`,
      ringing: `Ringing ${customerName || "customer"}...`,
      "in-progress": `In call with ${customerName || "customer"}`,
      active: `In call with ${customerName || "customer"}`,
      queued: "Call queued...",
    };
    const statusMessage = statusMessages[outboundCallStatus] || `Call ${outboundCallStatus}`;

    return (
      <div className={cn("flex items-center gap-2", className)}>
        <Button
          variant="destructive"
          size={size}
          onClick={handleClick}
        >
          <PhoneOff className="h-4 w-4" />
          {size !== "icon" && <span className="ml-2">End Call</span>}
        </Button>
        <span className="text-xs text-muted-foreground animate-pulse">
          {statusMessage}
        </span>
      </div>
    );
  }

  // Browser call active state
  if (isCallActive) {
    return (
      <div className={cn("flex items-center gap-2", className)}>
        {/* Mute button */}
        <TooltipProvider>
          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                variant="outline"
                size="icon"
                onClick={toggleMute}
                className={isMuted ? "text-destructive" : ""}
              >
                {isMuted ? (
                  <MicOff className="h-4 w-4" />
                ) : (
                  <Mic className={cn("h-4 w-4", isSpeaking && "text-green-500")} />
                )}
              </Button>
            </TooltipTrigger>
            <TooltipContent>
              <p>{isMuted ? "Unmute" : "Mute"}</p>
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>

        {/* End call button */}
        <Button
          variant="destructive"
          size={size}
          onClick={handleClick}
        >
          <PhoneOff className="h-4 w-4" />
          {size !== "icon" && <span className="ml-2">End Call</span>}
        </Button>

        {/* Speaking indicator */}
        {isSpeaking && (
          <span className="text-xs text-muted-foreground animate-pulse">
            Agent speaking...
          </span>
        )}
      </div>
    );
  }

  // Default state - start call button
  return (
    <>
      <TooltipProvider>
        <Tooltip>
          <TooltipTrigger asChild>
            <Button
              variant="outline"
              size={size}
              className={cn("text-green-600 hover:text-green-700 hover:bg-green-50", className)}
              onClick={handleClick}
            >
              <Phone className="h-4 w-4" />
              {size !== "icon" && <span className="ml-2">Voice Call</span>}
            </Button>
          </TooltipTrigger>
          <TooltipContent>
            <p>Start a voice call with AI agent</p>
          </TooltipContent>
        </Tooltip>
      </TooltipProvider>
      <VoiceCallOptionsDialog
        open={showOptionsDialog}
        onOpenChange={setShowOptionsDialog}
        onSelectBrowser={handleSelectBrowser}
        onSelectPhone={handleSelectPhone}
        customerPhone={customerPhone}
        customerName={customerName}
        isCallingPhone={isCallingPhone}
      />
    </>
  );
}
