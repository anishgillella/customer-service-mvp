"use client";

import * as React from "react";
import {
  communicationsApi,
  Communication,
  CommunicationDetail,
  CustomerCommunicationGroup,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import {
  Phone,
  MessageSquare,
  Mail,
  MessageCircle,
  RefreshCw,
  Search,
  Clock,
  User,
  ChevronRight,
  ChevronDown,
  ChevronUp,
  FileText,
  Headphones,
  X,
  Users,
} from "lucide-react";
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
  active: "bg-green-500",
  waiting: "bg-yellow-500",
  resolved: "bg-blue-500",
  escalated: "bg-orange-500",
  abandoned: "bg-gray-500",
};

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

export default function CommunicationsPage() {
  const { user } = useAuth();

  // Customer groups state
  const [customerGroups, setCustomerGroups] = React.useState<CustomerCommunicationGroup[]>([]);
  const [total, setTotal] = React.useState(0);
  const [isLoading, setIsLoading] = React.useState(false);

  // Filters
  const [channelFilter, setChannelFilter] = React.useState<string>("all");
  const [statusFilter, setStatusFilter] = React.useState<string>("all");
  const [searchQuery, setSearchQuery] = React.useState("");

  // Selected customer and communication
  const [expandedCustomerId, setExpandedCustomerId] = React.useState<string | null>(null);
  const [selectedComm, setSelectedComm] = React.useState<Communication | null>(null);
  const [selectedDetail, setSelectedDetail] = React.useState<CommunicationDetail | null>(null);
  const [isLoadingDetail, setIsLoadingDetail] = React.useState(false);
  const [showTranscript, setShowTranscript] = React.useState(false);

  // Load communications grouped by customer
  const loadCommunications = React.useCallback(async () => {
    if (!user?.tenantId) return;

    setIsLoading(true);
    try {
      const result = await communicationsApi.listGroupedByCustomer({
        tenant_id: user.tenantId,
        channel: channelFilter as "all" | "voice" | "chat" | "email" | "sms",
        status: statusFilter !== "all" ? statusFilter : undefined,
        search: searchQuery || undefined,
        limit: 50,
      });
      setCustomerGroups(result.customer_groups);
      setTotal(result.total);
    } catch (error) {
      console.error("Failed to load communications:", error);
    } finally {
      setIsLoading(false);
    }
  }, [user?.tenantId, channelFilter, statusFilter, searchQuery]);

  // Load on mount and when filters change
  React.useEffect(() => {
    loadCommunications();
  }, [loadCommunications]);

  // Load communication detail
  const loadDetail = async (comm: Communication) => {
    setSelectedComm(comm);
    setIsLoadingDetail(true);
    setShowTranscript(false);

    try {
      const detail = await communicationsApi.get(comm.id);
      setSelectedDetail(detail);
    } catch (error) {
      console.error("Failed to load communication detail:", error);
    } finally {
      setIsLoadingDetail(false);
    }
  };

  // Format time ago
  const formatTimeAgo = (dateString: string | null) => {
    if (!dateString) return "";
    const date = new Date(dateString);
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
  };

  // Format duration
  const formatDuration = (seconds: number | null) => {
    if (!seconds) return "Unknown";
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, "0")}`;
  };

  // Handle search submit
  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    loadCommunications();
  };

  // Toggle customer expansion
  const toggleCustomer = (customerId: string | null, index: number) => {
    const key = customerId || `index-${index}`;
    if (expandedCustomerId === key) {
      setExpandedCustomerId(null);
    } else {
      setExpandedCustomerId(key);
    }
  };

  return (
    <div className="flex h-[calc(100vh-120px)] gap-6">
      {/* Customer Groups List */}
      <Card className="w-[420px] flex flex-col shrink-0">
        <CardHeader className="pb-3 space-y-3">
          <div className="flex items-center justify-between">
            <CardTitle className="text-lg flex items-center gap-2">
              <Users className="h-5 w-5" />
              Communications
              {total > 0 && (
                <Badge variant="secondary" className="ml-2">
                  {total} customers
                </Badge>
              )}
            </CardTitle>
            <Button
              variant="ghost"
              size="icon"
              onClick={loadCommunications}
              disabled={isLoading}
            >
              <RefreshCw
                className={cn("h-4 w-4", isLoading && "animate-spin")}
              />
            </Button>
          </div>

          {/* Channel Filters */}
          <div className="flex flex-wrap gap-1">
            {[
              { value: "all", label: "All" },
              { value: "voice", label: "Voice", icon: Phone },
              { value: "chat", label: "Chat", icon: MessageSquare },
              { value: "email", label: "Email", icon: Mail },
              { value: "sms", label: "SMS", icon: MessageCircle },
            ].map((ch) => (
              <Button
                key={ch.value}
                variant={channelFilter === ch.value ? "default" : "outline"}
                size="sm"
                className="h-7 text-xs"
                onClick={() => setChannelFilter(ch.value)}
              >
                {ch.icon && <ch.icon className="h-3 w-3 mr-1" />}
                {ch.label}
              </Button>
            ))}
          </div>

          {/* Status Filters */}
          <div className="flex flex-wrap gap-1">
            {[
              { value: "all", label: "All Status" },
              { value: "resolved", label: "Resolved" },
              { value: "active", label: "Active" },
              { value: "escalated", label: "Escalated" },
            ].map((st) => (
              <Button
                key={st.value}
                variant={statusFilter === st.value ? "secondary" : "ghost"}
                size="sm"
                className="h-6 text-xs"
                onClick={() => setStatusFilter(st.value)}
              >
                {st.label}
              </Button>
            ))}
          </div>

          {/* Search */}
          <form onSubmit={handleSearch} className="flex gap-2">
            <div className="relative flex-1">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
              <Input
                placeholder="Search transcripts..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="pl-8"
              />
            </div>
            {searchQuery && (
              <Button
                type="button"
                variant="ghost"
                size="icon"
                onClick={() => {
                  setSearchQuery("");
                  loadCommunications();
                }}
              >
                <X className="h-4 w-4" />
              </Button>
            )}
          </form>
        </CardHeader>

        <CardContent className="flex-1 p-0 overflow-hidden">
          <ScrollArea className="h-full">
            <div className="px-4 pb-4 space-y-2">
              {customerGroups.length === 0 && !isLoading && (
                <div className="text-center py-8 text-muted-foreground">
                  <Users className="h-8 w-8 mx-auto mb-2 opacity-50" />
                  <p className="text-sm">No communications found</p>
                  {(channelFilter !== "all" || statusFilter !== "all" || searchQuery) && (
                    <Button
                      variant="link"
                      size="sm"
                      onClick={() => {
                        setChannelFilter("all");
                        setStatusFilter("all");
                        setSearchQuery("");
                      }}
                    >
                      Clear filters
                    </Button>
                  )}
                </div>
              )}

              {customerGroups.map((group, index) => {
                const customerKey = group.customer_id || `index-${index}`;
                const isExpanded = expandedCustomerId === customerKey;
                const customerName = group.customer_name || "Unknown Customer";

                return (
                  <div key={customerKey} className="space-y-1">
                    {/* Customer Card */}
                    <button
                      onClick={() => toggleCustomer(group.customer_id, index)}
                      className={cn(
                        "w-full text-left p-3 rounded-lg border transition-colors hover:bg-accent",
                        isExpanded
                          ? "bg-accent border-primary"
                          : "border-transparent"
                      )}
                    >
                      <div className="flex items-start gap-3">
                        {/* Avatar */}
                        <div
                          className={cn(
                            "w-10 h-10 rounded-full flex items-center justify-center text-white text-sm font-medium shrink-0",
                            getAvatarColor(customerName)
                          )}
                        >
                          {getInitials(customerName)}
                        </div>

                        <div className="flex-1 min-w-0">
                          {/* Customer name */}
                          <div className="flex items-center gap-2">
                            <span className="font-medium text-sm truncate">
                              {customerName}
                            </span>
                            {isExpanded ? (
                              <ChevronUp className="h-4 w-4 text-muted-foreground shrink-0" />
                            ) : (
                              <ChevronDown className="h-4 w-4 text-muted-foreground shrink-0" />
                            )}
                          </div>

                          {/* Contact info */}
                          {(group.customer_email || group.customer_phone) && (
                            <p className="text-xs text-muted-foreground truncate mt-0.5">
                              {group.customer_email || group.customer_phone}
                            </p>
                          )}

                          {/* Channel counts and status */}
                          <div className="flex items-center gap-2 mt-2 flex-wrap">
                            {/* Channel badges */}
                            {group.channel_counts.chat > 0 && (
                              <span className="flex items-center gap-1 text-xs text-muted-foreground">
                                <MessageSquare className="h-3 w-3" />
                                {group.channel_counts.chat}
                              </span>
                            )}
                            {group.channel_counts.voice > 0 && (
                              <span className="flex items-center gap-1 text-xs text-muted-foreground">
                                <Phone className="h-3 w-3" />
                                {group.channel_counts.voice}
                              </span>
                            )}
                            {group.channel_counts.email > 0 && (
                              <span className="flex items-center gap-1 text-xs text-muted-foreground">
                                <Mail className="h-3 w-3" />
                                {group.channel_counts.email}
                              </span>
                            )}

                            <span className="text-xs text-muted-foreground">|</span>

                            {/* Status dot */}
                            <div
                              className={cn(
                                "w-2 h-2 rounded-full",
                                group.has_active ? "bg-green-500" : "bg-gray-400"
                              )}
                            />
                            <span className="text-xs text-muted-foreground">
                              {group.total_communications} interaction{group.total_communications !== 1 ? "s" : ""}
                            </span>

                            {/* Time */}
                            <span className="text-xs text-muted-foreground ml-auto">
                              {formatTimeAgo(group.last_interaction)}
                            </span>
                          </div>
                        </div>
                      </div>
                    </button>

                    {/* Expanded Communications Timeline */}
                    {isExpanded && (
                      <div className="ml-6 pl-4 border-l-2 border-muted space-y-2">
                        {group.communications.map((comm) => (
                          <button
                            key={comm.id}
                            onClick={() => loadDetail(comm)}
                            className={cn(
                              "w-full text-left p-2.5 rounded-lg transition-colors hover:bg-muted/50",
                              selectedComm?.id === comm.id
                                ? "bg-muted border border-primary"
                                : "border border-transparent"
                            )}
                          >
                            <div className="flex items-center gap-2">
                              {/* Channel icon */}
                              <div
                                className={cn(
                                  "p-1.5 rounded-full shrink-0",
                                  channelColors[comm.channel]
                                )}
                              >
                                {channelIcons[comm.channel]}
                              </div>

                              <div className="flex-1 min-w-0">
                                {/* Channel and summary */}
                                <div className="flex items-center gap-2">
                                  <span className="text-xs font-medium capitalize">
                                    {comm.channel}
                                  </span>
                                  <span
                                    className={cn(
                                      "w-1.5 h-1.5 rounded-full",
                                      statusColors[comm.status]
                                    )}
                                  />
                                  <span className="text-xs text-muted-foreground capitalize">
                                    {comm.status}
                                  </span>
                                </div>

                                {/* Summary */}
                                {comm.summary && (
                                  <p className="text-xs text-muted-foreground mt-0.5 line-clamp-1">
                                    {comm.summary}
                                  </p>
                                )}

                                {/* Time and duration */}
                                <div className="flex items-center gap-2 mt-1">
                                  <span className="text-xs text-muted-foreground">
                                    {formatTimeAgo(comm.started_at)}
                                  </span>
                                  {comm.channel === "voice" && comm.duration_seconds && (
                                    <>
                                      <span className="text-xs text-muted-foreground">•</span>
                                      <span className="text-xs text-muted-foreground">
                                        {formatDuration(comm.duration_seconds)}
                                      </span>
                                    </>
                                  )}
                                </div>
                              </div>

                              <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
                            </div>
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </ScrollArea>
        </CardContent>
      </Card>

      {/* Detail Panel */}
      <Card className="flex-1 flex flex-col min-w-0">
        {!selectedDetail && !isLoadingDetail ? (
          // Empty state
          <div className="flex-1 flex items-center justify-center text-muted-foreground">
            <div className="text-center">
              <MessageSquare className="h-16 w-16 mx-auto mb-4 opacity-50" />
              <p className="text-lg font-medium">Select a Communication</p>
              <p className="text-sm mt-1">
                Choose from the list to view details
              </p>
            </div>
          </div>
        ) : isLoadingDetail ? (
          // Loading state
          <div className="flex-1 flex items-center justify-center">
            <RefreshCw className="h-8 w-8 animate-spin text-muted-foreground" />
          </div>
        ) : selectedDetail ? (
          // Detail view
          <>
            <CardHeader className="pb-3">
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-3">
                  <div
                    className={cn(
                      "p-3 rounded-full",
                      channelColors[selectedDetail.channel]
                    )}
                  >
                    {channelIcons[selectedDetail.channel]}
                  </div>
                  <div>
                    <CardTitle className="text-lg flex items-center gap-2">
                      {selectedDetail.customer?.name ||
                        selectedDetail.customer?.phone ||
                        selectedDetail.customer?.email ||
                        "Unknown Customer"}
                    </CardTitle>
                    <div className="flex items-center gap-2 text-sm text-muted-foreground mt-1">
                      <Badge
                        variant="outline"
                        className={cn("capitalize", channelColors[selectedDetail.channel])}
                      >
                        {selectedDetail.channel}
                      </Badge>
                      <Badge variant="outline" className="capitalize">
                        {selectedDetail.status}
                      </Badge>
                      {selectedDetail.current_agent && (
                        <Badge variant="secondary">
                          {selectedDetail.current_agent.replace(/_/g, " ")}
                        </Badge>
                      )}
                    </div>
                  </div>
                </div>
                <Button variant="ghost" size="icon" onClick={() => setSelectedDetail(null)}>
                  <X className="h-4 w-4" />
                </Button>
              </div>
            </CardHeader>

            <Separator />

            <CardContent className="flex-1 overflow-auto p-4">
              <div className="space-y-6">
                {/* Quick Stats */}
                <div className="grid grid-cols-3 gap-4">
                  <div className="p-3 bg-muted rounded-lg">
                    <div className="flex items-center gap-2 text-sm text-muted-foreground">
                      <Clock className="h-4 w-4" />
                      Duration
                    </div>
                    <p className="text-lg font-medium mt-1">
                      {formatDuration(selectedDetail.duration_seconds)}
                    </p>
                  </div>
                  <div className="p-3 bg-muted rounded-lg">
                    <div className="flex items-center gap-2 text-sm text-muted-foreground">
                      <User className="h-4 w-4" />
                      Status
                    </div>
                    <p className="text-lg font-medium mt-1 capitalize">
                      {selectedDetail.status}
                    </p>
                  </div>
                  <div className="p-3 bg-muted rounded-lg">
                    <div className="flex items-center gap-2 text-sm text-muted-foreground">
                      <MessageSquare className="h-4 w-4" />
                      Messages
                    </div>
                    <p className="text-lg font-medium mt-1">
                      {selectedDetail.messages.length}
                    </p>
                  </div>
                </div>

                {/* Summary */}
                {(selectedDetail.summary || selectedDetail.resolution_summary) && (
                  <div>
                    <h3 className="text-sm font-medium mb-2">Summary</h3>
                    <p className="text-sm text-muted-foreground bg-muted p-3 rounded-lg">
                      {selectedDetail.summary || selectedDetail.resolution_summary}
                    </p>
                  </div>
                )}

                {/* Key Topics */}
                {selectedDetail.key_topics && selectedDetail.key_topics.length > 0 && (
                  <div>
                    <h3 className="text-sm font-medium mb-2">Key Topics</h3>
                    <div className="flex flex-wrap gap-2">
                      {selectedDetail.key_topics.map((topic, i) => (
                        <Badge key={i} variant="secondary">
                          {topic}
                        </Badge>
                      ))}
                    </div>
                  </div>
                )}

                {/* Outcome */}
                {selectedDetail.outcome && (
                  <div>
                    <h3 className="text-sm font-medium mb-2">Outcome</h3>
                    <Badge
                      className={cn(
                        selectedDetail.outcome === "resolved"
                          ? "bg-green-100 text-green-800"
                          : selectedDetail.outcome === "escalated"
                          ? "bg-orange-100 text-orange-800"
                          : "bg-gray-100 text-gray-800"
                      )}
                    >
                      {selectedDetail.outcome.replace(/_/g, " ")}
                    </Badge>
                  </div>
                )}

                {/* Recording (Voice) */}
                {selectedDetail.recording_url && (
                  <div>
                    <h3 className="text-sm font-medium mb-2">Recording</h3>
                    <a
                      href={selectedDetail.recording_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-2 text-sm text-blue-600 hover:underline"
                    >
                      <Headphones className="h-4 w-4" />
                      Listen to Recording
                    </a>
                  </div>
                )}

                {/* Transcript (Voice) */}
                {selectedDetail.transcript && (
                  <div>
                    <Button
                      variant="ghost"
                      size="sm"
                      className="p-0 h-auto mb-2"
                      onClick={() => setShowTranscript(!showTranscript)}
                    >
                      <FileText className="h-4 w-4 mr-2" />
                      {showTranscript ? "Hide" : "View"} Full Transcript
                      {showTranscript ? (
                        <ChevronUp className="h-4 w-4 ml-1" />
                      ) : (
                        <ChevronDown className="h-4 w-4 ml-1" />
                      )}
                    </Button>
                    {showTranscript && (
                      <div className="bg-muted p-4 rounded-lg text-sm max-h-64 overflow-y-auto whitespace-pre-wrap font-mono">
                        {selectedDetail.transcript}
                      </div>
                    )}
                  </div>
                )}

                {/* Messages */}
                {selectedDetail.messages.length > 0 && (
                  <div>
                    <h3 className="text-sm font-medium mb-3">Conversation</h3>
                    <div className="space-y-3">
                      {selectedDetail.messages.map((msg) => (
                        <div
                          key={msg.id}
                          className={cn(
                            "flex",
                            msg.role === "customer" ? "justify-end" : "justify-start"
                          )}
                        >
                          <div
                            className={cn(
                              "max-w-[80%] rounded-lg p-3",
                              msg.role === "customer"
                                ? "bg-primary text-primary-foreground"
                                : "bg-muted"
                            )}
                          >
                            <div className="flex items-center gap-2 mb-1">
                              <span className="text-xs font-medium">
                                {msg.role === "customer" ? "Customer" : "AI Agent"}
                              </span>
                              {msg.created_at && (
                                <span className="text-xs opacity-70">
                                  {new Date(msg.created_at).toLocaleTimeString()}
                                </span>
                              )}
                            </div>
                            <p className="text-sm">{msg.content}</p>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Customer Info */}
                {selectedDetail.customer && (
                  <div>
                    <h3 className="text-sm font-medium mb-2">Customer Details</h3>
                    <div className="bg-muted p-3 rounded-lg space-y-1 text-sm">
                      {selectedDetail.customer.name && (
                        <p>
                          <span className="text-muted-foreground">Name:</span>{" "}
                          {selectedDetail.customer.name}
                        </p>
                      )}
                      {selectedDetail.customer.email && (
                        <p>
                          <span className="text-muted-foreground">Email:</span>{" "}
                          {selectedDetail.customer.email}
                        </p>
                      )}
                      {selectedDetail.customer.phone && (
                        <p>
                          <span className="text-muted-foreground">Phone:</span>{" "}
                          {selectedDetail.customer.phone}
                        </p>
                      )}
                    </div>
                  </div>
                )}

                {/* Metadata */}
                <div className="text-xs text-muted-foreground">
                  <p>Started: {selectedDetail.started_at ? new Date(selectedDetail.started_at).toLocaleString() : "N/A"}</p>
                  {selectedDetail.ended_at && (
                    <p>Ended: {new Date(selectedDetail.ended_at).toLocaleString()}</p>
                  )}
                  {selectedDetail.cost !== undefined && selectedDetail.cost !== null && (
                    <p>Cost: ${selectedDetail.cost.toFixed(4)}</p>
                  )}
                </div>
              </div>
            </CardContent>
          </>
        ) : null}
      </Card>
    </div>
  );
}
