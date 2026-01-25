"use client";

import * as React from "react";
import { ConversationSidebar } from "@/components/chat/conversation-sidebar";
import { ModernChatMessage, ModernChatMessageProps } from "@/components/chat/modern-chat-message";
import { CustomerPanel } from "@/components/chat/customer-panel";
import { VoiceCallBanner } from "@/components/chat/voice-call-banner";
import { VoiceCallButton } from "@/components/chat/voice-call-button";
import {
  conversationsApi,
  voiceApi,
  MessageResponse,
  ConversationListItem,
  CustomerDetails,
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
  PanelRightOpen,
  PanelRightClose,
  Crown,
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
  conversationId: string | null;
  currentAgent: string;
  messages: ModernChatMessageProps[];
  frustrationLevel: number;
  isLoading: boolean;
}

export default function ConversationsPage() {
  const { user } = useAuth();
  const scrollRef = React.useRef<HTMLDivElement>(null);
  const inputRef = React.useRef<HTMLTextAreaElement>(null);

  const [state, setState] = React.useState<ConversationState>({
    conversationId: null,
    currentAgent: "main_support",
    messages: [],
    frustrationLevel: 0,
    isLoading: false,
  });

  const [conversationList, setConversationList] = React.useState<ConversationListItem[]>([]);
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

  // Load conversations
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
      const messages: ModernChatMessageProps[] = history.messages.map((msg) => ({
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

      setCurrentCustomerDetails(history.customer || null);
      setCurrentBookingPnr(history.booking_pnr || null);
      setShowNewConversation(false);
      setCallSummaries([]); // Reset call summaries for new conversation
    } catch (error) {
      console.error("Failed to load conversation history:", error);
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
        conversationId: response.conversation_id,
        currentAgent: response.current_agent,
        messages: [],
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
      loadConversations();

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
    if (!content || !state.conversationId) return;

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
        state.conversationId,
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

      loadConversations();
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

  // Delete conversation
  const deleteConversation = async (conversationId: string) => {
    try {
      await conversationsApi.delete(conversationId);
      await loadConversations();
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
    }
  };

  // Save customer updates
  const saveCustomerUpdates = async (data: {
    name?: string;
    email?: string;
    phone?: string;
    loyaltyTier?: string;
    bookingPnr?: string;
  }) => {
    if (!state.conversationId) return;

    await conversationsApi.updateConversationCustomer(state.conversationId, {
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
    await loadConversations();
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
      conversationId: null,
      currentAgent: "main_support",
      messages: [],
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

  return (
    <div className="flex h-[calc(100vh-64px)] bg-slate-100 dark:bg-slate-950">
      {/* Sidebar */}
      <ConversationSidebar
        conversations={conversationList}
        selectedId={state.conversationId}
        onSelect={loadConversationHistory}
        onNewConversation={showNewConversationForm}
        onDelete={(id) => {
          if (deleteConfirmId === id) {
            deleteConversation(id);
          } else {
            setDeleteConfirmId(id);
          }
        }}
        onRefresh={loadConversations}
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
        ) : state.conversationId ? (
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
                    <h3 className="font-semibold text-slate-900 dark:text-slate-100">
                      {currentCustomerDetails?.name || "Conversation"}
                    </h3>
                    <p className="text-sm text-slate-500">
                      {state.currentAgent.replace("_", " ")}
                    </p>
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
                    {state.messages.map((message, index) => (
                      <ModernChatMessage key={index} {...message} />
                    ))}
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
                Select a Conversation
              </h3>
              <p className="text-slate-500 mt-2 max-w-sm">
                Choose a conversation from the list or start a new one to begin chatting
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
