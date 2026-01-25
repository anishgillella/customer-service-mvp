"use client";

import * as React from "react";
import { CustomerThreadSidebar } from "@/components/chat/customer-thread-sidebar";
import { ModernChatMessage, ModernChatMessageProps } from "@/components/chat/modern-chat-message";
import { CustomerPanel } from "@/components/chat/customer-panel";
import { VoiceCallBanner } from "@/components/chat/voice-call-banner";
import { VoiceCallButton } from "@/components/chat/voice-call-button";
import {
  conversationsApi,
  voiceApi,
  MessageResponse,
  CustomerThreadItem,
  CustomerDetails,
  ConversationListItem,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Plus,
  MessageSquare,
  Send,
  Loader2,
  Sparkles,
  Phone,
  Mail,
  PanelRightOpen,
  PanelRightClose,
  Crown,
  Clock,
} from "lucide-react";
import { cn } from "@/lib/utils";

interface CallSummaryData {
  transcript?: string;
  summary?: string;
  outcome?: string;
  key_topics?: string[];
  duration?: number;
  recording_url?: string;
  timestamp: Date;
}

interface ConversationState {
  customerId: string | null;
  activeConversationId: string | null;
  currentAgent: string;
  messages: ModernChatMessageProps[];
  conversations: ConversationListItem[];
  frustrationLevel: number;
  isLoading: boolean;
}

// Extend message type to include conversation context
interface UnifiedMessage extends ModernChatMessageProps {
  conversationId?: string;
  channel?: string;
}

function formatDateTime(dateString: string): string {
  const date = new Date(dateString);
  return date.toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  });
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

function getChannelLabel(channel?: string) {
  switch (channel) {
    case "voice":
      return "Voice Call";
    case "email":
      return "Email";
    default:
      return "Chat";
  }
}

export default function ConversationsPage() {
  const { user } = useAuth();
  const scrollRef = React.useRef<HTMLDivElement>(null);
  const inputRef = React.useRef<HTMLTextAreaElement>(null);

  const [state, setState] = React.useState<ConversationState>({
    customerId: null,
    activeConversationId: null,
    currentAgent: "main_support",
    messages: [],
    conversations: [],
    frustrationLevel: 0,
    isLoading: false,
  });

  const [threadList, setThreadList] = React.useState<CustomerThreadItem[]>([]);
  const [listLoading, setListLoading] = React.useState(false);
  const [showNewConversation, setShowNewConversation] = React.useState(false);
  const [showCustomerPanel, setShowCustomerPanel] = React.useState(true);
  const [inputValue, setInputValue] = React.useState("");

  // Customer info states
  const [currentCustomerDetails, setCurrentCustomerDetails] = React.useState<CustomerDetails | null>(null);
  const [currentBookingPnr, setCurrentBookingPnr] = React.useState<string | null>(null);

  // New conversation form
  const [newCustomerInfo, setNewCustomerInfo] = React.useState({
    name: "",
    email: "",
    phone: "",
    loyaltyTier: "",
  });
  const [newBookingPnr, setNewBookingPnr] = React.useState("");

  // Call states
  const [callSummaries, setCallSummaries] = React.useState<CallSummaryData[]>([]);
  const [isVoiceCallActive, setIsVoiceCallActive] = React.useState(false);
  const [activeCallId, setActiveCallId] = React.useState<string | null>(null);
  const [callStatus, setCallStatus] = React.useState("connecting");
  const [isCallingCustomer, setIsCallingCustomer] = React.useState(false);

  // Delete confirmation
  const [deleteConfirmId, setDeleteConfirmId] = React.useState<string | null>(null);

  // Auto-scroll to bottom when messages change
  React.useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [state.messages, callSummaries]);

  // Load customer threads
  const loadCustomerThreads = React.useCallback(async () => {
    if (!user?.tenantId) return;
    setListLoading(true);
    try {
      const response = await conversationsApi.listCustomerThreads(user.tenantId);
      setThreadList(response.threads);
    } catch (error) {
      console.error("Failed to load customer threads:", error);
    } finally {
      setListLoading(false);
    }
  }, [user?.tenantId]);

  React.useEffect(() => {
    loadCustomerThreads();
  }, [loadCustomerThreads]);

  // Load customer thread history (all conversations and messages)
  const loadCustomerHistory = async (customerId: string) => {
    setState((prev) => ({ ...prev, isLoading: true }));
    try {
      const history = await conversationsApi.getCustomerThreadHistory(customerId);

      // Build unified message list with channel markers
      const unifiedMessages: UnifiedMessage[] = [];
      let currentConversationId: string | null = null;

      for (const msg of history.messages) {
        // Find which conversation this message belongs to
        const msgConv = history.conversations.find((c) => {
          // Messages are sorted chronologically, so we match by checking if the message time is within conversation timeframe
          const msgTime = new Date(msg.created_at).getTime();
          const startTime = new Date(c.started_at).getTime();
          const endTime = c.ended_at ? new Date(c.ended_at).getTime() : Date.now();
          return msgTime >= startTime && msgTime <= endTime;
        }) || history.conversations[0];

        // Insert channel separator if conversation changes
        if (msgConv && msgConv.id !== currentConversationId) {
          currentConversationId = msgConv.id;
          unifiedMessages.push({
            role: "system" as const,
            content: `${getChannelLabel(msgConv.channel)} - ${formatDateTime(msgConv.started_at)}`,
            timestamp: msgConv.started_at,
            conversationId: msgConv.id,
            channel: msgConv.channel,
          });
        }

        unifiedMessages.push({
          role: msg.role as "customer" | "agent" | "system",
          content: msg.content,
          agentType: msg.agent_type || undefined,
          timestamp: msg.created_at,
          toolCalls: msg.tools_called || undefined,
          conversationId: msgConv?.id,
          channel: msgConv?.channel,
        });
      }

      // Find the most recent active conversation
      const activeConv = history.conversations.find((c) => c.status === "active") || history.conversations[0];

      setState({
        customerId: history.customer_id,
        activeConversationId: activeConv?.id || null,
        currentAgent: activeConv?.current_agent || "main_support",
        messages: unifiedMessages,
        conversations: history.conversations,
        frustrationLevel: 0,
        isLoading: false,
      });

      setCurrentCustomerDetails(history.customer || null);
      setCurrentBookingPnr(null); // Will be updated from conversation if needed
      setShowNewConversation(false);
      setCallSummaries([]);
    } catch (error) {
      console.error("Failed to load customer history:", error);
      setState((prev) => ({ ...prev, isLoading: false }));
    }
  };

  // Start new conversation
  const startNewConversation = async () => {
    if (!user?.tenantId) return;
    setState((prev) => ({ ...prev, isLoading: true }));

    try {
      const customer = newCustomerInfo.name
        ? {
            name: newCustomerInfo.name || undefined,
            email: newCustomerInfo.email || undefined,
            phone: newCustomerInfo.phone || undefined,
            loyalty_tier: newCustomerInfo.loyaltyTier || undefined,
            is_vip: ["platinum", "diamond"].includes(newCustomerInfo.loyaltyTier),
          }
        : undefined;

      const response = await conversationsApi.create({
        tenant_id: user.tenantId,
        customer,
        booking_pnr: newBookingPnr || undefined,
      });

      setState({
        customerId: null,
        activeConversationId: response.conversation_id,
        currentAgent: response.current_agent,
        messages: [],
        conversations: [],
        frustrationLevel: 0,
        isLoading: false,
      });

      setCurrentCustomerDetails(customer ? {
        id: null,
        name: customer.name || null,
        email: customer.email || null,
        phone: customer.phone || null,
        loyalty_tier: customer.loyalty_tier || null,
        loyalty_number: null,
        is_vip: customer.is_vip || false,
      } : null);
      setCurrentBookingPnr(newBookingPnr || null);
      setShowNewConversation(false);
      setCallSummaries([]);
      loadCustomerThreads();

      // Reset form
      setNewCustomerInfo({ name: "", email: "", phone: "", loyaltyTier: "" });
      setNewBookingPnr("");
    } catch (error) {
      console.error("Failed to start conversation:", error);
      setState((prev) => ({ ...prev, isLoading: false }));
    }
  };

  // Send message
  const sendMessage = async () => {
    const content = inputValue.trim();
    if (!content || !state.activeConversationId) return;

    // Clear input immediately
    setInputValue("");

    // Add user message
    const userMessage: ModernChatMessageProps = {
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
        state.activeConversationId,
        content
      );

      const agentMessage: ModernChatMessageProps = {
        role: "agent",
        content: response.content,
        agentType: response.agent_type,
        timestamp: new Date().toISOString(),
        toolCalls: response.tool_calls,
      };

      // Handle handoff
      if (response.handoff_to) {
        const systemMessage: ModernChatMessageProps = {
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

      // Handle escalation
      if (response.escalated_to_human) {
        const escalationMessage: ModernChatMessageProps = {
          role: "system",
          content: `Escalated to human agent. Ticket: ${response.escalation_ticket_id}`,
          timestamp: new Date().toISOString(),
        };
        setState((prev) => ({
          ...prev,
          messages: [...prev.messages, escalationMessage],
        }));
      }

      loadCustomerThreads();
    } catch (error) {
      console.error("Failed to send message:", error);
      const errorMessage: ModernChatMessageProps = {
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

  // Handle keyboard submit
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  // Delete customer thread (all conversations)
  const deleteCustomerThread = async (customerId: string) => {
    // For now, just log - in production you'd delete all conversations for this customer
    console.log("Delete all conversations for customer:", customerId);
    setDeleteConfirmId(null);
    // TODO: Implement backend endpoint to delete all conversations for a customer
  };

  // Save customer updates
  const saveCustomerUpdates = async (data: {
    name?: string;
    email?: string;
    phone?: string;
    loyaltyTier?: string;
    bookingPnr?: string;
  }) => {
    if (!state.activeConversationId) return;

    await conversationsApi.updateConversationCustomer(state.activeConversationId, {
      name: data.name || undefined,
      email: data.email || undefined,
      phone: data.phone || undefined,
      loyalty_tier: data.loyaltyTier || undefined,
      booking_pnr: data.bookingPnr || undefined,
    });

    setCurrentCustomerDetails({
      id: currentCustomerDetails?.id || null,
      name: data.name || null,
      email: data.email || null,
      phone: data.phone || null,
      loyalty_tier: data.loyaltyTier || null,
      loyalty_number: currentCustomerDetails?.loyalty_number || null,
      is_vip: ["platinum", "diamond"].includes(data.loyaltyTier || ""),
    });
    setCurrentBookingPnr(data.bookingPnr || null);
    await loadCustomerThreads();
  };

  // Voice call handlers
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
    setActiveCallId(null);
    setCallStatus("connecting");

    if (callData && (callData.transcript || callData.summary)) {
      setCallSummaries((prev) => [...prev, { ...callData, timestamp: new Date() }]);
    }
  }, []);

  const initiateOutboundCall = async () => {
    const phoneNumber = currentCustomerDetails?.phone;
    if (!phoneNumber) return;

    setIsCallingCustomer(true);
    try {
      const result = await voiceApi.initiateOutboundCall({
        phone_number: phoneNumber,
        reason: "proactive_support",
        context: {
          customer_name: currentCustomerDetails?.name || undefined,
          booking_pnr: currentBookingPnr || undefined,
          airline: "SkyWay Airlines",
        },
        tenant_id: user?.tenantId,
      });

      setActiveCallId(result.call_id);
      setIsVoiceCallActive(true);
      setCallStatus("connecting");

      // Add system message
      setState((prev) => ({
        ...prev,
        messages: [
          ...prev.messages,
          {
            role: "system" as const,
            content: `Calling ${currentCustomerDetails?.name || "customer"}...`,
            timestamp: new Date().toISOString(),
          },
        ],
      }));
    } catch (error) {
      console.error("Failed to initiate call:", error);
    } finally {
      setIsCallingCustomer(false);
    }
  };

  // Reset to show new conversation form
  const showNewConversationForm = () => {
    setState({
      customerId: null,
      activeConversationId: null,
      currentAgent: "main_support",
      messages: [],
      conversations: [],
      frustrationLevel: 0,
      isLoading: false,
    });
    setCurrentCustomerDetails(null);
    setCurrentBookingPnr(null);
    setCallSummaries([]);
    setShowNewConversation(true);
  };

  const isVip = ["platinum", "diamond"].includes(
    currentCustomerDetails?.loyalty_tier || newCustomerInfo.loyaltyTier || ""
  );

  // Render a channel separator in the message list
  const renderChannelSeparator = (message: UnifiedMessage) => {
    const isChannelMarker = message.role === "system" && message.channel;
    if (!isChannelMarker) return null;

    return (
      <div className="flex items-center gap-3 my-4 px-4">
        <div className="flex-1 h-px bg-slate-200 dark:bg-slate-700" />
        <div className={cn(
          "flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium",
          message.channel === "voice"
            ? "bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400"
            : message.channel === "email"
            ? "bg-purple-100 text-purple-700 dark:bg-purple-900/30 dark:text-purple-400"
            : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-400"
        )}>
          {getChannelIcon(message.channel)}
          <span>{message.content}</span>
        </div>
        <div className="flex-1 h-px bg-slate-200 dark:bg-slate-700" />
      </div>
    );
  };

  return (
    <div className="flex h-[calc(100vh-64px)] bg-slate-100 dark:bg-slate-950">
      {/* Sidebar - Customer Threads */}
      <CustomerThreadSidebar
        threads={threadList}
        selectedCustomerId={state.customerId}
        onSelectCustomer={loadCustomerHistory}
        onNewConversation={showNewConversationForm}
        onDeleteThread={(id) => {
          if (deleteConfirmId === id) {
            deleteCustomerThread(id);
          } else {
            setDeleteConfirmId(id);
          }
        }}
        onRefresh={loadCustomerThreads}
        isLoading={listLoading}
      />

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Voice Call Banner */}
        <VoiceCallBanner
          isActive={isVoiceCallActive}
          customerName={currentCustomerDetails?.name}
          callStatus={callStatus}
          onEndCall={() => {
            if (activeCallId) {
              voiceApi.endCall(activeCallId).catch(console.error);
            }
            handleVoiceCallEnd();
          }}
        />

        {showNewConversation ? (
          // New Conversation Form
          <div className="flex-1 flex items-center justify-center p-8">
            <div className="w-full max-w-lg">
              <div className="text-center mb-8">
                <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center mx-auto mb-4 shadow-lg">
                  <Sparkles className="h-8 w-8 text-white" />
                </div>
                <h2 className="text-2xl font-bold text-slate-900 dark:text-slate-100">
                  Start New Conversation
                </h2>
                <p className="text-slate-500 dark:text-slate-400 mt-2">
                  Enter customer details to begin
                </p>
              </div>

              <div className="bg-white dark:bg-slate-900 rounded-2xl shadow-xl p-6 space-y-4">
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <Label className="text-sm text-slate-600 dark:text-slate-400">Name</Label>
                    <Input
                      placeholder="John Doe"
                      value={newCustomerInfo.name}
                      onChange={(e) =>
                        setNewCustomerInfo((p) => ({ ...p, name: e.target.value }))
                      }
                      className="mt-1"
                    />
                  </div>
                  <div>
                    <Label className="text-sm text-slate-600 dark:text-slate-400">Phone</Label>
                    <Input
                      placeholder="+1 234 567 8900"
                      value={newCustomerInfo.phone}
                      onChange={(e) =>
                        setNewCustomerInfo((p) => ({ ...p, phone: e.target.value }))
                      }
                      className="mt-1"
                    />
                  </div>
                </div>

                <div>
                  <Label className="text-sm text-slate-600 dark:text-slate-400">Email</Label>
                  <Input
                    type="email"
                    placeholder="john@example.com"
                    value={newCustomerInfo.email}
                    onChange={(e) =>
                      setNewCustomerInfo((p) => ({ ...p, email: e.target.value }))
                    }
                    className="mt-1"
                  />
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <Label className="text-sm text-slate-600 dark:text-slate-400">
                      Loyalty Tier
                    </Label>
                    <select
                      value={newCustomerInfo.loyaltyTier}
                      onChange={(e) =>
                        setNewCustomerInfo((p) => ({ ...p, loyaltyTier: e.target.value }))
                      }
                      className="mt-1 flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                    >
                      <option value="">None</option>
                      <option value="bronze">Bronze</option>
                      <option value="silver">Silver</option>
                      <option value="gold">Gold</option>
                      <option value="platinum">Platinum</option>
                      <option value="diamond">Diamond</option>
                    </select>
                  </div>
                  <div>
                    <Label className="text-sm text-slate-600 dark:text-slate-400">
                      Booking PNR
                    </Label>
                    <Input
                      placeholder="ABC123"
                      value={newBookingPnr}
                      onChange={(e) => setNewBookingPnr(e.target.value.toUpperCase())}
                      className="mt-1 font-mono"
                    />
                  </div>
                </div>

                {isVip && (
                  <div className="flex items-center gap-2 p-3 bg-gradient-to-r from-amber-50 to-yellow-50 dark:from-amber-950/50 dark:to-yellow-950/50 rounded-lg">
                    <Crown className="h-5 w-5 text-amber-500" />
                    <span className="text-sm font-medium text-amber-700 dark:text-amber-300">
                      VIP Customer - Priority Support
                    </span>
                  </div>
                )}

                <Button
                  className="w-full bg-indigo-600 hover:bg-indigo-700 h-11"
                  onClick={startNewConversation}
                  disabled={state.isLoading}
                >
                  {state.isLoading ? (
                    <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                  ) : (
                    <Plus className="h-4 w-4 mr-2" />
                  )}
                  Start Conversation
                </Button>
              </div>
            </div>
          </div>
        ) : state.customerId || state.activeConversationId ? (
          // Chat Interface
          <div className="flex-1 flex min-h-0">
            {/* Chat Area */}
            <div className="flex-1 flex flex-col bg-white dark:bg-slate-900">
              {/* Chat Header */}
              <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200 dark:border-slate-800">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center">
                    <MessageSquare className="h-5 w-5 text-white" />
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="font-semibold text-slate-900 dark:text-slate-100">
                        {currentCustomerDetails?.name || "Customer"}
                      </h3>
                      {isVip && (
                        <Crown className="h-4 w-4 text-amber-500" />
                      )}
                    </div>
                    <div className="flex items-center gap-2 text-sm text-slate-500">
                      <span>{state.currentAgent.replace("_", " ")}</span>
                      {state.conversations.length > 1 && (
                        <>
                          <span>|</span>
                          <span className="flex items-center gap-1">
                            <Clock className="h-3 w-3" />
                            {state.conversations.length} interactions
                          </span>
                        </>
                      )}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  {/* Voice Call Button */}
                  <VoiceCallButton
                    size="sm"
                    onCallStart={handleVoiceCallStart}
                    onCallEnd={handleVoiceCallEnd}
                    onOutboundCallStart={(callId) => {
                      setActiveCallId(callId);
                      setIsVoiceCallActive(true);
                    }}
                    customerPhone={currentCustomerDetails?.phone}
                    customerName={currentCustomerDetails?.name}
                    bookingPnr={currentBookingPnr}
                    tenantId={user?.tenantId}
                  />

                  {/* Frustration Indicator */}
                  {state.frustrationLevel > 0 && (
                    <Badge
                      className={cn(
                        "ml-2",
                        state.frustrationLevel >= 0.7
                          ? "bg-red-100 text-red-700"
                          : state.frustrationLevel >= 0.4
                          ? "bg-amber-100 text-amber-700"
                          : "bg-slate-100 text-slate-700"
                      )}
                    >
                      {Math.round(state.frustrationLevel * 100)}% Frustration
                    </Badge>
                  )}

                  {/* Toggle Customer Panel */}
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => setShowCustomerPanel(!showCustomerPanel)}
                    className="ml-2"
                  >
                    {showCustomerPanel ? (
                      <PanelRightClose className="h-5 w-5" />
                    ) : (
                      <PanelRightOpen className="h-5 w-5" />
                    )}
                  </Button>
                </div>
              </div>

              {/* Messages */}
              <ScrollArea className="flex-1 p-6" ref={scrollRef}>
                {state.messages.length === 0 && callSummaries.length === 0 ? (
                  <div className="flex flex-col items-center justify-center h-full text-center">
                    <div className="w-16 h-16 rounded-2xl bg-slate-100 dark:bg-slate-800 flex items-center justify-center mb-4">
                      <MessageSquare className="h-8 w-8 text-slate-400" />
                    </div>
                    <p className="text-slate-600 dark:text-slate-400 font-medium">
                      No messages yet
                    </p>
                    <p className="text-sm text-slate-500 mt-1">
                      Send a message to start the conversation
                    </p>
                  </div>
                ) : (
                  <>
                    {state.messages.map((message, index) => {
                      const unifiedMessage = message as UnifiedMessage;

                      // Render channel separator for system messages that mark channel changes
                      if (unifiedMessage.channel && unifiedMessage.role === "system") {
                        return (
                          <React.Fragment key={index}>
                            {renderChannelSeparator(unifiedMessage)}
                          </React.Fragment>
                        );
                      }

                      return <ModernChatMessage key={index} {...message} />;
                    })}
                    {state.isLoading && (
                      <ModernChatMessage
                        role="agent"
                        content=""
                        isLoading
                        agentType={state.currentAgent}
                      />
                    )}
                  </>
                )}
              </ScrollArea>

              {/* Input Area */}
              <div className="p-4 border-t border-slate-200 dark:border-slate-800">
                <div className="flex gap-3">
                  <div className="flex-1 relative">
                    <textarea
                      ref={inputRef}
                      value={inputValue}
                      onChange={(e) => setInputValue(e.target.value)}
                      onKeyDown={handleKeyDown}
                      placeholder="Type your message..."
                      rows={1}
                      className="w-full resize-none rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                      disabled={state.isLoading}
                    />
                  </div>
                  <Button
                    onClick={sendMessage}
                    disabled={!inputValue.trim() || state.isLoading}
                    className="bg-indigo-600 hover:bg-indigo-700 h-12 w-12 rounded-xl shrink-0"
                  >
                    {state.isLoading ? (
                      <Loader2 className="h-5 w-5 animate-spin" />
                    ) : (
                      <Send className="h-5 w-5" />
                    )}
                  </Button>
                </div>
              </div>
            </div>

            {/* Customer Panel */}
            {showCustomerPanel && (
              <CustomerPanel
                customer={currentCustomerDetails}
                bookingPnr={currentBookingPnr}
                callSummaries={callSummaries}
                onSave={saveCustomerUpdates}
                onCall={initiateOutboundCall}
                isCallActive={isVoiceCallActive}
                isCallingCustomer={isCallingCustomer}
              />
            )}
          </div>
        ) : (
          // Empty State
          <div className="flex-1 flex items-center justify-center">
            <div className="text-center">
              <div className="w-20 h-20 rounded-2xl bg-slate-100 dark:bg-slate-800 flex items-center justify-center mx-auto mb-4">
                <MessageSquare className="h-10 w-10 text-slate-400" />
              </div>
              <h3 className="text-xl font-semibold text-slate-900 dark:text-slate-100">
                Select a Customer
              </h3>
              <p className="text-slate-500 mt-2 max-w-sm">
                Choose a customer from the list to view their complete interaction history across all channels
              </p>
              <Button
                onClick={showNewConversationForm}
                className="mt-6 bg-indigo-600 hover:bg-indigo-700"
              >
                <Plus className="h-4 w-4 mr-2" />
                New Conversation
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
