"use client";

import * as React from "react";
import { ScrollArea } from "@/components/ui/scroll-area";
import { ChatMessage, ChatMessageProps } from "./chat-message";
import { ChatInput } from "./chat-input";
import { VoiceCallButton } from "./voice-call-button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { MessageSquare, Activity, Phone, Clock, FileText, ChevronDown, ChevronUp } from "lucide-react";
import { Button } from "@/components/ui/button";

// Call summary data from ended calls
interface CallSummaryData {
  transcript?: string;
  summary?: string;
  outcome?: string;
  key_topics?: string[];
  duration?: number;
  recording_url?: string;
  timestamp: Date;
}

interface ChatContainerProps {
  messages: ChatMessageProps[];
  onSendMessage: (message: string) => void;
  isLoading?: boolean;
  currentAgent?: string;
  frustrationLevel?: number;
  conversationId?: string;
  onVoiceTranscript?: (role: "user" | "assistant", text: string) => void;
  // Customer info for voice calls
  customerPhone?: string | null;
  customerName?: string | null;
  bookingPnr?: string | null;
  tenantId?: string;
  onOutboundCallStart?: (callId: string) => void;
  onOutboundCallEnd?: () => void;
}

const agentLabels: Record<string, string> = {
  main_support: "Support Agent",
  complaints: "Complaints Specialist",
  vip_concierge: "VIP Concierge",
};

export function ChatContainer({
  messages,
  onSendMessage,
  isLoading = false,
  currentAgent,
  frustrationLevel = 0,
  conversationId,
  onVoiceTranscript,
  customerPhone,
  customerName,
  bookingPnr,
  tenantId,
  onOutboundCallStart,
  onOutboundCallEnd,
}: ChatContainerProps) {
  const scrollRef = React.useRef<HTMLDivElement>(null);
  const [isVoiceCallActive, setIsVoiceCallActive] = React.useState(false);
  const [callSummaries, setCallSummaries] = React.useState<CallSummaryData[]>([]);
  const [expandedTranscripts, setExpandedTranscripts] = React.useState<Set<number>>(new Set());

  React.useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, callSummaries]);

  const handleVoiceCallStart = React.useCallback(() => {
    setIsVoiceCallActive(true);
  }, []);

  const handleVoiceCallEnd = React.useCallback((callData?: {
    transcript?: string;
    summary?: string;
    outcome?: string;
    key_topics?: string[];
    duration?: number;
    recording_url?: string;
  }) => {
    setIsVoiceCallActive(false);

    // Notify parent that call ended (clears activeCallId in conversations page)
    onOutboundCallEnd?.();

    // Store call summary if we have data
    if (callData && (callData.transcript || callData.summary)) {
      setCallSummaries(prev => [...prev, {
        ...callData,
        timestamp: new Date(),
      }]);
    }
  }, [onOutboundCallEnd]);

  const toggleTranscript = React.useCallback((index: number) => {
    setExpandedTranscripts(prev => {
      const newSet = new Set(prev);
      if (newSet.has(index)) {
        newSet.delete(index);
      } else {
        newSet.add(index);
      }
      return newSet;
    });
  }, []);

  const formatDuration = (seconds?: number) => {
    if (!seconds) return "Unknown";
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, "0")}`;
  };

  const getOutcomeColor = (outcome?: string) => {
    switch (outcome) {
      case "resolved": return "bg-green-100 text-green-800";
      case "escalated": return "bg-orange-100 text-orange-800";
      case "callback_needed": return "bg-yellow-100 text-yellow-800";
      case "complaint_filed": return "bg-red-100 text-red-800";
      default: return "bg-gray-100 text-gray-800";
    }
  };

  return (
    <Card className="flex flex-col h-[600px]">
      <CardHeader className="border-b py-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <MessageSquare className="h-5 w-5" />
            <CardTitle className="text-lg">
              {conversationId ? `Conversation` : "New Conversation"}
            </CardTitle>
            {isVoiceCallActive && (
              <Badge variant="default" className="bg-green-500 animate-pulse">
                Voice Call Active
              </Badge>
            )}
          </div>
          <div className="flex items-center gap-3">
            {/* Voice Call Button */}
            <VoiceCallButton
              size="sm"
              onTranscript={onVoiceTranscript}
              onCallStart={handleVoiceCallStart}
              onCallEnd={handleVoiceCallEnd}
              onOutboundCallStart={onOutboundCallStart}
              customerPhone={customerPhone}
              customerName={customerName}
              bookingPnr={bookingPnr}
              tenantId={tenantId}
            />

            {currentAgent && (
              <Badge variant="outline">
                {agentLabels[currentAgent] || currentAgent}
              </Badge>
            )}
            {frustrationLevel > 0 && (
              <Badge
                variant={
                  frustrationLevel >= 0.7
                    ? "destructive"
                    : frustrationLevel >= 0.4
                    ? "warning"
                    : "secondary"
                }
                className="flex items-center gap-1"
              >
                <Activity className="h-3 w-3" />
                {Math.round(frustrationLevel * 100)}%
              </Badge>
            )}
          </div>
        </div>
      </CardHeader>

      <CardContent className="flex-1 p-0 overflow-hidden">
        <ScrollArea className="h-full p-4" ref={scrollRef}>
          {messages.length === 0 && callSummaries.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-full text-muted-foreground">
              <MessageSquare className="h-12 w-12 mb-4 opacity-50" />
              <p className="text-sm">Start a conversation</p>
              <p className="text-xs mt-1">
                Type a message below to begin chatting with our AI agents
              </p>
            </div>
          ) : (
            <>
              {messages.map((message, index) => (
                <ChatMessage key={index} {...message} />
              ))}

              {/* Call Summary Cards */}
              {callSummaries.map((call, index) => (
                <div
                  key={`call-${index}`}
                  className="my-4 p-4 rounded-lg border bg-slate-50 dark:bg-slate-900"
                >
                  <div className="flex items-center gap-2 mb-3">
                    <Phone className="h-4 w-4 text-green-600" />
                    <span className="font-medium">Voice Call Completed</span>
                    <span className="text-xs text-muted-foreground ml-auto">
                      {call.timestamp.toLocaleTimeString()}
                    </span>
                  </div>

                  {/* Duration & Outcome */}
                  <div className="flex items-center gap-4 mb-3 text-sm">
                    <div className="flex items-center gap-1">
                      <Clock className="h-3 w-3" />
                      <span>{formatDuration(call.duration)}</span>
                    </div>
                    {call.outcome && (
                      <Badge className={getOutcomeColor(call.outcome)}>
                        {call.outcome.replace(/_/g, " ")}
                      </Badge>
                    )}
                  </div>

                  {/* Summary */}
                  {call.summary && (
                    <div className="mb-3">
                      <p className="text-sm font-medium mb-1">Summary</p>
                      <p className="text-sm text-muted-foreground">{call.summary}</p>
                    </div>
                  )}

                  {/* Key Topics */}
                  {call.key_topics && call.key_topics.length > 0 && (
                    <div className="mb-3">
                      <p className="text-sm font-medium mb-1">Topics</p>
                      <div className="flex flex-wrap gap-1">
                        {call.key_topics.map((topic, i) => (
                          <Badge key={i} variant="secondary" className="text-xs">
                            {topic}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Transcript Toggle */}
                  {call.transcript && (
                    <div>
                      <Button
                        variant="ghost"
                        size="sm"
                        className="p-0 h-auto text-sm"
                        onClick={() => toggleTranscript(index)}
                      >
                        <FileText className="h-3 w-3 mr-1" />
                        {expandedTranscripts.has(index) ? (
                          <>Hide Transcript <ChevronUp className="h-3 w-3 ml-1" /></>
                        ) : (
                          <>View Transcript <ChevronDown className="h-3 w-3 ml-1" /></>
                        )}
                      </Button>

                      {expandedTranscripts.has(index) && (
                        <div className="mt-2 p-3 bg-white dark:bg-slate-800 rounded border text-xs max-h-48 overflow-y-auto whitespace-pre-wrap">
                          {call.transcript}
                        </div>
                      )}
                    </div>
                  )}

                  {/* Recording Link */}
                  {call.recording_url && (
                    <div className="mt-2">
                      <a
                        href={call.recording_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-xs text-blue-600 hover:underline"
                      >
                        🎧 Listen to Recording
                      </a>
                    </div>
                  )}
                </div>
              ))}

              {isLoading && (
                <ChatMessage role="agent" content="" isLoading agentType={currentAgent} />
              )}
            </>
          )}
        </ScrollArea>
      </CardContent>

      <ChatInput
        onSend={onSendMessage}
        disabled={isLoading}
        placeholder={isLoading ? "Waiting for response..." : "Type your message..."}
      />
    </Card>
  );
}
