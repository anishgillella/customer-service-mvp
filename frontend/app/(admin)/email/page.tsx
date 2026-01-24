"use client";

import * as React from "react";
import {
  emailApi,
  EmailConversation,
  EmailConversationListItem,
  EmailMessage,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import {
  Plus,
  RefreshCw,
  Mail,
  Clock,
  User,
  ChevronRight,
  Send,
  CheckCircle,
  AlertCircle,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";

interface ConversationState {
  conversation: EmailConversation | null;
  isLoading: boolean;
  isSending: boolean;
}

export default function EmailPage() {
  const { user } = useAuth();
  const [state, setState] = React.useState<ConversationState>({
    conversation: null,
    isLoading: false,
    isSending: false,
  });

  const [conversationList, setConversationList] = React.useState<
    EmailConversationListItem[]
  >([]);
  const [listLoading, setListLoading] = React.useState(false);

  const [showNewConversation, setShowNewConversation] = React.useState(false);
  const [newConversationForm, setNewConversationForm] = React.useState({
    recipientEmail: "",
    customerName: "",
    initialPrompt: "",
  });

  const [replyContent, setReplyContent] = React.useState("");
  const [emailStatus, setEmailStatus] = React.useState<{
    type: "success" | "error" | null;
    message: string;
  }>({ type: null, message: "" });

  const messagesEndRef = React.useRef<HTMLDivElement>(null);

  // Load conversation list
  const loadConversations = React.useCallback(async () => {
    if (!user?.tenantId) return;

    setListLoading(true);
    try {
      const conversations = await emailApi.listConversations(user.tenantId);
      setConversationList(conversations);
    } catch (error) {
      console.error("Failed to load email conversations:", error);
    } finally {
      setListLoading(false);
    }
  }, [user?.tenantId]);

  React.useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  // Auto-scroll to latest message
  React.useEffect(() => {
    if (messagesEndRef.current) {
      messagesEndRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [state.conversation?.messages]);

  // Load a specific conversation
  const loadConversation = async (conversationId: string) => {
    setState((prev) => ({ ...prev, isLoading: true }));

    try {
      const conversation = await emailApi.getConversation(conversationId);
      setState({
        conversation,
        isLoading: false,
        isSending: false,
      });
      setShowNewConversation(false);
    } catch (error) {
      console.error("Failed to load conversation:", error);
      setState((prev) => ({ ...prev, isLoading: false }));
    }
  };

  // Start a new conversation
  const startConversation = async () => {
    if (!user?.tenantId) return;
    if (!newConversationForm.recipientEmail || !newConversationForm.initialPrompt) {
      setEmailStatus({
        type: "error",
        message: "Please fill in email and initial message",
      });
      return;
    }

    setState((prev) => ({ ...prev, isLoading: true }));
    setEmailStatus({ type: null, message: "" });

    try {
      const result = await emailApi.startConversation({
        recipient_email: newConversationForm.recipientEmail,
        initial_prompt: newConversationForm.initialPrompt,
        tenant_id: user.tenantId,
        customer_name: newConversationForm.customerName || undefined,
      });

      setEmailStatus({
        type: "success",
        message: `Email sent! Check ${newConversationForm.recipientEmail}`,
      });

      // Load the new conversation
      await loadConversation(result.conversation_id);

      // Reset form
      setNewConversationForm({
        recipientEmail: "",
        customerName: "",
        initialPrompt: "",
      });

      // Refresh list
      loadConversations();
    } catch (error) {
      console.error("Failed to start conversation:", error);
      setEmailStatus({
        type: "error",
        message: "Failed to start conversation. Check console for details.",
      });
      setState((prev) => ({ ...prev, isLoading: false }));
    }
  };

  // Send a reply
  const sendReply = async () => {
    if (!state.conversation || !replyContent.trim()) return;

    setState((prev) => ({ ...prev, isSending: true }));
    setEmailStatus({ type: null, message: "" });

    try {
      const result = await emailApi.sendReply(
        state.conversation.conversation_id,
        replyContent
      );

      setEmailStatus({
        type: "success",
        message: "Reply sent! AI response sent to your email.",
      });

      // Reload conversation to see new messages
      await loadConversation(state.conversation.conversation_id);

      setReplyContent("");
      loadConversations();
    } catch (error) {
      console.error("Failed to send reply:", error);
      setEmailStatus({
        type: "error",
        message: "Failed to send reply. Check console for details.",
      });
      setState((prev) => ({ ...prev, isSending: false }));
    }
  };

  const resetToNewConversation = () => {
    setState({
      conversation: null,
      isLoading: false,
      isSending: false,
    });
    setShowNewConversation(true);
    setEmailStatus({ type: null, message: "" });
  };

  const formatTime = (dateString: string | undefined) => {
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

  const stripHtml = (html: string) => {
    const doc = new DOMParser().parseFromString(html, "text/html");
    return doc.body.textContent || "";
  };

  return (
    <div className="flex h-[calc(100vh-120px)] gap-6">
      {/* Conversation List Sidebar */}
      <Card className="w-80 flex flex-col shrink-0">
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between">
            <CardTitle className="text-lg flex items-center gap-2">
              <Mail className="h-5 w-5" />
              Email Conversations
            </CardTitle>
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
                  <Mail className="h-8 w-8 mx-auto mb-2 opacity-50" />
                  <p className="text-sm">No email conversations yet</p>
                  <Button
                    variant="outline"
                    size="sm"
                    className="mt-2"
                    onClick={resetToNewConversation}
                  >
                    Start one
                  </Button>
                </div>
              )}

              {conversationList.map((conv) => (
                <button
                  key={conv.id}
                  onClick={() => loadConversation(conv.id)}
                  className={cn(
                    "w-full text-left p-3 rounded-lg border transition-colors hover:bg-accent",
                    state.conversation?.conversation_id === conv.id
                      ? "bg-accent border-primary"
                      : "border-transparent"
                  )}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <User className="h-3 w-3 text-muted-foreground shrink-0" />
                        <span className="font-medium text-sm truncate">
                          {conv.customer_name || conv.recipient_email || "Unknown"}
                        </span>
                      </div>
                      {conv.subject && (
                        <p className="text-xs text-muted-foreground mt-1 truncate">
                          {conv.subject}
                        </p>
                      )}
                    </div>
                    <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
                  </div>
                  <div className="flex items-center justify-between mt-2">
                    <div className="flex items-center gap-1 text-xs text-muted-foreground">
                      <Clock className="h-3 w-3" />
                      {formatTime(conv.created_at)}
                    </div>
                    <div className="flex items-center gap-1">
                      <Badge
                        variant={conv.status === "active" ? "default" : "secondary"}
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
        {showNewConversation || (!state.conversation && conversationList.length === 0) ? (
          // New Conversation Form
          <Card className="flex-1">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Mail className="h-5 w-5" />
                Start New Email Conversation
              </CardTitle>
              <p className="text-sm text-muted-foreground">
                The AI will generate a response and send a real email to your inbox.
                You can then reply here and see the full conversation.
              </p>
            </CardHeader>
            <CardContent>
              <div className="max-w-xl space-y-6">
                {/* Status Message */}
                {emailStatus.type && (
                  <div
                    className={cn(
                      "flex items-center gap-2 p-3 rounded-lg",
                      emailStatus.type === "success"
                        ? "bg-green-50 text-green-700 dark:bg-green-950 dark:text-green-300"
                        : "bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-300"
                    )}
                  >
                    {emailStatus.type === "success" ? (
                      <CheckCircle className="h-4 w-4" />
                    ) : (
                      <AlertCircle className="h-4 w-4" />
                    )}
                    <span className="text-sm">{emailStatus.message}</span>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="ml-auto h-6 w-6"
                      onClick={() => setEmailStatus({ type: null, message: "" })}
                    >
                      <X className="h-3 w-3" />
                    </Button>
                  </div>
                )}

                <div className="space-y-2">
                  <Label htmlFor="email">Your Email (to receive AI responses)</Label>
                  <Input
                    id="email"
                    type="email"
                    placeholder="your.email@gmail.com"
                    value={newConversationForm.recipientEmail}
                    onChange={(e) =>
                      setNewConversationForm((prev) => ({
                        ...prev,
                        recipientEmail: e.target.value,
                      }))
                    }
                  />
                  <p className="text-xs text-muted-foreground">
                    Real emails will be sent here. Use your personal email to test.
                  </p>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="name">Customer Name (optional)</Label>
                  <Input
                    id="name"
                    placeholder="John Doe"
                    value={newConversationForm.customerName}
                    onChange={(e) =>
                      setNewConversationForm((prev) => ({
                        ...prev,
                        customerName: e.target.value,
                      }))
                    }
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="prompt">
                    Initial Customer Message (what you want to ask about)
                  </Label>
                  <Textarea
                    id="prompt"
                    placeholder="I need help with my flight booking ABC123. I want to change my seat to a window seat."
                    value={newConversationForm.initialPrompt}
                    onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) =>
                      setNewConversationForm((prev) => ({
                        ...prev,
                        initialPrompt: e.target.value,
                      }))
                    }
                    rows={4}
                  />
                  <p className="text-xs text-muted-foreground">
                    This is what the "customer" is asking. The AI will respond to this.
                  </p>
                </div>

                <Button
                  className="w-full"
                  onClick={startConversation}
                  disabled={state.isLoading}
                >
                  {state.isLoading ? (
                    <>
                      <RefreshCw className="mr-2 h-4 w-4 animate-spin" />
                      Starting conversation...
                    </>
                  ) : (
                    <>
                      <Send className="mr-2 h-4 w-4" />
                      Start Conversation & Send Email
                    </>
                  )}
                </Button>
              </div>
            </CardContent>
          </Card>
        ) : state.conversation ? (
          // Conversation View
          <Card className="flex-1 flex flex-col">
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle className="text-lg">
                    {state.conversation.subject || "Email Conversation"}
                  </CardTitle>
                  <p className="text-sm text-muted-foreground">
                    {state.conversation.recipient_email}
                  </p>
                </div>
                <Badge
                  variant={
                    state.conversation.status === "active" ? "default" : "secondary"
                  }
                >
                  {state.conversation.status}
                </Badge>
              </div>
            </CardHeader>

            <Separator />

            {/* Messages */}
            <CardContent className="flex-1 overflow-hidden p-0">
              <ScrollArea className="h-full">
                <div className="p-4 space-y-4">
                  {state.conversation.messages.map((msg, idx) => (
                    <div
                      key={msg.id || idx}
                      className={cn(
                        "flex",
                        msg.role === "customer" ? "justify-end" : "justify-start"
                      )}
                    >
                      <div
                        className={cn(
                          "max-w-[80%] rounded-lg p-4",
                          msg.role === "customer"
                            ? "bg-primary text-primary-foreground"
                            : "bg-muted"
                        )}
                      >
                        <div className="flex items-center gap-2 mb-1">
                          <span className="text-xs font-medium">
                            {msg.role === "customer" ? "You (Customer)" : "AI Agent"}
                          </span>
                          {msg.created_at && (
                            <span className="text-xs opacity-70">
                              {new Date(msg.created_at).toLocaleTimeString()}
                            </span>
                          )}
                        </div>
                        <div className="text-sm whitespace-pre-wrap">
                          {msg.content.includes("<") ? stripHtml(msg.content) : msg.content}
                        </div>
                        {msg.role === "agent" && (
                          <div className="mt-2 text-xs opacity-70 flex items-center gap-1">
                            <CheckCircle className="h-3 w-3" />
                            Sent to your email
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                  <div ref={messagesEndRef} />
                </div>
              </ScrollArea>
            </CardContent>

            <Separator />

            {/* Reply Input */}
            <div className="p-4">
              {/* Status Message */}
              {emailStatus.type && (
                <div
                  className={cn(
                    "flex items-center gap-2 p-2 rounded-lg mb-3",
                    emailStatus.type === "success"
                      ? "bg-green-50 text-green-700 dark:bg-green-950 dark:text-green-300"
                      : "bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-300"
                  )}
                >
                  {emailStatus.type === "success" ? (
                    <CheckCircle className="h-4 w-4" />
                  ) : (
                    <AlertCircle className="h-4 w-4" />
                  )}
                  <span className="text-sm">{emailStatus.message}</span>
                </div>
              )}

              <div className="flex gap-2">
                <Textarea
                  placeholder="Type your reply as the customer..."
                  value={replyContent}
                  onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) => setReplyContent(e.target.value)}
                  rows={2}
                  className="flex-1 resize-none"
                  onKeyDown={(e: React.KeyboardEvent<HTMLTextAreaElement>) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      sendReply();
                    }
                  }}
                />
                <Button
                  onClick={sendReply}
                  disabled={state.isSending || !replyContent.trim()}
                  className="self-end"
                >
                  {state.isSending ? (
                    <RefreshCw className="h-4 w-4 animate-spin" />
                  ) : (
                    <Send className="h-4 w-4" />
                  )}
                </Button>
              </div>
              <p className="text-xs text-muted-foreground mt-2">
                Press Enter to send. The AI will respond and send a real email to your inbox.
              </p>
            </div>
          </Card>
        ) : (
          // Empty State
          <Card className="flex-1 flex items-center justify-center">
            <div className="text-center text-muted-foreground">
              <Mail className="h-16 w-16 mx-auto mb-4 opacity-50" />
              <p className="text-lg font-medium">Select an Email Conversation</p>
              <p className="text-sm mt-1">
                Choose a conversation from the list or start a new one
              </p>
              <Button
                className="mt-4"
                variant="outline"
                onClick={resetToNewConversation}
              >
                <Plus className="mr-2 h-4 w-4" />
                New Email Conversation
              </Button>
            </div>
          </Card>
        )}
      </div>
    </div>
  );
}
