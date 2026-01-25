"use client";

import * as React from "react";
import {
  MessageSquare,
  Users,
  Clock,
  TrendingUp,
  Ticket,
  Bot,
  Phone,
  Mail,
  MessageCircle,
  RefreshCw,
  Star,
  AlertTriangle,
} from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth";
import {
  dashboardApi,
  DashboardStats,
  RecentConversationItem,
} from "@/lib/api";
import { cn } from "@/lib/utils";

const channelIcons: Record<string, React.ReactNode> = {
  voice: <Phone className="h-4 w-4" />,
  chat: <MessageSquare className="h-4 w-4" />,
  email: <Mail className="h-4 w-4" />,
  sms: <MessageCircle className="h-4 w-4" />,
};

const channelColors: Record<string, string> = {
  voice: "bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200",
  chat: "bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200",
  email: "bg-purple-100 text-purple-800 dark:bg-purple-900 dark:text-purple-200",
  sms: "bg-orange-100 text-orange-800 dark:bg-orange-900 dark:text-orange-200",
};

const statusColors: Record<string, string> = {
  active: "bg-green-100 text-green-700",
  waiting: "bg-yellow-100 text-yellow-700",
  resolved: "bg-gray-100 text-gray-700",
  escalated: "bg-red-100 text-red-700",
  abandoned: "bg-gray-100 text-gray-500",
};

function formatTimeAgo(dateStr: string): string {
  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMs / 3600000);
  const diffDays = Math.floor(diffMs / 86400000);

  if (diffMins < 1) return "Just now";
  if (diffMins < 60) return `${diffMins}m ago`;
  if (diffHours < 24) return `${diffHours}h ago`;
  if (diffDays < 7) return `${diffDays}d ago`;
  return date.toLocaleDateString();
}

export default function DashboardPage() {
  const { user, accessToken } = useAuth();

  const [stats, setStats] = React.useState<DashboardStats | null>(null);
  const [recentConversations, setRecentConversations] = React.useState<RecentConversationItem[]>([]);
  const [isLoading, setIsLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const loadData = React.useCallback(async () => {
    if (!accessToken) return;

    setIsLoading(true);
    setError(null);

    try {
      const [statsResult, conversationsResult] = await Promise.all([
        dashboardApi.getStats(accessToken),
        dashboardApi.getRecentConversations(accessToken, 5),
      ]);

      setStats(statsResult);
      setRecentConversations(conversationsResult.conversations);
    } catch (err) {
      console.error("Failed to load dashboard data:", err);
      setError("Failed to load dashboard data");
    } finally {
      setIsLoading(false);
    }
  }, [accessToken]);

  React.useEffect(() => {
    loadData();
  }, [loadData]);

  // Calculate total channel conversations
  const totalChannelConversations = stats
    ? stats.channel_breakdown.voice +
      stats.channel_breakdown.chat +
      stats.channel_breakdown.email +
      stats.channel_breakdown.sms
    : 0;

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Dashboard</h1>
          <p className="text-muted-foreground">
            Welcome back, {user?.name?.split(" ")[0] || "there"}! Here&apos;s
            what&apos;s happening.
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={loadData}
          disabled={isLoading}
        >
          <RefreshCw className={cn("h-4 w-4 mr-2", isLoading && "animate-spin")} />
          Refresh
        </Button>
      </div>

      {error && (
        <div className="bg-destructive/10 text-destructive px-4 py-3 rounded-lg flex items-center gap-2">
          <AlertTriangle className="h-4 w-4" />
          {error}
        </div>
      )}

      {/* Stats Grid */}
      {isLoading && !stats ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {[...Array(6)].map((_, i) => (
            <Card key={i}>
              <CardHeader className="pb-2">
                <div className="h-4 w-24 bg-muted rounded animate-pulse" />
              </CardHeader>
              <CardContent>
                <div className="h-8 w-16 bg-muted rounded animate-pulse mb-2" />
                <div className="h-3 w-20 bg-muted rounded animate-pulse" />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : stats ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {/* Active Conversations */}
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                Active Conversations
              </CardTitle>
              <MessageSquare className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{stats.active_conversations}</div>
              <p className="text-xs text-muted-foreground">
                {stats.total_conversations_today} today, {stats.total_conversations_week} this week
              </p>
            </CardContent>
          </Card>

          {/* AI Resolution Rate */}
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                AI Resolution Rate
              </CardTitle>
              <Bot className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{stats.ai_resolution_rate}%</div>
              <p className="text-xs text-muted-foreground">
                {stats.resolved_by_ai} AI / {stats.resolved_by_human} human of {stats.total_resolved} resolved
              </p>
            </CardContent>
          </Card>

          {/* Open Tickets */}
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                Open Tickets
              </CardTitle>
              <Ticket className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{stats.open_tickets}</div>
              <p className="text-xs text-muted-foreground">
                {stats.urgent_tickets > 0 ? (
                  <span className="text-red-600">{stats.urgent_tickets} urgent</span>
                ) : (
                  "No urgent tickets"
                )}
              </p>
            </CardContent>
          </Card>

          {/* Total Customers */}
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                Total Customers
              </CardTitle>
              <Users className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{stats.total_customers}</div>
              <p className="text-xs text-muted-foreground">
                {stats.new_customers_today > 0 ? (
                  <span className="text-green-600">+{stats.new_customers_today} today</span>
                ) : (
                  "No new customers today"
                )}
              </p>
            </CardContent>
          </Card>

          {/* Avg Satisfaction */}
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                Avg Satisfaction
              </CardTitle>
              <Star className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {stats.avg_satisfaction ? stats.avg_satisfaction.toFixed(1) : "N/A"}
                {stats.avg_satisfaction && <span className="text-lg text-muted-foreground">/5</span>}
              </div>
              <p className="text-xs text-muted-foreground">
                Based on {stats.satisfaction_count} ratings
              </p>
            </CardContent>
          </Card>

          {/* Avg Duration */}
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                Avg Conversation Duration
              </CardTitle>
              <Clock className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {stats.avg_conversation_duration_minutes
                  ? `${stats.avg_conversation_duration_minutes.toFixed(0)} min`
                  : "N/A"}
              </div>
              <p className="text-xs text-muted-foreground">
                {stats.avg_messages_per_conversation.toFixed(1)} messages per conversation
              </p>
            </CardContent>
          </Card>
        </div>
      ) : null}

      {/* Channel Distribution */}
      {stats && totalChannelConversations > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Channel Distribution</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              {[
                { key: "voice", label: "Voice", count: stats.channel_breakdown.voice, icon: Phone, color: "text-green-600" },
                { key: "chat", label: "Chat", count: stats.channel_breakdown.chat, icon: MessageSquare, color: "text-blue-600" },
                { key: "email", label: "Email", count: stats.channel_breakdown.email, icon: Mail, color: "text-purple-600" },
                { key: "sms", label: "SMS", count: stats.channel_breakdown.sms, icon: MessageCircle, color: "text-orange-600" },
              ].map((channel) => {
                const percentage = totalChannelConversations > 0
                  ? ((channel.count / totalChannelConversations) * 100).toFixed(0)
                  : 0;
                return (
                  <div key={channel.key} className="flex items-center gap-3 p-3 rounded-lg bg-muted/50">
                    <channel.icon className={cn("h-5 w-5", channel.color)} />
                    <div>
                      <p className="font-semibold">{channel.count}</p>
                      <p className="text-xs text-muted-foreground">
                        {channel.label} ({percentage}%)
                      </p>
                    </div>
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Recent Conversations */}
      <Card>
        <CardHeader>
          <CardTitle>Recent Conversations</CardTitle>
        </CardHeader>
        <CardContent>
          {isLoading && recentConversations.length === 0 ? (
            <div className="space-y-4">
              {[...Array(3)].map((_, i) => (
                <div key={i} className="h-16 bg-muted rounded animate-pulse" />
              ))}
            </div>
          ) : recentConversations.length === 0 ? (
            <div className="text-center py-8 text-muted-foreground">
              <MessageSquare className="h-8 w-8 mx-auto mb-2 opacity-50" />
              <p>No conversations yet</p>
            </div>
          ) : (
            <div className="space-y-4">
              {recentConversations.map((conversation) => (
                <div
                  key={conversation.id}
                  className="flex items-center justify-between rounded-lg border p-4"
                >
                  <div className="space-y-1 flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <p className="font-medium truncate">
                        {conversation.customer_name || conversation.customer_email || "Unknown Customer"}
                      </p>
                      {conversation.current_agent && (
                        <Badge variant="secondary" className="text-xs">
                          {conversation.current_agent.replace(/_/g, " ")}
                        </Badge>
                      )}
                    </div>
                    {conversation.last_message_preview && (
                      <p className="text-sm text-muted-foreground truncate max-w-md">
                        {conversation.last_message_preview}
                      </p>
                    )}
                  </div>
                  <div className="flex items-center gap-3 shrink-0 ml-4">
                    <Badge
                      className={cn(
                        "capitalize",
                        statusColors[conversation.status] || statusColors.resolved
                      )}
                    >
                      {conversation.status}
                    </Badge>
                    <Badge
                      variant="outline"
                      className={cn("capitalize", channelColors[conversation.channel])}
                    >
                      <span className="mr-1">{channelIcons[conversation.channel]}</span>
                      {conversation.channel}
                    </Badge>
                    <span className="text-sm text-muted-foreground whitespace-nowrap">
                      {formatTimeAgo(conversation.started_at)}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
