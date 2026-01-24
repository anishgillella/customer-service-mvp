"use client";

import * as React from "react";
import { ScrollArea } from "@/components/ui/scroll-area";
import { ChatMessage, ChatMessageProps } from "./chat-message";
import { ChatInput } from "./chat-input";
import { VoiceCallButton } from "./voice-call-button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { MessageSquare, Activity } from "lucide-react";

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
}: ChatContainerProps) {
  const scrollRef = React.useRef<HTMLDivElement>(null);
  const [isVoiceCallActive, setIsVoiceCallActive] = React.useState(false);

  React.useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const handleVoiceCallStart = React.useCallback(() => {
    setIsVoiceCallActive(true);
  }, []);

  const handleVoiceCallEnd = React.useCallback(() => {
    setIsVoiceCallActive(false);
  }, []);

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
          {messages.length === 0 ? (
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
