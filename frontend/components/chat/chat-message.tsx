"use client";

import * as React from "react";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Bot, User, AlertCircle } from "lucide-react";

export interface ChatMessageProps {
  role: "customer" | "agent" | "system";
  content: string;
  agentType?: string;
  timestamp?: string;
  toolCalls?: Array<{
    tool: string;
    arguments: Record<string, unknown>;
    result: Record<string, unknown>;
  }>;
  isLoading?: boolean;
}

const agentTypeLabels: Record<string, string> = {
  main_support: "Support Agent",
  complaints: "Complaints Specialist",
  vip_concierge: "VIP Concierge",
};

const agentTypeVariants: Record<string, "default" | "secondary" | "warning"> = {
  main_support: "default",
  complaints: "warning",
  vip_concierge: "secondary",
};

export function ChatMessage({
  role,
  content,
  agentType,
  timestamp,
  toolCalls,
  isLoading,
}: ChatMessageProps) {
  const isCustomer = role === "customer";
  const isSystem = role === "system";

  if (isSystem) {
    return (
      <div className="flex justify-center my-2">
        <div className="flex items-center gap-2 text-xs text-muted-foreground bg-muted/50 px-3 py-1.5 rounded-full">
          <AlertCircle className="h-3 w-3" />
          {content}
        </div>
      </div>
    );
  }

  return (
    <div
      className={cn(
        "flex gap-3 mb-4",
        isCustomer ? "flex-row-reverse" : "flex-row"
      )}
    >
      <Avatar className="h-8 w-8 shrink-0">
        <AvatarFallback
          className={cn(
            isCustomer
              ? "bg-primary text-primary-foreground"
              : "bg-secondary text-secondary-foreground"
          )}
        >
          {isCustomer ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
        </AvatarFallback>
      </Avatar>

      <div
        className={cn(
          "flex flex-col max-w-[75%]",
          isCustomer ? "items-end" : "items-start"
        )}
      >
        {agentType && !isCustomer && (
          <Badge
            variant={agentTypeVariants[agentType] || "default"}
            className="mb-1 text-xs"
          >
            {agentTypeLabels[agentType] || agentType}
          </Badge>
        )}

        <div
          className={cn(
            "rounded-lg px-4 py-2",
            isCustomer
              ? "bg-primary text-primary-foreground"
              : "bg-muted text-foreground",
            isLoading && "animate-pulse"
          )}
        >
          {isLoading ? (
            <div className="flex gap-1">
              <span className="h-2 w-2 bg-current rounded-full animate-bounce" />
              <span className="h-2 w-2 bg-current rounded-full animate-bounce [animation-delay:0.2s]" />
              <span className="h-2 w-2 bg-current rounded-full animate-bounce [animation-delay:0.4s]" />
            </div>
          ) : (
            <p className="text-sm whitespace-pre-wrap">{content}</p>
          )}
        </div>

        {toolCalls && toolCalls.length > 0 && (
          <div className="mt-2 space-y-1">
            {toolCalls.map((call, index) => (
              <div
                key={index}
                className="text-xs text-muted-foreground bg-muted/30 px-2 py-1 rounded"
              >
                Used: {call.tool}
              </div>
            ))}
          </div>
        )}

        {timestamp && (
          <span className="text-xs text-muted-foreground mt-1">
            {new Date(timestamp).toLocaleTimeString()}
          </span>
        )}
      </div>
    </div>
  );
}
