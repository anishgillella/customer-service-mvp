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
  const pollingIntervalRef = React.useRef<NodeJS.Timeout | null>(null);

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

  // Poll for outbound call status
  React.useEffect(() => {
    if (!outboundCallId) {
      // Clear polling when no outbound call
      if (pollingIntervalRef.current) {
        clearInterval(pollingIntervalRef.current);
        pollingIntervalRef.current = null;
      }
      return;
    }

    // Poll every 2 seconds
    const pollCallStatus = async () => {
      try {
        const status = await voiceApi.getCallStatus(outboundCallId);
        setOutboundCallStatus(status.status);

        // Check if call ended
        if (!status.is_active) {
          console.log("Outbound call ended:", status);

          // Clear polling
          if (pollingIntervalRef.current) {
            clearInterval(pollingIntervalRef.current);
            pollingIntervalRef.current = null;
          }

          // Clear outbound call state
          setOutboundCallId(null);
          setOutboundCallStatus("calling");

          // Notify parent with call data including AI-generated summary
          onCallEnd?.({
            transcript: typeof status.transcript === 'string' ? status.transcript : JSON.stringify(status.transcript),
            summary: status.summary,
            outcome: status.outcome,
            key_topics: status.key_topics,
            duration: status.duration_seconds,
            recording_url: status.recording_url,
          });
        }
      } catch (error) {
        console.error("Failed to poll call status:", error);
        // If polling fails repeatedly, assume call ended
        if (pollingIntervalRef.current) {
          clearInterval(pollingIntervalRef.current);
          pollingIntervalRef.current = null;
        }
        setOutboundCallId(null);
        setOutboundCallStatus("calling");
        onCallEnd?.();
      }
    };

    // Start polling immediately
    pollCallStatus();

    // Then poll every 2 seconds
    pollingIntervalRef.current = setInterval(pollCallStatus, 2000);

    return () => {
      if (pollingIntervalRef.current) {
        clearInterval(pollingIntervalRef.current);
        pollingIntervalRef.current = null;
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
      if (pollingIntervalRef.current) {
        clearInterval(pollingIntervalRef.current);
        pollingIntervalRef.current = null;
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
