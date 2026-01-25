"use client";

import * as React from "react";
import { Phone, PhoneOff, Mic, MicOff, Volume2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface VoiceCallBannerProps {
  isActive: boolean;
  customerName?: string | null;
  callStatus?: string;
  duration?: number;
  isMuted?: boolean;
  isSpeaking?: boolean;
  onEndCall: () => void;
  onToggleMute?: () => void;
}

function formatCallDuration(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
}

export function VoiceCallBanner({
  isActive,
  customerName,
  callStatus = "connecting",
  duration = 0,
  isMuted = false,
  isSpeaking = false,
  onEndCall,
  onToggleMute,
}: VoiceCallBannerProps) {
  const [elapsedTime, setElapsedTime] = React.useState(duration);

  // Update elapsed time every second when call is active
  React.useEffect(() => {
    if (!isActive) {
      setElapsedTime(0);
      return;
    }

    const startTime = Date.now() - duration * 1000;
    const interval = setInterval(() => {
      setElapsedTime(Math.floor((Date.now() - startTime) / 1000));
    }, 1000);

    return () => clearInterval(interval);
  }, [isActive, duration]);

  if (!isActive) return null;

  const statusText =
    callStatus === "in-progress" || callStatus === "active"
      ? `In call with ${customerName || "Customer"}`
      : callStatus === "ringing"
      ? `Calling ${customerName || "Customer"}...`
      : callStatus === "connecting"
      ? "Connecting..."
      : `Call ${callStatus}`;

  return (
    <div className="bg-gradient-to-r from-emerald-600 to-teal-600 text-white">
      <div className="flex items-center justify-between px-4 py-3">
        {/* Left: Call Info */}
        <div className="flex items-center gap-4">
          {/* Animated Phone Icon */}
          <div className="relative">
            <div className="w-10 h-10 rounded-full bg-white/20 flex items-center justify-center">
              <Phone className="h-5 w-5" />
            </div>
            {/* Pulse animation */}
            <div className="absolute inset-0 rounded-full bg-white/30 animate-ping" />
          </div>

          {/* Status & Duration */}
          <div>
            <p className="font-medium text-sm">{statusText}</p>
            <div className="flex items-center gap-2 text-sm text-white/80">
              <span>{formatCallDuration(elapsedTime)}</span>
              {isSpeaking && (
                <span className="flex items-center gap-1">
                  <Volume2 className="h-3 w-3 animate-pulse" />
                  Speaking
                </span>
              )}
            </div>
          </div>
        </div>

        {/* Center: Audio Waveform Visualization */}
        <div className="hidden md:flex items-center gap-1 h-8">
          {[...Array(12)].map((_, i) => (
            <div
              key={i}
              className={cn(
                "w-1 bg-white/60 rounded-full transition-all duration-150",
                isSpeaking ? "animate-pulse" : ""
              )}
              style={{
                height: isSpeaking
                  ? `${Math.random() * 24 + 8}px`
                  : "4px",
                animationDelay: `${i * 50}ms`,
              }}
            />
          ))}
        </div>

        {/* Right: Controls */}
        <div className="flex items-center gap-2">
          {/* Mute Button */}
          {onToggleMute && (
            <Button
              variant="ghost"
              size="icon"
              onClick={onToggleMute}
              className={cn(
                "h-10 w-10 rounded-full text-white hover:bg-white/20",
                isMuted && "bg-white/20"
              )}
            >
              {isMuted ? <MicOff className="h-5 w-5" /> : <Mic className="h-5 w-5" />}
            </Button>
          )}

          {/* End Call Button */}
          <Button
            variant="destructive"
            onClick={onEndCall}
            className="bg-red-500 hover:bg-red-600 text-white rounded-full px-6"
          >
            <PhoneOff className="h-4 w-4 mr-2" />
            End Call
          </Button>
        </div>
      </div>
    </div>
  );
}
