"use client";

import * as React from "react";
import { ChatContainer } from "@/components/chat";
import { ChatMessageProps } from "@/components/chat/chat-message";
import {
  conversationsApi,
  voiceApi,
  MessageResponse,
  ConversationListItem,
  CustomerDetails,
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
  Trash2,
  Pencil,
  X,
  Save,
  Phone,
  PhoneOutgoing,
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
  const [showEditPanel, setShowEditPanel] = React.useState(false);
  const [editingCustomer, setEditingCustomer] = React.useState({
    name: "",
    email: "",
    phone: "",
    loyaltyTier: "",
    bookingPnr: "",
  });
  const [deleteConfirmId, setDeleteConfirmId] = React.useState<string | null>(null);
  const [isDeleting, setIsDeleting] = React.useState(false);
  const [isSaving, setIsSaving] = React.useState(false);
  const [isCallingCustomer, setIsCallingCustomer] = React.useState(false);
  const [activeCallId, setActiveCallId] = React.useState<string | null>(null);

  // Store current conversation's customer details and booking PNR
  const [currentCustomerDetails, setCurrentCustomerDetails] = React.useState<CustomerDetails | null>(null);
  const [currentBookingPnr, setCurrentBookingPnr] = React.useState<string | null>(null);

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

      // Store customer details and booking PNR for editing
      setCurrentCustomerDetails(history.customer || null);
      setCurrentBookingPnr(history.booking_pnr || null);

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
    setShowEditPanel(false);
  };

  // Delete conversation
  const deleteConversation = async (conversationId: string) => {
    setIsDeleting(true);
    try {
      const result = await conversationsApi.delete(conversationId);
      console.log("Deleted conversation:", result.analytics);

      // Refresh list
      await loadConversations();

      // Clear current conversation if it was deleted
      if (state.conversationId === conversationId) {
        setState({
          conversationId: null,
          currentAgent: "main_support",
          messages: [],
          frustrationLevel: 0,
          isLoading: false,
        });
      }

      setDeleteConfirmId(null);
    } catch (error) {
      console.error("Failed to delete conversation:", error);
    } finally {
      setIsDeleting(false);
    }
  };

  // Open edit panel for current conversation
  const openEditPanel = () => {
    // Use stored customer details from conversation history
    setEditingCustomer({
      name: currentCustomerDetails?.name || "",
      email: currentCustomerDetails?.email || "",
      phone: currentCustomerDetails?.phone || "",
      loyaltyTier: currentCustomerDetails?.loyalty_tier || "",
      bookingPnr: currentBookingPnr || "",
    });
    setShowEditPanel(true);
  };

  // Save customer updates
  const saveCustomerUpdates = async () => {
    if (!state.conversationId) return;

    setIsSaving(true);
    try {
      await conversationsApi.updateConversationCustomer(state.conversationId, {
        name: editingCustomer.name || undefined,
        email: editingCustomer.email || undefined,
        phone: editingCustomer.phone || undefined,
        loyalty_tier: editingCustomer.loyaltyTier || undefined,
        booking_pnr: editingCustomer.bookingPnr || undefined,
      });

      // Update stored customer details so edit panel shows correct values next time
      setCurrentCustomerDetails({
        id: currentCustomerDetails?.id || null,
        name: editingCustomer.name || null,
        email: editingCustomer.email || null,
        phone: editingCustomer.phone || null,
        loyalty_tier: editingCustomer.loyaltyTier || null,
        loyalty_number: currentCustomerDetails?.loyalty_number || null,
        is_vip: ["platinum", "diamond"].includes(editingCustomer.loyaltyTier),
      });
      setCurrentBookingPnr(editingCustomer.bookingPnr || null);

      // Refresh list to show updated name
      await loadConversations();
      setShowEditPanel(false);
    } catch (error) {
      console.error("Failed to update customer:", error);
    } finally {
      setIsSaving(false);
    }
  };

  // Initiate outbound call to customer
  const initiateOutboundCall = async () => {
    const phoneNumber = currentCustomerDetails?.phone || editingCustomer.phone;
    if (!phoneNumber) {
      alert("Customer phone number is required to make a call");
      return;
    }

    setIsCallingCustomer(true);
    try {
      const result = await voiceApi.initiateOutboundCall({
        phone_number: phoneNumber,
        reason: "proactive_support",
        context: {
          customer_name: currentCustomerDetails?.name || editingCustomer.name || undefined,
          booking_pnr: currentBookingPnr || editingCustomer.bookingPnr || undefined,
          airline: "SkyWay Airlines",
        },
        tenant_id: user?.tenantId,
      });

      setActiveCallId(result.call_id);
      console.log("Outbound call initiated:", result);

      // Add system message to chat
      setState((prev) => ({
        ...prev,
        messages: [
          ...prev.messages,
          {
            role: "system" as const,
            content: `📞 Outbound call initiated to ${phoneNumber}`,
            timestamp: new Date().toISOString(),
          },
        ],
      }));
    } catch (error) {
      console.error("Failed to initiate outbound call:", error);
      alert("Failed to initiate call. Make sure VAPI phone number is configured.");
    } finally {
      setIsCallingCustomer(false);
    }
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
                <div
                  key={conv.id}
                  className={`relative group p-3 rounded-lg border transition-colors hover:bg-accent ${
                    state.conversationId === conv.id
                      ? "bg-accent border-primary"
                      : "border-transparent"
                  }`}
                >
                  {/* Delete confirmation overlay */}
                  {deleteConfirmId === conv.id && (
                    <div className="absolute inset-0 bg-background/95 rounded-lg flex flex-col items-center justify-center z-10 p-2">
                      <p className="text-xs text-center mb-2">Delete this conversation?</p>
                      <div className="flex gap-2">
                        <Button
                          size="sm"
                          variant="destructive"
                          onClick={() => deleteConversation(conv.id)}
                          disabled={isDeleting}
                          className="h-7 text-xs"
                        >
                          {isDeleting ? "..." : "Delete"}
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => setDeleteConfirmId(null)}
                          disabled={isDeleting}
                          className="h-7 text-xs"
                        >
                          Cancel
                        </Button>
                      </div>
                    </div>
                  )}

                  <button
                    onClick={() => loadConversationHistory(conv.id)}
                    className="w-full text-left"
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

                  {/* Action buttons - show on hover */}
                  <div className="absolute top-2 right-2 flex gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                    <Button
                      size="icon"
                      variant="ghost"
                      className="h-6 w-6"
                      onClick={async (e) => {
                        e.stopPropagation();
                        await loadConversationHistory(conv.id);
                        // Need to wait a tick for state to update
                        setTimeout(() => openEditPanel(), 100);
                      }}
                    >
                      <Pencil className="h-3 w-3" />
                    </Button>
                    <Button
                      size="icon"
                      variant="ghost"
                      className="h-6 w-6 text-destructive hover:text-destructive"
                      onClick={(e) => {
                        e.stopPropagation();
                        setDeleteConfirmId(conv.id);
                      }}
                    >
                      <Trash2 className="h-3 w-3" />
                    </Button>
                  </div>
                </div>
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
          // Chat Interface with Edit Panel
          <div className="flex-1 flex gap-4">
            <div className="flex-1 min-w-0">
              <ChatContainer
                messages={state.messages}
                onSendMessage={sendMessage}
                isLoading={state.isLoading}
                currentAgent={state.currentAgent}
                frustrationLevel={state.frustrationLevel}
                conversationId={state.conversationId}
                onVoiceTranscript={handleVoiceTranscript}
                customerPhone={currentCustomerDetails?.phone}
                customerName={currentCustomerDetails?.name}
                bookingPnr={currentBookingPnr}
                tenantId={user?.tenantId}
                onOutboundCallStart={(callId) => {
                  setActiveCallId(callId);
                  setState((prev) => ({
                    ...prev,
                    messages: [
                      ...prev.messages,
                      {
                        role: "system" as const,
                        content: `Calling ${currentCustomerDetails?.name || "customer"} on their phone...`,
                        timestamp: new Date().toISOString(),
                      },
                    ],
                  }));
                }}
                onOutboundCallEnd={() => {
                  setActiveCallId(null);
                }}
              />
            </div>

            {/* Edit Panel */}
            {showEditPanel && (
              <Card className="w-72 shrink-0">
                <CardHeader className="pb-3">
                  <div className="flex items-center justify-between">
                    <CardTitle className="text-sm">Edit Customer</CardTitle>
                    <Button
                      size="icon"
                      variant="ghost"
                      className="h-6 w-6"
                      onClick={() => setShowEditPanel(false)}
                    >
                      <X className="h-4 w-4" />
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="edit-name" className="text-xs">Name</Label>
                    <Input
                      id="edit-name"
                      placeholder="Customer name"
                      value={editingCustomer.name}
                      onChange={(e) =>
                        setEditingCustomer((prev) => ({
                          ...prev,
                          name: e.target.value,
                        }))
                      }
                      className="h-8 text-sm"
                    />
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="edit-email" className="text-xs">Email</Label>
                    <Input
                      id="edit-email"
                      type="email"
                      placeholder="customer@example.com"
                      value={editingCustomer.email}
                      onChange={(e) =>
                        setEditingCustomer((prev) => ({
                          ...prev,
                          email: e.target.value,
                        }))
                      }
                      className="h-8 text-sm"
                    />
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="edit-phone" className="text-xs">Phone</Label>
                    <Input
                      id="edit-phone"
                      placeholder="+1 234 567 8900"
                      value={editingCustomer.phone}
                      onChange={(e) =>
                        setEditingCustomer((prev) => ({
                          ...prev,
                          phone: e.target.value,
                        }))
                      }
                      className="h-8 text-sm"
                    />
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="edit-loyalty" className="text-xs">Loyalty Tier</Label>
                    <select
                      id="edit-loyalty"
                      className="flex h-8 w-full rounded-md border border-input bg-background px-3 py-1 text-sm"
                      value={editingCustomer.loyaltyTier}
                      onChange={(e) =>
                        setEditingCustomer((prev) => ({
                          ...prev,
                          loyaltyTier: e.target.value,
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
                    <Label htmlFor="edit-pnr" className="text-xs">Booking PNR</Label>
                    <Input
                      id="edit-pnr"
                      placeholder="ABC123"
                      value={editingCustomer.bookingPnr}
                      onChange={(e) =>
                        setEditingCustomer((prev) => ({
                          ...prev,
                          bookingPnr: e.target.value.toUpperCase(),
                        }))
                      }
                      className="h-8 text-sm"
                    />
                  </div>

                  <div className="flex gap-2 pt-2">
                    <Button
                      className="flex-1"
                      size="sm"
                      onClick={saveCustomerUpdates}
                      disabled={isSaving}
                    >
                      <Save className="h-3 w-3 mr-1" />
                      {isSaving ? "Saving..." : "Save"}
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => setShowEditPanel(false)}
                    >
                      Cancel
                    </Button>
                  </div>

                  {/* Outbound Call Button */}
                  <div className="pt-4 border-t">
                    <Button
                      className="w-full"
                      size="sm"
                      variant={activeCallId ? "destructive" : "secondary"}
                      onClick={initiateOutboundCall}
                      disabled={isCallingCustomer || !editingCustomer.phone}
                    >
                      {isCallingCustomer ? (
                        <>
                          <PhoneOutgoing className="h-3 w-3 mr-1 animate-pulse" />
                          Calling...
                        </>
                      ) : activeCallId ? (
                        <>
                          <Phone className="h-3 w-3 mr-1" />
                          Call Active
                        </>
                      ) : (
                        <>
                          <Phone className="h-3 w-3 mr-1" />
                          Call Customer
                        </>
                      )}
                    </Button>
                    {!editingCustomer.phone && (
                      <p className="text-xs text-muted-foreground mt-1 text-center">
                        Add phone number to enable calling
                      </p>
                    )}
                  </div>
                </CardContent>
              </Card>
            )}

            {/* Edit button when panel is hidden */}
            {!showEditPanel && (
              <Button
                variant="outline"
                size="icon"
                className="h-10 w-10 shrink-0"
                onClick={() => openEditPanel()}
              >
                <Pencil className="h-4 w-4" />
              </Button>
            )}
          </div>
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
