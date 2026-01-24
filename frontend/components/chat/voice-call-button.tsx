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

interface VoiceCallButtonProps {
  onTranscript?: (role: "user" | "assistant", text: string) => void;
  onCallStart?: () => void;
  onCallEnd?: () => void;
  className?: string;
  size?: "default" | "sm" | "lg" | "icon";
}

export function VoiceCallButton({
  onTranscript,
  onCallStart,
  onCallEnd,
  className,
  size = "default",
}: VoiceCallButtonProps) {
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
    onCallEnd,
  });

  const handleClick = React.useCallback(() => {
    if (isCallActive) {
      stop();
    } else {
      start();
    }
  }, [isCallActive, start, stop]);

  // Show error tooltip if there's an error
  if (error) {
    return (
      <TooltipProvider>
        <Tooltip>
          <TooltipTrigger asChild>
            <Button
              variant="outline"
              size={size}
              className={cn("text-destructive", className)}
              onClick={() => start()}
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
    );
  }

  // Connecting state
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

  // Call active state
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
  );
}
