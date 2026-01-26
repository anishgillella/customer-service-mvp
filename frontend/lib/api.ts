/**
 * API client for backend communication.
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "";

interface ApiOptions extends RequestInit {
  token?: string;
}

class ApiError extends Error {
  constructor(
    public status: number,
    public statusText: string,
    public data?: unknown
  ) {
    super(`API Error: ${status} ${statusText}`);
    this.name = "ApiError";
  }
}

async function apiRequest<T>(
  endpoint: string,
  options: ApiOptions = {}
): Promise<T> {
  const { token, ...fetchOptions } = options;

  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...fetchOptions,
    headers,
  });

  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new ApiError(response.status, response.statusText, data);
  }

  return response.json();
}

// Auth API
export const authApi = {
  login: (email: string, password: string, rememberMe = false) =>
    apiRequest<{
      access_token: string;
      refresh_token: string;
      token_type: string;
      expires_in: number;
    }>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password, remember_me: rememberMe }),
    }),

  refresh: (refreshToken: string) =>
    apiRequest<{
      access_token: string;
      refresh_token: string;
      token_type: string;
      expires_in: number;
    }>("/api/v1/auth/refresh", {
      method: "POST",
      body: JSON.stringify({ refresh_token: refreshToken }),
    }),

  logout: (token: string) =>
    apiRequest<{ message: string }>("/api/v1/auth/logout", {
      method: "POST",
      token,
    }),

  me: (token: string) =>
    apiRequest<{
      id: string;
      tenant_id: string;
      email: string;
      name: string;
      role: string;
      is_active: boolean;
      email_verified: boolean;
      last_login_at: string | null;
      tenant_name: string;
      tenant_slug: string;
    }>("/api/v1/auth/me", { token }),

  changePassword: (
    token: string,
    currentPassword: string,
    newPassword: string
  ) =>
    apiRequest<{ message: string }>("/api/v1/auth/change-password", {
      method: "POST",
      token,
      body: JSON.stringify({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    }),
};

// Tenants API
export const tenantsApi = {
  list: (token: string, skip = 0, limit = 50) =>
    apiRequest<{
      tenants: Array<{
        id: string;
        name: string;
        slug: string;
        type: string;
        status: string;
        config: Record<string, unknown>;
        created_at: string;
        updated_at: string;
      }>;
      total: number;
    }>(`/api/v1/tenants?skip=${skip}&limit=${limit}`, { token }),

  get: (token: string, tenantId: string) =>
    apiRequest<{
      id: string;
      name: string;
      slug: string;
      type: string;
      status: string;
      config: Record<string, unknown>;
      created_at: string;
      updated_at: string;
    }>(`/api/v1/tenants/${tenantId}`, { token }),

  create: (
    token: string,
    data: { name: string; slug: string; type: string }
  ) =>
    apiRequest<{
      id: string;
      name: string;
      slug: string;
      type: string;
      status: string;
    }>("/api/v1/tenants", {
      method: "POST",
      token,
      body: JSON.stringify(data),
    }),
};

// Users API
export const usersApi = {
  list: (token: string, skip = 0, limit = 50) =>
    apiRequest<{
      users: Array<{
        id: string;
        tenant_id: string;
        email: string;
        name: string;
        role: string;
        is_active: boolean;
        created_at: string;
      }>;
      total: number;
    }>(`/api/v1/users?skip=${skip}&limit=${limit}`, { token }),

  get: (token: string, userId: string) =>
    apiRequest<{
      id: string;
      tenant_id: string;
      email: string;
      name: string;
      role: string;
      is_active: boolean;
    }>(`/api/v1/users/${userId}`, { token }),

  create: (
    token: string,
    data: { email: string; password: string; name: string; role?: string }
  ) =>
    apiRequest<{
      id: string;
      email: string;
      name: string;
      role: string;
    }>("/api/v1/users", {
      method: "POST",
      token,
      body: JSON.stringify(data),
    }),
};

// Conversations API
export interface ConversationCustomer {
  id?: string;
  name?: string;
  email?: string;
  phone?: string;
  loyalty_tier?: string;
  loyalty_number?: string;
  preferences?: Record<string, unknown>;
  is_vip?: boolean;
}

export interface ConversationMessage {
  role: "customer" | "agent" | "system";
  content: string;
  agent_type?: string;
  timestamp?: string;
}

export interface ToolCallInfo {
  tool: string;
  arguments: Record<string, unknown>;
  result: Record<string, unknown>;
}

export interface MessageResponse {
  content: string;
  agent_type: string;
  tool_calls: ToolCallInfo[];
  handoff_to: string | null;
  escalated_to_human: boolean;
  escalation_ticket_id: string | null;
  frustration_detected: number;
  processing_time_ms: number;
  tokens_used: { input: number; output: number };
}

export interface ConversationState {
  conversation_id: string;
  current_agent: string;
  message_count: number;
  frustration_level: number;
  frustration_trend: string;
  agent_switches: Array<{
    from: string;
    to: string;
    reason: string;
  }>;
  booking_pnr: string | null;
}

export interface ConversationListItem {
  id: string;
  status: string;
  channel: string;
  current_agent: string | null;
  started_at: string;
  ended_at: string | null;
  message_count: number;
  last_message_preview: string | null;
  customer_name: string | null;
}

export interface MessageHistoryItem {
  id: string;
  role: string;
  content: string;
  agent_type: string | null;
  created_at: string;
  tools_called: Array<{ tool: string; arguments: Record<string, unknown>; result: Record<string, unknown> }> | null;
  frustration_score: number | null;
}

export interface CustomerDetails {
  id: string | null;
  name: string | null;
  email: string | null;
  phone: string | null;
  loyalty_tier: string | null;
  loyalty_number: string | null;
  is_vip: boolean;
}

export interface ConversationHistory {
  conversation_id: string;
  status: string;
  channel: string;
  current_agent: string | null;
  started_at: string;
  ended_at: string | null;
  customer_name: string | null;
  customer: CustomerDetails | null;
  booking_pnr: string | null;
  messages: MessageHistoryItem[];
  metadata: Record<string, unknown>;
}

// Customer Thread Types (Grouped by Customer)
export interface CustomerConversationItem {
  id: string;
  channel: string;
  status: string;
  started_at: string;
  ended_at: string | null;
  message_count: number;
  summary: string | null;
  current_agent: string | null;
}

export interface CustomerThreadItem {
  customer_id: string;
  customer_name: string | null;
  customer_email: string | null;
  customer_phone: string | null;
  loyalty_tier: string | null;
  is_vip: boolean;
  conversation_count: number;
  total_message_count: number;
  last_interaction: string | null;
  conversations: CustomerConversationItem[];
}

export interface CustomerThreadListResponse {
  threads: CustomerThreadItem[];
  total: number;
}

export interface CustomerThreadHistoryResponse {
  customer_id: string;
  customer: CustomerDetails | null;
  conversations: ConversationListItem[];
  messages: MessageHistoryItem[];
  total_conversations: number;
  total_messages: number;
}

export const conversationsApi = {
  // List all conversations for a tenant
  list: (tenantId: string, status?: string, skip = 0, limit = 50) =>
    apiRequest<{
      conversations: ConversationListItem[];
      total: number;
    }>(`/api/v1/conversations?tenant_id=${tenantId}${status ? `&status_filter=${status}` : ""}&skip=${skip}&limit=${limit}`),

  // Get conversation history with all messages
  getHistory: (conversationId: string) =>
    apiRequest<ConversationHistory>(`/api/v1/conversations/${conversationId}/history`),

  // Start a new conversation
  create: (data: {
    tenant_id: string;
    customer?: ConversationCustomer;
    initial_message?: string;
    channel?: string;
    booking_pnr?: string;
  }) =>
    apiRequest<{
      conversation_id: string;
      current_agent: string;
      created_at: string;
    }>("/api/v1/conversations", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Send a message in a conversation
  sendMessage: (conversationId: string, content: string) =>
    apiRequest<MessageResponse>(`/api/v1/conversations/${conversationId}/messages`, {
      method: "POST",
      body: JSON.stringify({ content }),
    }),

  // Get conversation state
  getState: (conversationId: string) =>
    apiRequest<ConversationState>(`/api/v1/conversations/${conversationId}`),

  // End a conversation
  end: (
    conversationId: string,
    data?: {
      resolution_summary?: string;
      satisfaction_score?: number;
      feedback_text?: string;
    }
  ) =>
    apiRequest<{
      status: string;
      conversation_id: string;
      messages_exchanged: number;
      agent_switches: number;
    }>(`/api/v1/conversations/${conversationId}/end`, {
      method: "POST",
      body: data ? JSON.stringify(data) : undefined,
    }),

  // Update customer info
  updateCustomer: (conversationId: string, customer: ConversationCustomer) =>
    apiRequest<{
      status: string;
      conversation_id: string;
      customer_id: string;
    }>(`/api/v1/conversations/${conversationId}/customer`, {
      method: "PATCH",
      body: JSON.stringify(customer),
    }),

  // Update booking context
  updateBooking: (conversationId: string, pnr: string) =>
    apiRequest<{
      status: string;
      conversation_id: string;
      booking_pnr: string;
    }>(`/api/v1/conversations/${conversationId}/booking`, {
      method: "PATCH",
      body: JSON.stringify({ pnr }),
    }),

  // Delete a conversation
  delete: (conversationId: string) =>
    apiRequest<{
      status: string;
      conversation_id: string;
      deleted_messages: number;
      analytics: {
        customer_name: string | null;
        channel: string;
        message_count: number;
        agent_switches: number;
      };
    }>(`/api/v1/conversations/${conversationId}`, {
      method: "DELETE",
    }),

  // Update customer details for a conversation (full update)
  updateConversationCustomer: (
    conversationId: string,
    customer: {
      name?: string;
      email?: string;
      phone?: string;
      loyalty_tier?: string;
      booking_pnr?: string;
    }
  ) =>
    apiRequest<{
      status: string;
      conversation_id: string;
      customer: Record<string, unknown>;
    }>(`/api/v1/conversations/${conversationId}/customer`, {
      method: "PUT",
      body: JSON.stringify(customer),
    }),

  // Customer threads (grouped by customer)
  listCustomerThreads: (tenantId: string, skip = 0, limit = 50) =>
    apiRequest<CustomerThreadListResponse>(
      `/api/v1/conversations/threads?tenant_id=${tenantId}&skip=${skip}&limit=${limit}`
    ),

  getCustomerThreadHistory: (customerId: string) =>
    apiRequest<CustomerThreadHistoryResponse>(
      `/api/v1/conversations/threads/${customerId}`
    ),
};

// Voice/VAPI API
export const voiceApi = {
  // Initiate outbound call to customer
  initiateOutboundCall: (data: {
    phone_number: string;
    reason?: string;
    context?: {
      customer_name?: string;
      flight_number?: string;
      airline?: string;
      booking_pnr?: string;
    };
    tenant_id?: string;
  }) =>
    apiRequest<{
      status: string;
      call_id: string;
      phone_number: string;
    }>("/api/v1/vapi/outbound-call", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Get call status
  getCallStatus: (callId: string) =>
    apiRequest<{
      status: string;
      is_active: boolean;
      call_id: string;
      conversation_id?: string;
      customer_phone?: string;
      current_agent?: string;
      started_at?: string;
      transcript_length?: number;
      transcript?: string | Array<{ role: string; content: string; timestamp: string }>;
      summary?: string;
      outcome?: string;
      key_topics?: string[];
      recording_url?: string;
      duration_seconds?: number;
      ended_reason?: string;
      cost?: number;
    }>(`/api/v1/vapi/calls/${callId}`),

  // End a call
  endCall: (callId: string) =>
    apiRequest<{
      status: string;
      call_id: string;
      result?: Record<string, unknown>;
    }>(`/api/v1/vapi/calls/${callId}/end`, {
      method: "POST",
    }),

  // Health check
  health: () =>
    apiRequest<{
      status: string;
      configured: boolean;
      webhook_secret_configured: boolean;
    }>("/api/v1/vapi/health"),
};

// Email Conversation API
export interface EmailMessage {
  id: string;
  role: "customer" | "agent";
  content: string;
  agent_type?: string;
  created_at?: string;
}

export interface EmailConversation {
  conversation_id: string;
  status: string;
  channel: string;
  recipient_email?: string;
  subject?: string;
  customer?: {
    id?: string;
    name?: string;
    email?: string;
  };
  messages: EmailMessage[];
  created_at?: string;
}

export interface EmailConversationListItem {
  id: string;
  status: string;
  recipient_email?: string;
  subject?: string;
  customer_name?: string;
  created_at?: string;
  message_count: number;
}

export const emailApi = {
  // Start a new email conversation
  startConversation: (data: {
    recipient_email: string;
    initial_prompt: string;
    tenant_id: string;
    customer_name?: string;
  }) =>
    apiRequest<{
      conversation_id: string;
      status: string;
      recipient_email: string;
      subject: string;
      ai_message: string;
      email_sent: boolean;
      email_id?: string;
      created_at: string;
    }>("/api/v1/email/conversations/start", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Send a customer reply
  sendReply: (conversationId: string, replyContent: string) =>
    apiRequest<{
      conversation_id: string;
      customer_message: string;
      ai_response: string;
      email_sent: boolean;
      email_id?: string;
      subject: string;
    }>(`/api/v1/email/conversations/${conversationId}/reply`, {
      method: "POST",
      body: JSON.stringify({ reply_content: replyContent }),
    }),

  // Get a conversation with messages
  getConversation: (conversationId: string) =>
    apiRequest<EmailConversation>(`/api/v1/email/conversations/${conversationId}`),

  // List email conversations
  listConversations: (tenantId: string, limit = 20) =>
    apiRequest<EmailConversationListItem[]>(
      `/api/v1/email/conversations?tenant_id=${tenantId}&limit=${limit}`
    ),

  // End a conversation
  endConversation: (conversationId: string) =>
    apiRequest<{
      conversation_id: string;
      status: string;
      ended_at: string;
    }>(`/api/v1/email/conversations/${conversationId}/end`, {
      method: "POST",
    }),

  // Health check
  health: () =>
    apiRequest<{
      status: string;
      resend_configured: boolean;
      poller_running: boolean;
    }>("/api/v1/email/health"),
};

// Communications Center API
export interface Communication {
  id: string;
  channel: "voice" | "chat" | "email" | "sms";
  status: "active" | "waiting" | "resolved" | "escalated" | "abandoned";
  customer: {
    id: string | null;
    name: string | null;
    email: string | null;
    phone: string | null;
  } | null;
  started_at: string | null;
  ended_at: string | null;
  duration_seconds: number | null;
  summary: string | null;
  current_agent: string | null;
  // Voice-specific
  recording_url?: string;
  ended_reason?: string;
  has_transcript?: boolean;
  // Email-specific
  subject?: string;
  recipient_email?: string;
}

export interface CommunicationDetail extends Communication {
  channel_session_id: string | null;
  resolution_summary: string | null;
  resolved_by: string | null;
  satisfaction_score: number | null;
  feedback_text: string | null;
  messages: Array<{
    id: string;
    role: "customer" | "agent" | "system";
    content: string;
    agent_type: string | null;
    created_at: string | null;
    sentiment_score: number | null;
    frustration_score: number | null;
  }>;
  metadata: Record<string, unknown>;
  // Voice-specific
  transcript?: string;
  cost?: number;
  outcome?: string;
  key_topics?: string[];
}

export interface CommunicationListResponse {
  communications: Communication[];
  total: number;
  limit: number;
  offset: number;
}

// Customer-grouped communications
export interface CustomerCommunicationGroup {
  customer_id: string | null;
  customer_name: string | null;
  customer_email: string | null;
  customer_phone: string | null;
  communications: Communication[];
  channel_counts: {
    voice: number;
    chat: number;
    email: number;
    sms: number;
  };
  total_communications: number;
  has_active: boolean;
  last_interaction: string | null;
}

export interface CustomerGroupedCommunicationsResponse {
  customer_groups: CustomerCommunicationGroup[];
  total: number;
  limit: number;
  offset: number;
}

export const communicationsApi = {
  // List communications with filtering
  list: (params: {
    tenant_id: string;
    channel?: "all" | "voice" | "chat" | "email" | "sms";
    customer_id?: string;
    status?: string;
    search?: string;
    limit?: number;
    offset?: number;
  }) => {
    const searchParams = new URLSearchParams();
    searchParams.set("tenant_id", params.tenant_id);
    if (params.channel && params.channel !== "all") {
      searchParams.set("channel", params.channel);
    }
    if (params.customer_id) searchParams.set("customer_id", params.customer_id);
    if (params.status) searchParams.set("status", params.status);
    if (params.search) searchParams.set("search", params.search);
    if (params.limit) searchParams.set("limit", params.limit.toString());
    if (params.offset) searchParams.set("offset", params.offset.toString());

    return apiRequest<CommunicationListResponse>(
      `/api/v1/communications?${searchParams.toString()}`
    );
  },

  // Get communication details
  get: (communicationId: string) =>
    apiRequest<CommunicationDetail>(`/api/v1/communications/${communicationId}`),

  // Get customer communication history
  getCustomerHistory: (customerId: string, tenantId: string, limit = 20) =>
    apiRequest<Communication[]>(
      `/api/v1/communications/customer/${customerId}/history?tenant_id=${tenantId}&limit=${limit}`
    ),

  // List communications grouped by customer
  listGroupedByCustomer: (params: {
    tenant_id: string;
    channel?: "all" | "voice" | "chat" | "email" | "sms";
    status?: string;
    search?: string;
    limit?: number;
    offset?: number;
  }) => {
    const searchParams = new URLSearchParams();
    searchParams.set("tenant_id", params.tenant_id);
    if (params.channel && params.channel !== "all") {
      searchParams.set("channel", params.channel);
    }
    if (params.status) searchParams.set("status", params.status);
    if (params.search) searchParams.set("search", params.search);
    if (params.limit) searchParams.set("limit", params.limit.toString());
    if (params.offset) searchParams.set("offset", params.offset.toString());

    return apiRequest<CustomerGroupedCommunicationsResponse>(
      `/api/v1/communications/grouped-by-customer?${searchParams.toString()}`
    );
  },

  // Get statistics
  getStats: (tenantId: string) =>
    apiRequest<{
      by_channel: {
        voice: number;
        chat: number;
        email: number;
        sms: number;
      };
      total: number;
    }>(`/api/v1/communications/stats/summary?tenant_id=${tenantId}`),
};

// Customer Types
export type LoyaltyTier = "standard" | "silver" | "gold" | "platinum";

export interface ChannelBreakdown {
  voice: number;
  chat: number;
  email: number;
  sms: number;
}

export interface CustomerListItem {
  id: string;
  tenant_id: string;
  first_name: string | null;
  last_name: string | null;
  email: string | null;
  phone: string | null;
  loyalty_id: string | null;
  loyalty_tier: LoyaltyTier | null;
  is_vip: boolean;
  conversation_count: number;
  avg_satisfaction: number | null;
  channel_breakdown: ChannelBreakdown;
  last_interaction: string | null;
  created_at: string;
  updated_at: string;
}

export interface CustomerDetail extends CustomerListItem {
  preferences: Record<string, unknown>;
  recent_conversations: Array<{
    id: string;
    channel: string;
    status: string;
    started_at: string | null;
    ended_at: string | null;
  }>;
}

export interface CustomerCreateRequest {
  first_name?: string;
  last_name?: string;
  email?: string;
  phone?: string;
  loyalty_id?: string;
  loyalty_tier?: LoyaltyTier;
  preferences?: Record<string, unknown>;
}

export interface CustomerUpdateRequest {
  first_name?: string;
  last_name?: string;
  email?: string;
  phone?: string;
  loyalty_id?: string;
  loyalty_tier?: LoyaltyTier;
  preferences?: Record<string, unknown>;
}

export interface CustomerListResponse {
  customers: CustomerListItem[];
  total: number;
}

// Customers API
export const customersApi = {
  list: (
    token: string,
    params?: {
      skip?: number;
      limit?: number;
      search?: string;
      loyalty_tier?: LoyaltyTier;
      is_vip?: boolean;
      sort_by?: "name" | "last_interaction" | "conversation_count";
    }
  ) => {
    const searchParams = new URLSearchParams();
    if (params?.skip !== undefined) searchParams.set("skip", params.skip.toString());
    if (params?.limit !== undefined) searchParams.set("limit", params.limit.toString());
    if (params?.search) searchParams.set("search", params.search);
    if (params?.loyalty_tier) searchParams.set("loyalty_tier", params.loyalty_tier);
    if (params?.is_vip !== undefined) searchParams.set("is_vip", params.is_vip.toString());
    if (params?.sort_by) searchParams.set("sort_by", params.sort_by);

    const query = searchParams.toString();
    return apiRequest<CustomerListResponse>(
      `/api/v1/customers${query ? `?${query}` : ""}`,
      { token }
    );
  },

  get: (token: string, customerId: string) =>
    apiRequest<CustomerDetail>(`/api/v1/customers/${customerId}`, { token }),

  create: (token: string, data: CustomerCreateRequest) =>
    apiRequest<CustomerListItem>("/api/v1/customers", {
      method: "POST",
      token,
      body: JSON.stringify(data),
    }),

  update: (token: string, customerId: string, data: CustomerUpdateRequest) =>
    apiRequest<CustomerListItem>(`/api/v1/customers/${customerId}`, {
      method: "PATCH",
      token,
      body: JSON.stringify(data),
    }),

  delete: (token: string, customerId: string) =>
    apiRequest<{ message: string; success: boolean }>(
      `/api/v1/customers/${customerId}`,
      { method: "DELETE", token }
    ),
};

// Dashboard Types
export interface DashboardChannelStats {
  voice: number;
  chat: number;
  email: number;
  sms: number;
}

export interface DashboardStats {
  // Conversation stats
  active_conversations: number;
  total_conversations_today: number;
  total_conversations_week: number;
  // Resolution stats
  ai_resolution_rate: number;
  total_resolved: number;
  resolved_by_ai: number;
  resolved_by_human: number;
  // Ticket stats
  open_tickets: number;
  urgent_tickets: number;
  // Customer stats
  total_customers: number;
  new_customers_today: number;
  // Satisfaction
  avg_satisfaction: number | null;
  satisfaction_count: number;
  // Channel breakdown
  channel_breakdown: DashboardChannelStats;
  // Average metrics
  avg_messages_per_conversation: number;
  avg_conversation_duration_minutes: number | null;
}

export interface RecentConversationItem {
  id: string;
  customer_name: string | null;
  customer_email: string | null;
  channel: string;
  status: string;
  current_agent: string | null;
  started_at: string;
  message_count: number;
  last_message_preview: string | null;
}

export interface RecentConversationsResponse {
  conversations: RecentConversationItem[];
}

// Dashboard API
export const dashboardApi = {
  getStats: (token: string) =>
    apiRequest<DashboardStats>("/api/v1/dashboard/stats", { token }),

  getRecentConversations: (token: string, limit = 5) =>
    apiRequest<RecentConversationsResponse>(
      `/api/v1/dashboard/recent-conversations?limit=${limit}`,
      { token }
    ),
};

// Knowledge Base Types
export type DocumentCategory = "policy" | "faq" | "procedure" | "product" | "general";

export interface KnowledgeDocumentListItem {
  id: string;
  tenant_id: string;
  title: string;
  category: DocumentCategory;
  content_preview: string;
  published: boolean;
  word_count: number;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeDocumentResponse {
  id: string;
  tenant_id: string;
  title: string;
  category: DocumentCategory;
  content: string;
  published: boolean;
  document_metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeDocumentListResponse {
  documents: KnowledgeDocumentListItem[];
  total: number;
}

export interface KnowledgeDocumentCreateRequest {
  title: string;
  category: DocumentCategory;
  content: string;
  published?: boolean;
  document_metadata?: Record<string, unknown>;
}

export interface KnowledgeDocumentUpdateRequest {
  title?: string;
  category?: DocumentCategory;
  content?: string;
  published?: boolean;
  document_metadata?: Record<string, unknown>;
}

export interface CategoryCount {
  category: DocumentCategory;
  count: number;
}

export interface KnowledgeStatsResponse {
  total_documents: number;
  published_documents: number;
  categories: CategoryCount[];
}

// Knowledge Base API
export const knowledgeApi = {
  list: (
    token: string,
    params?: {
      skip?: number;
      limit?: number;
      category?: DocumentCategory;
      search?: string;
      published_only?: boolean;
    }
  ) => {
    const searchParams = new URLSearchParams();
    if (params?.skip !== undefined) searchParams.set("skip", params.skip.toString());
    if (params?.limit !== undefined) searchParams.set("limit", params.limit.toString());
    if (params?.category) searchParams.set("category", params.category);
    if (params?.search) searchParams.set("search", params.search);
    if (params?.published_only !== undefined) searchParams.set("published_only", params.published_only.toString());

    const query = searchParams.toString();
    return apiRequest<KnowledgeDocumentListResponse>(
      `/api/v1/knowledge${query ? `?${query}` : ""}`,
      { token }
    );
  },

  get: (token: string, documentId: string) =>
    apiRequest<KnowledgeDocumentResponse>(`/api/v1/knowledge/${documentId}`, { token }),

  create: (token: string, data: KnowledgeDocumentCreateRequest) =>
    apiRequest<KnowledgeDocumentResponse>("/api/v1/knowledge", {
      method: "POST",
      token,
      body: JSON.stringify(data),
    }),

  update: (token: string, documentId: string, data: KnowledgeDocumentUpdateRequest) =>
    apiRequest<KnowledgeDocumentResponse>(`/api/v1/knowledge/${documentId}`, {
      method: "PATCH",
      token,
      body: JSON.stringify(data),
    }),

  delete: (token: string, documentId: string) =>
    apiRequest<{ message: string; success: boolean }>(
      `/api/v1/knowledge/${documentId}`,
      { method: "DELETE", token }
    ),

  togglePublish: (token: string, documentId: string) =>
    apiRequest<KnowledgeDocumentResponse>(
      `/api/v1/knowledge/${documentId}/toggle-publish`,
      { method: "POST", token }
    ),

  getStats: (token: string) =>
    apiRequest<KnowledgeStatsResponse>("/api/v1/knowledge/stats", { token }),
};

// ============================================================
// ANALYTICS API
// ============================================================

export interface IntentDistribution {
  intent: string;
  count: number;
  percentage: number;
}

export interface SentimentDistribution {
  sentiment: string;
  count: number;
  percentage: number;
}

export interface ChurnRiskDistribution {
  risk_level: string;
  count: number;
  percentage: number;
}

export interface ResolutionMetrics {
  total_conversations: number;
  resolved_count: number;
  resolution_rate: number;
  first_contact_resolution_rate: number;
  avg_resolution_quality: number | null;
}

export interface PerformanceMetrics {
  avg_helpfulness: number | null;
  avg_empathy: number | null;
  avg_appropriateness: number | null;
  avg_accuracy: number | null;
  tools_effective_rate: number | null;
  personalization_rate: number | null;
}

export interface ContainmentMetrics {
  ai_appropriate_rate: number | null;
  should_have_escalated_rate: number | null;
  self_service_candidate_rate: number | null;
}

export interface TopicCount {
  topic: string;
  count: number;
}

export interface KnowledgeGapItem {
  gap: string;
  frequency: number;
}

export interface TimeSeriesDataPoint {
  date: string;
  value: number;
}

export interface CustomerEffortDistribution {
  effort: string;
  count: number;
  percentage: number;
}

export interface AnalyticsDashboardResponse {
  start_date: string;
  end_date: string;
  total_conversations_analyzed: number;

  intent_distribution: IntentDistribution[];
  intent_category_distribution: IntentDistribution[];

  sentiment_distribution: SentimentDistribution[];
  avg_frustration_peak: number | null;

  resolution_metrics: ResolutionMetrics;
  customer_effort_distribution: CustomerEffortDistribution[];

  performance_metrics: PerformanceMetrics;
  containment_metrics: ContainmentMetrics;

  churn_risk_distribution: ChurnRiskDistribution[];
  avg_loyalty_impact: string | null;

  top_topics: TopicCount[];
  top_issues: TopicCount[];

  knowledge_gaps: KnowledgeGapItem[];
  faq_candidates: KnowledgeGapItem[];

  conversations_over_time: TimeSeriesDataPoint[];
  resolution_rate_over_time: TimeSeriesDataPoint[];
  sentiment_over_time: TimeSeriesDataPoint[];

  follow_up_needed_count: number;
  follow_up_rate: number;
}

export interface BackfillStatusResponse {
  total_conversations: number;
  with_analytics: number;
  without_analytics: number;
  coverage_percentage: number;
}

export interface BackfillResponse {
  message: string;
  total: number;
  success: number;
  failed: number;
  skipped: number;
}

export interface FollowUpItem {
  conversation_id: string;
  customer_name: string | null;
  customer_email: string | null;
  channel: string;
  follow_up_reason: string | null;
  brief_summary: string | null;
  churn_risk: string | null;
  started_at: string;
}

export interface FollowUpQueueResponse {
  items: FollowUpItem[];
  total: number;
}

export interface KnowledgeGapsResponse {
  gaps: KnowledgeGapItem[];
  faq_candidates: KnowledgeGapItem[];
  total_analyzed: number;
}

// Analytics API
export const analyticsApi = {
  getDashboard: (token: string, params?: { days?: number; channel?: string }) => {
    const searchParams = new URLSearchParams();
    if (params?.days !== undefined) searchParams.set("days", params.days.toString());
    if (params?.channel) searchParams.set("channel", params.channel);

    const query = searchParams.toString();
    return apiRequest<AnalyticsDashboardResponse>(
      `/api/v1/analytics/dashboard${query ? `?${query}` : ""}`,
      { token }
    );
  },

  getBackfillStatus: (token: string) =>
    apiRequest<BackfillStatusResponse>("/api/v1/analytics/backfill/status", { token }),

  triggerBackfill: (token: string, limit: number = 50) =>
    apiRequest<BackfillResponse>("/api/v1/analytics/backfill", {
      method: "POST",
      token,
      body: JSON.stringify({ limit }),
    }),

  extractSingle: (token: string, conversationId: string) =>
    apiRequest<{ analytics: unknown | null; conversation_id: string }>(
      `/api/v1/analytics/extract/${conversationId}`,
      { method: "POST", token }
    ),

  getFollowUps: (token: string, limit?: number) => {
    const searchParams = new URLSearchParams();
    if (limit !== undefined) searchParams.set("limit", limit.toString());

    const query = searchParams.toString();
    return apiRequest<FollowUpQueueResponse>(
      `/api/v1/analytics/follow-ups${query ? `?${query}` : ""}`,
      { token }
    );
  },

  getKnowledgeGaps: (token: string, days?: number) => {
    const searchParams = new URLSearchParams();
    if (days !== undefined) searchParams.set("days", days.toString());

    const query = searchParams.toString();
    return apiRequest<KnowledgeGapsResponse>(
      `/api/v1/analytics/knowledge-gaps${query ? `?${query}` : ""}`,
      { token }
    );
  },
};

export { ApiError };
