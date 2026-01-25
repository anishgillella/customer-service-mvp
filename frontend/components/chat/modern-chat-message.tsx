"use client";

import * as React from "react";
import { cn } from "@/lib/utils";
import { Bot, User, Wrench, AlertTriangle, ArrowRight, Sparkles } from "lucide-react";

export interface ModernChatMessageProps {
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
  customerName?: string;
}

const agentConfig: Record<string, { label: string; color: string; icon: React.ReactNode }> = {
  main_support: {
    label: "Support Agent",
    color: "from-blue-500 to-indigo-600",
    icon: <Bot className="h-4 w-4" />,
  },
  complaints: {
    label: "Complaints Specialist",
    color: "from-amber-500 to-orange-600",
    icon: <AlertTriangle className="h-4 w-4" />,
  },
  vip_concierge: {
    label: "VIP Concierge",
    color: "from-violet-500 to-purple-600",
    icon: <Sparkles className="h-4 w-4" />,
  },
};

function formatTime(timestamp: string): string {
  return new Date(timestamp).toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  });
}

export function ModernChatMessage({
  role,
  content,
  agentType,
  timestamp,
  toolCalls,
  isLoading,
  customerName,
}: ModernChatMessageProps) {
  const isCustomer = role === "customer";
  const isSystem = role === "system";
  const agent = agentType ? agentConfig[agentType] : agentConfig.main_support;

  // System message (handoff, escalation, etc.)
  if (isSystem) {
    const isHandoff = content.toLowerCase().includes("transferred") || content.toLowerCase().includes("handoff");
    const isEscalation = content.toLowerCase().includes("escalated");
    const isCall = content.toLowerCase().includes("call");

    return (
      <div className="flex justify-center my-6">
        <div
          className={cn(
            "flex items-center gap-2 text-xs px-4 py-2 rounded-full",
            isEscalation
              ? "bg-red-50 text-red-700 dark:bg-red-950/50 dark:text-red-300"
              : isHandoff
              ? "bg-amber-50 text-amber-700 dark:bg-amber-950/50 dark:text-amber-300"
              : isCall
              ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300"
              : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
          )}
        >
          {isHandoff && <ArrowRight className="h-3 w-3" />}
          {content}
        </div>
      </div>
    );
  }

  // Customer message
  if (isCustomer) {
    return (
      <div className="flex justify-end mb-4 group">
        <div className="flex items-end gap-3 max-w-[75%]">
          <div className="flex flex-col items-end">
            {/* Message Bubble */}
            <div className="bg-indigo-600 text-white rounded-2xl rounded-br-md px-4 py-3 shadow-sm">
              <p className="text-sm leading-relaxed">{content}</p>
            </div>

            {/* Timestamp */}
            {timestamp && (
              <span className="text-xs text-slate-400 mt-1.5 opacity-0 group-hover:opacity-100 transition-opacity">
                {formatTime(timestamp)}
              </span>
            )}
          </div>

          {/* Avatar */}
          <div className="w-8 h-8 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-white shrink-0 shadow-sm">
            <User className="h-4 w-4" />
          </div>
        </div>
      </div>
    );
  }

  // Agent message
  return (
    <div className="flex justify-start mb-4 group">
      <div className="flex items-end gap-3 max-w-[75%]">
        {/* Avatar */}
        <div
          className={cn(
            "w-8 h-8 rounded-full flex items-center justify-center text-white shrink-0 shadow-sm bg-gradient-to-br",
            agent.color
          )}
        >
          {agent.icon}
        </div>

        <div className="flex flex-col items-start">
          {/* Agent Label */}
          {agentType && (
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400 mb-1 ml-1">
              {agent.label}
            </span>
          )}

          {/* Message Bubble */}
          <div
            className={cn(
              "bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-2xl rounded-bl-md px-4 py-3 shadow-sm",
              isLoading && "min-w-[60px]"
            )}
          >
            {isLoading ? (
              <div className="flex items-center gap-1.5 py-1">
                <span className="w-2 h-2 bg-slate-400 rounded-full animate-bounce" />
                <span className="w-2 h-2 bg-slate-400 rounded-full animate-bounce [animation-delay:150ms]" />
                <span className="w-2 h-2 bg-slate-400 rounded-full animate-bounce [animation-delay:300ms]" />
              </div>
            ) : (
              <p className="text-sm text-slate-800 dark:text-slate-200 leading-relaxed whitespace-pre-wrap">
                {content}
              </p>
            )}
          </div>

          {/* Tool Calls */}
          {toolCalls && toolCalls.length > 0 && (
            <div className="flex flex-wrap gap-1.5 mt-2 ml-1">
              {toolCalls.map((call, index) => (
                <div
                  key={index}
                  className="flex items-center gap-1 text-xs text-slate-500 dark:text-slate-400 bg-slate-100 dark:bg-slate-800 px-2 py-1 rounded-md"
                >
                  <Wrench className="h-3 w-3" />
                  {call.tool.replace(/_/g, " ")}
                </div>
              ))}
            </div>
          )}

          {/* Timestamp */}
          {timestamp && !isLoading && (
            <span className="text-xs text-slate-400 mt-1.5 ml-1 opacity-0 group-hover:opacity-100 transition-opacity">
              {formatTime(timestamp)}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
