"use client";

import * as React from "react";
import { ChatContainer } from "@/components/chat";
import { ChatMessageProps } from "@/components/chat/chat-message";
import {
  conversationsApi,
  MessageResponse,
  ConversationListItem,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Plus,
  RefreshCw,
  MessageSquare,
  Clock,
  User,
  ChevronRight,
} from "lucide-react";

interface ConversationState {
  conversationId: string | null;
  currentAgent: string;
  messages: ChatMessageProps[];
  frustrationLevel: number;
  isLoading: boolean;
}

export default function ConversationsPage() {
  const { user } = useAuth();
  const [state, setState] = React.useState<ConversationState>({
    conversationId: null,
    currentAgent: "main_support",
    messages: [],
    frustrationLevel: 0,
    isLoading: false,
  });

  const [conversationList, setConversationList] = React.useState<
    ConversationListItem[]
  >([]);
  const [listLoading, setListLoading] = React.useState(false);

  const [customerInfo, setCustomerInfo] = React.useState({
    name: "",
    email: "",
    phone: "",
    loyaltyTier: "",
    isVip: false,
  });

  const [bookingPnr, setBookingPnr] = React.useState("");
  const [showNewConversation, setShowNewConversation] = React.useState(false);

  // Load conversation list
  const loadConversations = React.useCallback(async () => {
    if (!user?.tenantId) return;

    setListLoading(true);
    try {
      const response = await conversationsApi.list(user.tenantId);
      setConversationList(response.conversations);
    } catch (error) {
      console.error("Failed to load conversations:", error);
    } finally {
      setListLoading(false);
    }
  }, [user?.tenantId]);

  React.useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  // Load conversation history
  const loadConversationHistory = async (conversationId: string) => {
    setState((prev) => ({ ...prev, isLoading: true }));

    try {
      const history = await conversationsApi.getHistory(conversationId);

      const messages: ChatMessageProps[] = history.messages.map((msg) => ({
        role: msg.role as "customer" | "agent" | "system",
        content: msg.content,
        agentType: msg.agent_type || undefined,
        timestamp: msg.created_at,
        toolCalls: msg.tools_called || undefined,
      }));

      setState({
        conversationId: history.conversation_id,
        currentAgent: history.current_agent || "main_support",
        messages,
        frustrationLevel: 0,
        isLoading: false,
      });

      setShowNewConversation(false);
    } catch (error) {
      console.error("Failed to load conversation history:", error);
      setState((prev) => ({ ...prev, isLoading: false }));
    }
  };

  const startNewConversation = async () => {
    if (!user?.tenantId) return;

    setState((prev) => ({ ...prev, isLoading: true }));

    try {
      const customer = customerInfo.name
        ? {
            name: customerInfo.name || undefined,
            email: customerInfo.email || undefined,
            phone: customerInfo.phone || undefined,
            loyalty_tier: customerInfo.loyaltyTier || undefined,
            is_vip: customerInfo.isVip,
          }
        : undefined;

      const response = await conversationsApi.create({
        tenant_id: user.tenantId,
        customer,
        booking_pnr: bookingPnr || undefined,
      });

      setState({
        conversationId: response.conversation_id,
        currentAgent: response.current_agent,
        messages: [],
        frustrationLevel: 0,
        isLoading: false,
      });

      setShowNewConversation(false);

      // Refresh the list to include new conversation
      loadConversations();
    } catch (error) {
      console.error("Failed to start conversation:", error);
      setState((prev) => ({ ...prev, isLoading: false }));
    }
  };

  const sendMessage = async (content: string) => {
    if (!state.conversationId) return;

    // Add user message immediately
    const userMessage: ChatMessageProps = {
      role: "customer",
      content,
      timestamp: new Date().toISOString(),
    };

    setState((prev) => ({
      ...prev,
      messages: [...prev.messages, userMessage],
      isLoading: true,
    }));

    try {
      const response: MessageResponse = await conversationsApi.sendMessage(
        state.conversationId,
        content
      );

      // Add agent response
      const agentMessage: ChatMessageProps = {
        role: "agent",
        content: response.content,
        agentType: response.agent_type,
        timestamp: new Date().toISOString(),
        toolCalls: response.tool_calls,
      };

      // Check for handoff
      if (response.handoff_to) {
        const systemMessage: ChatMessageProps = {
          role: "system",
          content: `Transferred to ${response.handoff_to.replace("_", " ")}`,
          timestamp: new Date().toISOString(),
        };
        setState((prev) => ({
          ...prev,
          messages: [...prev.messages, systemMessage, agentMessage],
          currentAgent: response.handoff_to!,
          frustrationLevel: response.frustration_detected,
          isLoading: false,
        }));
      } else {
        setState((prev) => ({
          ...prev,
          messages: [...prev.messages, agentMessage],
          currentAgent: response.agent_type,
          frustrationLevel: response.frustration_detected,
          isLoading: false,
        }));
      }

      // Check for escalation
      if (response.escalated_to_human) {
        const escalationMessage: ChatMessageProps = {
          role: "system",
          content: `Escalated to human agent. Ticket: ${response.escalation_ticket_id}`,
          timestamp: new Date().toISOString(),
        };
        setState((prev) => ({
          ...prev,
          messages: [...prev.messages, escalationMessage],
        }));
      }

      // Refresh conversation list to update last message preview
      loadConversations();
    } catch (error) {
      console.error("Failed to send message:", error);
      const errorMessage: ChatMessageProps = {
        role: "system",
        content: "Failed to send message. Please try again.",
        timestamp: new Date().toISOString(),
      };
      setState((prev) => ({
        ...prev,
        messages: [...prev.messages, errorMessage],
        isLoading: false,
      }));
    }
  };

  const resetToNewConversation = () => {
    setState({
      conversationId: null,
      currentAgent: "main_support",
      messages: [],
      frustrationLevel: 0,
      isLoading: false,
    });
    setCustomerInfo({
      name: "",
      email: "",
      phone: "",
      loyaltyTier: "",
      isVip: false,
    });
    setBookingPnr("");
    setShowNewConversation(true);
  };

  // Handle voice call transcripts
  const handleVoiceTranscript = React.useCallback(
    (role: "user" | "assistant", text: string) => {
      const message: ChatMessageProps = {
        role: role === "user" ? "customer" : "agent",
        content: text,
        agentType: role === "assistant" ? state.currentAgent : undefined,
        timestamp: new Date().toISOString(),
      };

      setState((prev) => ({
        ...prev,
        messages: [...prev.messages, message],
      }));
    },
    [state.currentAgent]
  );

  const formatTime = (dateString: string) => {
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

  return (
    <div className="flex h-[calc(100vh-120px)] gap-6">
      {/* Conversation List Sidebar */}
      <Card className="w-80 flex flex-col shrink-0">
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between">
            <CardTitle className="text-lg">Conversations</CardTitle>
            <div className="flex gap-1">
              <Button
                variant="ghost"
                size="icon"
                onClick={loadConversations}
                disabled={listLoading}
              >
                <RefreshCw
                  className={`h-4 w-4 ${listLoading ? "animate-spin" : ""}`}
                />
              </Button>
              <Button
                variant="ghost"
                size="icon"
                onClick={resetToNewConversation}
              >
                <Plus className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </CardHeader>
        <CardContent className="flex-1 p-0 overflow-hidden">
          <ScrollArea className="h-full">
            <div className="px-4 pb-4 space-y-2">
              {conversationList.length === 0 && !listLoading && (
                <div className="text-center py-8 text-muted-foreground">
                  <MessageSquare className="h-8 w-8 mx-auto mb-2 opacity-50" />
                  <p className="text-sm">No conversations yet</p>
                </div>
              )}

              {conversationList.map((conv) => (
                <button
                  key={conv.id}
                  onClick={() => loadConversationHistory(conv.id)}
                  className={`w-full text-left p-3 rounded-lg border transition-colors hover:bg-accent ${
                    state.conversationId === conv.id
                      ? "bg-accent border-primary"
                      : "border-transparent"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <User className="h-3 w-3 text-muted-foreground shrink-0" />
                        <span className="font-medium text-sm truncate">
                          {conv.customer_name || "Anonymous"}
                        </span>
                      </div>
                      {conv.last_message_preview && (
                        <p className="text-xs text-muted-foreground mt-1 truncate">
                          {conv.last_message_preview}
                        </p>
                      )}
                    </div>
                    <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
                  </div>
                  <div className="flex items-center justify-between mt-2">
                    <div className="flex items-center gap-1 text-xs text-muted-foreground">
                      <Clock className="h-3 w-3" />
                      {formatTime(conv.started_at)}
                    </div>
                    <div className="flex items-center gap-1">
                      <Badge
                        variant={
                          conv.status === "active" ? "default" : "secondary"
                        }
                        className="text-xs px-1.5 py-0"
                      >
                        {conv.status}
                      </Badge>
                      <Badge variant="outline" className="text-xs px-1.5 py-0">
                        {conv.message_count}
                      </Badge>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          </ScrollArea>
        </CardContent>
      </Card>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {showNewConversation || (!state.conversationId && conversationList.length === 0) ? (
          // New Conversation Form
          <Card className="flex-1">
            <CardHeader>
              <CardTitle>Start New Conversation</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid gap-6 md:grid-cols-2 max-w-2xl">
                <div className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="name">Customer Name</Label>
                    <Input
                      id="name"
                      placeholder="John Doe"
                      value={customerInfo.name}
                      onChange={(e) =>
                        setCustomerInfo((prev) => ({
                          ...prev,
                          name: e.target.value,
                        }))
                      }
                    />
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="email">Email</Label>
                    <Input
                      id="email"
                      type="email"
                      placeholder="john@example.com"
                      value={customerInfo.email}
                      onChange={(e) =>
                        setCustomerInfo((prev) => ({
                          ...prev,
                          email: e.target.value,
                        }))
                      }
                    />
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="phone">Phone</Label>
                    <Input
                      id="phone"
                      placeholder="+1 234 567 8900"
                      value={customerInfo.phone}
                      onChange={(e) =>
                        setCustomerInfo((prev) => ({
                          ...prev,
                          phone: e.target.value,
                        }))
                      }
                    />
                  </div>
                </div>

                <div className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="loyalty">Loyalty Tier</Label>
                    <select
                      id="loyalty"
                      className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                      value={customerInfo.loyaltyTier}
                      onChange={(e) =>
                        setCustomerInfo((prev) => ({
                          ...prev,
                          loyaltyTier: e.target.value,
                          isVip:
                            e.target.value === "platinum" ||
                            e.target.value === "diamond",
                        }))
                      }
                    >
                      <option value="">None</option>
                      <option value="bronze">Bronze</option>
                      <option value="silver">Silver</option>
                      <option value="gold">Gold</option>
                      <option value="platinum">Platinum</option>
                      <option value="diamond">Diamond</option>
                    </select>
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="pnr">Booking PNR</Label>
                    <Input
                      id="pnr"
                      placeholder="ABC123"
                      value={bookingPnr}
                      onChange={(e) =>
                        setBookingPnr(e.target.value.toUpperCase())
                      }
                    />
                  </div>

                  {customerInfo.isVip && (
                    <Badge variant="secondary" className="w-full justify-center">
                      VIP Customer
                    </Badge>
                  )}

                  <Button className="w-full" onClick={startNewConversation}>
                    <Plus className="mr-2 h-4 w-4" />
                    Start Conversation
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>
        ) : state.conversationId ? (
          // Chat Interface
          <ChatContainer
            messages={state.messages}
            onSendMessage={sendMessage}
            isLoading={state.isLoading}
            currentAgent={state.currentAgent}
            frustrationLevel={state.frustrationLevel}
            conversationId={state.conversationId}
            onVoiceTranscript={handleVoiceTranscript}
          />
        ) : (
          // Empty State - Select a conversation
          <Card className="flex-1 flex items-center justify-center">
            <div className="text-center text-muted-foreground">
              <MessageSquare className="h-16 w-16 mx-auto mb-4 opacity-50" />
              <p className="text-lg font-medium">Select a Conversation</p>
              <p className="text-sm mt-1">
                Choose a conversation from the list or start a new one
              </p>
              <Button
                className="mt-4"
                variant="outline"
                onClick={resetToNewConversation}
              >
                <Plus className="mr-2 h-4 w-4" />
                New Conversation
              </Button>
            </div>
          </Card>
        )}
      </div>
    </div>
  );
}
