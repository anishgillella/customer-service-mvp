"use client";

import {
  MessageSquare,
  Users,
  Clock,
  TrendingUp,
  Ticket,
  Bot,
} from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/lib/auth";

const stats = [
  {
    name: "Active Conversations",
    value: "127",
    change: "+15%",
    changeType: "positive" as const,
    icon: MessageSquare,
  },
  {
    name: "Avg Response Time",
    value: "12 sec",
    change: "-8%",
    changeType: "positive" as const,
    icon: Clock,
  },
  {
    name: "AI Resolution Rate",
    value: "68%",
    change: "+5%",
    changeType: "positive" as const,
    icon: Bot,
  },
  {
    name: "Open Tickets",
    value: "23",
    change: "-12%",
    changeType: "positive" as const,
    icon: Ticket,
  },
  {
    name: "Customers Today",
    value: "1,429",
    change: "+23%",
    changeType: "positive" as const,
    icon: Users,
  },
  {
    name: "NPS Score",
    value: "74",
    change: "+3",
    changeType: "positive" as const,
    icon: TrendingUp,
  },
];

const recentConversations = [
  {
    id: "1",
    customer: "John Smith",
    subject: "Flight delay inquiry",
    channel: "voice",
    status: "active",
    time: "2 min ago",
  },
  {
    id: "2",
    customer: "Sarah Johnson",
    subject: "Booking modification",
    channel: "chat",
    status: "resolved",
    time: "15 min ago",
  },
  {
    id: "3",
    customer: "Mike Brown",
    subject: "EU261 compensation",
    channel: "email",
    status: "escalated",
    time: "1 hour ago",
  },
  {
    id: "4",
    customer: "Emily Davis",
    subject: "Seat selection help",
    channel: "chat",
    status: "active",
    time: "5 min ago",
  },
];

export default function DashboardPage() {
  const { user } = useAuth();

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Dashboard</h1>
        <p className="text-muted-foreground">
          Welcome back, {user?.name?.split(" ")[0] || "there"}! Here&apos;s
          what&apos;s happening today.
        </p>
      </div>

      {/* Stats Grid */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {stats.map((stat) => (
          <Card key={stat.name}>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                {stat.name}
              </CardTitle>
              <stat.icon className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{stat.value}</div>
              <p
                className={`text-xs ${
                  stat.changeType === "positive"
                    ? "text-green-600"
                    : "text-red-600"
                }`}
              >
                {stat.change} from yesterday
              </p>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Recent Conversations */}
      <Card>
        <CardHeader>
          <CardTitle>Recent Conversations</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            {recentConversations.map((conversation) => (
              <div
                key={conversation.id}
                className="flex items-center justify-between rounded-lg border p-4"
              >
                <div className="space-y-1">
                  <p className="font-medium">{conversation.customer}</p>
                  <p className="text-sm text-muted-foreground">
                    {conversation.subject}
                  </p>
                </div>
                <div className="flex items-center gap-4">
                  <span
                    className={`rounded-full px-2 py-1 text-xs font-medium ${
                      conversation.status === "active"
                        ? "bg-green-100 text-green-700"
                        : conversation.status === "escalated"
                        ? "bg-red-100 text-red-700"
                        : "bg-gray-100 text-gray-700"
                    }`}
                  >
                    {conversation.status}
                  </span>
                  <span className="text-sm text-muted-foreground capitalize">
                    {conversation.channel}
                  </span>
                  <span className="text-sm text-muted-foreground">
                    {conversation.time}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
