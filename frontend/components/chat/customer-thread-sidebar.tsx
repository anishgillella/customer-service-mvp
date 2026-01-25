"use client";

import * as React from "react";
import { Search, Plus, MoreHorizontal, Phone, Mail, MessageSquare, ChevronRight, Crown } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Badge } from "@/components/ui/badge";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";
import { CustomerThreadItem } from "@/lib/api";

interface CustomerThreadSidebarProps {
  threads: CustomerThreadItem[];
  selectedCustomerId: string | null;
  onSelectCustomer: (customerId: string) => void;
  onNewConversation: () => void;
  onDeleteThread: (customerId: string) => void;
  onRefresh: () => void;
  isLoading?: boolean;
}

// Generate consistent colors based on name
function getAvatarColor(name: string): string {
  const colors = [
    "bg-gradient-to-br from-violet-500 to-purple-600",
    "bg-gradient-to-br from-blue-500 to-cyan-600",
    "bg-gradient-to-br from-emerald-500 to-teal-600",
    "bg-gradient-to-br from-orange-500 to-amber-600",
    "bg-gradient-to-br from-pink-500 to-rose-600",
    "bg-gradient-to-br from-indigo-500 to-blue-600",
  ];
  const index = name.split("").reduce((acc, char) => acc + char.charCodeAt(0), 0);
  return colors[index % colors.length];
}

function getInitials(name: string): string {
  if (!name) return "?";
  const parts = name.trim().split(" ");
  if (parts.length >= 2) {
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }
  return name.slice(0, 2).toUpperCase();
}

function formatRelativeTime(dateString: string | null): string {
  if (!dateString) return "—";
  const date = new Date(dateString);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMs / 3600000);
  const diffDays = Math.floor(diffMs / 86400000);

  if (diffMins < 1) return "now";
  if (diffMins < 60) return `${diffMins}m`;
  if (diffHours < 24) return `${diffHours}h`;
  if (diffDays < 7) return `${diffDays}d`;
  return date.toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

function getChannelIcon(channel?: string) {
  switch (channel) {
    case "voice":
      return <Phone className="h-3 w-3" />;
    case "email":
      return <Mail className="h-3 w-3" />;
    default:
      return <MessageSquare className="h-3 w-3" />;
  }
}

function getChannelCounts(conversations: CustomerThreadItem["conversations"]) {
  const counts = { chat: 0, voice: 0, email: 0 };
  for (const conv of conversations) {
    if (conv.channel === "voice") counts.voice++;
    else if (conv.channel === "email") counts.email++;
    else counts.chat++;
  }
  return counts;
}

export function CustomerThreadSidebar({
  threads,
  selectedCustomerId,
  onSelectCustomer,
  onNewConversation,
  onDeleteThread,
  onRefresh,
  isLoading = false,
}: CustomerThreadSidebarProps) {
  const [searchQuery, setSearchQuery] = React.useState("");

  const filteredThreads = React.useMemo(() => {
    if (!searchQuery.trim()) return threads;
    const query = searchQuery.toLowerCase();
    return threads.filter(
      (thread) =>
        thread.customer_name?.toLowerCase().includes(query) ||
        thread.customer_email?.toLowerCase().includes(query) ||
        thread.customer_phone?.toLowerCase().includes(query)
    );
  }, [threads, searchQuery]);

  return (
    <div className="w-80 flex flex-col bg-slate-50 dark:bg-slate-900/50 border-r border-slate-200 dark:border-slate-800">
      {/* Header */}
      <div className="p-4 border-b border-slate-200 dark:border-slate-800">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">
            Customers
          </h2>
          <Button
            size="sm"
            onClick={onNewConversation}
            className="h-8 bg-indigo-600 hover:bg-indigo-700 text-white"
          >
            <Plus className="h-4 w-4 mr-1" />
            New
          </Button>
        </div>

        {/* Search */}
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
          <Input
            placeholder="Search customers..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="pl-9 h-9 bg-white dark:bg-slate-800 border-slate-200 dark:border-slate-700"
          />
        </div>
      </div>

      {/* Customer Thread List */}
      <ScrollArea className="flex-1">
        <div className="p-2">
          {isLoading && threads.length === 0 ? (
            <div className="flex items-center justify-center py-12">
              <div className="animate-spin h-6 w-6 border-2 border-indigo-600 border-t-transparent rounded-full" />
            </div>
          ) : filteredThreads.length === 0 ? (
            <div className="text-center py-12 px-4">
              <div className="w-12 h-12 rounded-full bg-slate-100 dark:bg-slate-800 flex items-center justify-center mx-auto mb-3">
                <MessageSquare className="h-6 w-6 text-slate-400" />
              </div>
              <p className="text-sm font-medium text-slate-600 dark:text-slate-400">
                {searchQuery ? "No results found" : "No customers yet"}
              </p>
              <p className="text-xs text-slate-500 dark:text-slate-500 mt-1">
                {searchQuery
                  ? "Try a different search term"
                  : "Start a new conversation to get started"}
              </p>
            </div>
          ) : (
            <div className="space-y-1">
              {filteredThreads.map((thread) => {
                const isSelected = selectedCustomerId === thread.customer_id;
                const customerName = thread.customer_name || "Anonymous";
                const channelCounts = getChannelCounts(thread.conversations);
                const hasActiveConversation = thread.conversations.some(
                  (c) => c.status === "active"
                );

                return (
                  <div
                    key={thread.customer_id}
                    className={cn(
                      "group relative flex items-start gap-3 p-3 rounded-xl cursor-pointer transition-all duration-200",
                      isSelected
                        ? "bg-indigo-50 dark:bg-indigo-950/50"
                        : "hover:bg-slate-100 dark:hover:bg-slate-800/50"
                    )}
                    onClick={() => onSelectCustomer(thread.customer_id)}
                  >
                    {/* Avatar */}
                    <div
                      className={cn(
                        "w-10 h-10 rounded-full flex items-center justify-center text-white text-sm font-medium shrink-0 relative",
                        getAvatarColor(customerName)
                      )}
                    >
                      {getInitials(customerName)}
                      {thread.is_vip && (
                        <div className="absolute -top-1 -right-1 w-4 h-4 bg-amber-400 rounded-full flex items-center justify-center">
                          <Crown className="h-2.5 w-2.5 text-amber-900" />
                        </div>
                      )}
                    </div>

                    {/* Content */}
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between gap-2">
                        <span
                          className={cn(
                            "font-medium text-sm truncate",
                            isSelected
                              ? "text-indigo-900 dark:text-indigo-100"
                              : "text-slate-900 dark:text-slate-100"
                          )}
                        >
                          {customerName}
                        </span>
                        <span className="text-xs text-slate-500 dark:text-slate-400 shrink-0">
                          {formatRelativeTime(thread.last_interaction)}
                        </span>
                      </div>

                      {/* Contact info */}
                      {(thread.customer_email || thread.customer_phone) && (
                        <p className="text-xs text-slate-500 dark:text-slate-400 truncate mt-0.5">
                          {thread.customer_email || thread.customer_phone}
                        </p>
                      )}

                      {/* Channel indicators and stats */}
                      <div className="flex items-center gap-2 mt-1.5 flex-wrap">
                        {/* Channel badges */}
                        <div className="flex items-center gap-1">
                          {channelCounts.chat > 0 && (
                            <span className="flex items-center gap-0.5 text-slate-400" title={`${channelCounts.chat} chat conversation${channelCounts.chat > 1 ? 's' : ''}`}>
                              <MessageSquare className="h-3 w-3" />
                              <span className="text-xs">{channelCounts.chat}</span>
                            </span>
                          )}
                          {channelCounts.voice > 0 && (
                            <span className="flex items-center gap-0.5 text-slate-400 ml-1" title={`${channelCounts.voice} voice call${channelCounts.voice > 1 ? 's' : ''}`}>
                              <Phone className="h-3 w-3" />
                              <span className="text-xs">{channelCounts.voice}</span>
                            </span>
                          )}
                          {channelCounts.email > 0 && (
                            <span className="flex items-center gap-0.5 text-slate-400 ml-1" title={`${channelCounts.email} email conversation${channelCounts.email > 1 ? 's' : ''}`}>
                              <Mail className="h-3 w-3" />
                              <span className="text-xs">{channelCounts.email}</span>
                            </span>
                          )}
                        </div>

                        {/* Divider */}
                        <span className="text-slate-300 dark:text-slate-600">|</span>

                        {/* Status Dot */}
                        <span
                          className={cn(
                            "w-2 h-2 rounded-full",
                            hasActiveConversation
                              ? "bg-emerald-500"
                              : "bg-slate-300 dark:bg-slate-600"
                          )}
                        />

                        {/* Total message count */}
                        <span className="text-xs text-slate-400">
                          {thread.total_message_count} messages
                        </span>
                      </div>

                      {/* Loyalty tier badge */}
                      {thread.loyalty_tier && (
                        <Badge
                          variant="secondary"
                          className={cn(
                            "mt-1.5 text-[10px] h-5",
                            thread.is_vip
                              ? "bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400"
                              : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
                          )}
                        >
                          {thread.loyalty_tier}
                        </Badge>
                      )}
                    </div>

                    {/* Action Menu */}
                    <DropdownMenu>
                      <DropdownMenuTrigger asChild>
                        <Button
                          variant="ghost"
                          size="icon"
                          className={cn(
                            "h-7 w-7 shrink-0 opacity-0 group-hover:opacity-100 transition-opacity",
                            isSelected && "opacity-100"
                          )}
                          onClick={(e) => e.stopPropagation()}
                        >
                          <MoreHorizontal className="h-4 w-4" />
                        </Button>
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        <DropdownMenuItem
                          className="text-red-600 dark:text-red-400"
                          onClick={(e) => {
                            e.stopPropagation();
                            onDeleteThread(thread.customer_id);
                          }}
                        >
                          Delete all conversations
                        </DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>

                    {/* Arrow indicator */}
                    <ChevronRight
                      className={cn(
                        "h-4 w-4 text-slate-400 shrink-0 transition-transform",
                        isSelected && "text-indigo-600 translate-x-0.5"
                      )}
                    />

                    {/* Selected Indicator */}
                    {isSelected && (
                      <div className="absolute left-0 top-1/2 -translate-y-1/2 w-1 h-8 bg-indigo-600 rounded-r-full" />
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </ScrollArea>
    </div>
  );
}
