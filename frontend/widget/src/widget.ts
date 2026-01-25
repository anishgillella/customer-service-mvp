/**
 * Humoniq Chat Widget
 *
 * Embeddable chat widget for AI-powered customer support.
 *
 * Usage:
 * <script>
 *   window.humoniqSettings = {
 *     tenantId: "your-tenant-id",
 *     apiUrl: "https://your-api.com",
 *     position: "bottom-right",
 *     theme: {
 *       primaryColor: "#0066cc",
 *       headerText: "Support Chat"
 *     }
 *   };
 * </script>
 * <script src="https://cdn.humoniq.ai/widget.js"></script>
 */

// This export is needed to make this file a module for TypeScript
export {};

// Types
interface HumoniqSettings {
  tenantId: string;
  apiUrl?: string;
  position?: 'bottom-right' | 'bottom-left';
  theme?: {
    primaryColor?: string;
    headerText?: string;
    logo?: string;
  };
  visitorId?: string;
}

interface Message {
  id: string;
  type: 'customer' | 'agent' | 'system';
  content: string;
  timestamp: Date;
  metadata?: Record<string, unknown>;
}

interface WidgetState {
  isOpen: boolean;
  isConnected: boolean;
  isTyping: boolean;
  messages: Message[];
  sessionId: string | null;
}

// Default settings
const DEFAULT_API_URL = 'http://localhost:8000';
const DEFAULT_POSITION = 'bottom-right';
const DEFAULT_THEME = {
  primaryColor: '#0066cc',
  headerText: 'Support Chat',
};

// Widget class
class HumoniqWidget {
  private settings: HumoniqSettings;
  private state: WidgetState;
  private container: HTMLDivElement | null = null;
  private ws: WebSocket | null = null;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private reconnectDelay = 1000;

  constructor(settings: HumoniqSettings) {
    this.settings = {
      ...settings,
      apiUrl: settings.apiUrl || DEFAULT_API_URL,
      position: settings.position || DEFAULT_POSITION,
      theme: { ...DEFAULT_THEME, ...settings.theme },
    };

    this.state = {
      isOpen: false,
      isConnected: false,
      isTyping: false,
      messages: [],
      sessionId: this.loadSessionId(),
    };

    this.init();
  }

  private init(): void {
    // Create widget container
    this.createWidget();

    // Load persisted messages
    this.loadMessages();

    // Connect if we have a session
    if (this.state.sessionId) {
      this.connect();
    }
  }

  private createWidget(): void {
    // Create container
    this.container = document.createElement('div');
    this.container.id = 'humoniq-widget';
    this.container.innerHTML = this.getWidgetHTML();
    document.body.appendChild(this.container);

    // Inject styles
    this.injectStyles();

    // Attach event listeners
    this.attachEventListeners();
  }

  private getWidgetHTML(): string {
    const position = this.settings.position === 'bottom-left' ? 'left: 20px;' : 'right: 20px;';

    return `
      <div class="humoniq-launcher" style="${position}">
        <button class="humoniq-launcher-button" aria-label="Open chat">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
          </svg>
        </button>
      </div>
      <div class="humoniq-chat" style="${position} display: none;">
        <div class="humoniq-header">
          <span class="humoniq-header-text">${this.settings.theme?.headerText}</span>
          <button class="humoniq-close" aria-label="Close chat">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="18" y1="6" x2="6" y2="18"></line>
              <line x1="6" y1="6" x2="18" y2="18"></line>
            </svg>
          </button>
        </div>
        <div class="humoniq-messages">
          <div class="humoniq-welcome">
            <p>Hello! How can I help you today?</p>
          </div>
        </div>
        <div class="humoniq-typing" style="display: none;">
          <span></span><span></span><span></span>
        </div>
        <div class="humoniq-input-area">
          <textarea class="humoniq-input" placeholder="Type a message..." rows="1"></textarea>
          <button class="humoniq-send" aria-label="Send message">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="22" y1="2" x2="11" y2="13"></line>
              <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
            </svg>
          </button>
        </div>
      </div>
    `;
  }

  private injectStyles(): void {
    const primaryColor = this.settings.theme?.primaryColor || DEFAULT_THEME.primaryColor;

    const styles = document.createElement('style');
    styles.textContent = `
      #humoniq-widget {
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
        font-size: 14px;
        line-height: 1.5;
      }

      .humoniq-launcher {
        position: fixed;
        bottom: 20px;
        z-index: 99998;
      }

      .humoniq-launcher-button {
        width: 56px;
        height: 56px;
        border-radius: 50%;
        background: ${primaryColor};
        border: none;
        color: white;
        cursor: pointer;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
        display: flex;
        align-items: center;
        justify-content: center;
        transition: transform 0.2s, box-shadow 0.2s;
      }

      .humoniq-launcher-button:hover {
        transform: scale(1.05);
        box-shadow: 0 6px 16px rgba(0, 0, 0, 0.2);
      }

      .humoniq-chat {
        position: fixed;
        bottom: 90px;
        width: 380px;
        height: 520px;
        background: white;
        border-radius: 16px;
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.15);
        z-index: 99999;
        display: flex;
        flex-direction: column;
        overflow: hidden;
      }

      @media (max-width: 480px) {
        .humoniq-chat {
          width: 100%;
          height: 100%;
          bottom: 0;
          left: 0 !important;
          right: 0 !important;
          border-radius: 0;
        }
        .humoniq-launcher {
          display: none;
        }
      }

      .humoniq-header {
        background: ${primaryColor};
        color: white;
        padding: 16px 20px;
        display: flex;
        justify-content: space-between;
        align-items: center;
      }

      .humoniq-header-text {
        font-weight: 600;
        font-size: 16px;
      }

      .humoniq-close {
        background: none;
        border: none;
        color: white;
        cursor: pointer;
        padding: 4px;
        opacity: 0.8;
        transition: opacity 0.2s;
      }

      .humoniq-close:hover {
        opacity: 1;
      }

      .humoniq-messages {
        flex: 1;
        overflow-y: auto;
        padding: 16px;
        display: flex;
        flex-direction: column;
        gap: 12px;
      }

      .humoniq-welcome {
        background: #f0f4f8;
        padding: 12px 16px;
        border-radius: 12px;
        color: #4a5568;
      }

      .humoniq-message {
        max-width: 80%;
        padding: 10px 14px;
        border-radius: 16px;
        word-wrap: break-word;
      }

      .humoniq-message.customer {
        background: ${primaryColor};
        color: white;
        align-self: flex-end;
        border-bottom-right-radius: 4px;
      }

      .humoniq-message.agent {
        background: #f0f4f8;
        color: #1a202c;
        align-self: flex-start;
        border-bottom-left-radius: 4px;
      }

      .humoniq-message.system {
        background: transparent;
        color: #718096;
        font-size: 12px;
        text-align: center;
        align-self: center;
      }

      .humoniq-typing {
        padding: 0 16px 8px;
        display: flex;
        gap: 4px;
      }

      .humoniq-typing span {
        width: 8px;
        height: 8px;
        background: #cbd5e0;
        border-radius: 50%;
        animation: humoniq-bounce 1.4s infinite ease-in-out;
      }

      .humoniq-typing span:nth-child(1) { animation-delay: -0.32s; }
      .humoniq-typing span:nth-child(2) { animation-delay: -0.16s; }

      @keyframes humoniq-bounce {
        0%, 80%, 100% { transform: scale(0); }
        40% { transform: scale(1); }
      }

      .humoniq-input-area {
        padding: 12px 16px;
        border-top: 1px solid #e2e8f0;
        display: flex;
        gap: 8px;
        align-items: flex-end;
      }

      .humoniq-input {
        flex: 1;
        border: 1px solid #e2e8f0;
        border-radius: 20px;
        padding: 10px 16px;
        font-size: 14px;
        resize: none;
        max-height: 120px;
        outline: none;
        transition: border-color 0.2s;
      }

      .humoniq-input:focus {
        border-color: ${primaryColor};
      }

      .humoniq-send {
        width: 40px;
        height: 40px;
        border-radius: 50%;
        background: ${primaryColor};
        border: none;
        color: white;
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
        transition: opacity 0.2s;
      }

      .humoniq-send:disabled {
        opacity: 0.5;
        cursor: not-allowed;
      }

      .humoniq-send:not(:disabled):hover {
        opacity: 0.9;
      }

      .humoniq-rich-buttons {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 8px;
      }

      .humoniq-rich-button {
        padding: 8px 16px;
        border: 1px solid ${primaryColor};
        border-radius: 16px;
        background: white;
        color: ${primaryColor};
        cursor: pointer;
        font-size: 13px;
        transition: background 0.2s, color 0.2s;
      }

      .humoniq-rich-button:hover {
        background: ${primaryColor};
        color: white;
      }
    `;
    document.head.appendChild(styles);
  }

  private attachEventListeners(): void {
    if (!this.container) return;

    // Launcher button
    const launcherBtn = this.container.querySelector('.humoniq-launcher-button');
    launcherBtn?.addEventListener('click', () => this.toggle());

    // Close button
    const closeBtn = this.container.querySelector('.humoniq-close');
    closeBtn?.addEventListener('click', () => this.close());

    // Send button
    const sendBtn = this.container.querySelector('.humoniq-send');
    sendBtn?.addEventListener('click', () => this.sendMessage());

    // Input field
    const input = this.container.querySelector('.humoniq-input') as HTMLTextAreaElement;
    input?.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        this.sendMessage();
      }
    });

    // Auto-resize textarea
    input?.addEventListener('input', () => {
      input.style.height = 'auto';
      input.style.height = Math.min(input.scrollHeight, 120) + 'px';
    });
  }

  private toggle(): void {
    if (this.state.isOpen) {
      this.close();
    } else {
      this.open();
    }
  }

  private open(): void {
    this.state.isOpen = true;
    const chat = this.container?.querySelector('.humoniq-chat') as HTMLElement;
    const launcher = this.container?.querySelector('.humoniq-launcher') as HTMLElement;

    if (chat) chat.style.display = 'flex';
    if (launcher) launcher.style.display = 'none';

    // Connect if not already
    if (!this.state.isConnected && !this.state.sessionId) {
      this.createSession();
    } else if (!this.state.isConnected) {
      this.connect();
    }

    // Focus input
    const input = this.container?.querySelector('.humoniq-input') as HTMLTextAreaElement;
    input?.focus();
  }

  private close(): void {
    this.state.isOpen = false;
    const chat = this.container?.querySelector('.humoniq-chat') as HTMLElement;
    const launcher = this.container?.querySelector('.humoniq-launcher') as HTMLElement;

    if (chat) chat.style.display = 'none';
    if (launcher) launcher.style.display = 'block';
  }

  private async createSession(): Promise<void> {
    try {
      const response = await fetch(`${this.settings.apiUrl}/api/v1/widget/session`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          tenant_id: this.settings.tenantId,
          visitor_id: this.settings.visitorId,
        }),
      });

      if (!response.ok) throw new Error('Failed to create session');

      const data = await response.json();
      this.state.sessionId = data.session_id;
      this.saveSessionId(data.session_id);

      this.connect();
    } catch (error) {
      console.error('Humoniq: Failed to create session', error);
      this.addSystemMessage('Unable to connect. Please try again.');
    }
  }

  private connect(): void {
    if (!this.state.sessionId) return;

    const wsUrl = this.settings.apiUrl?.replace('http', 'ws') || '';
    const wsEndpoint = `${wsUrl}/api/v1/widget/ws/${this.state.sessionId}?tenant_id=${this.settings.tenantId}`;

    this.ws = new WebSocket(wsEndpoint);

    this.ws.onopen = () => {
      this.state.isConnected = true;
      this.reconnectAttempts = 0;
      console.log('Humoniq: Connected');
    };

    this.ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        this.handleMessage(data);
      } catch (error) {
        console.error('Humoniq: Failed to parse message', error);
      }
    };

    this.ws.onclose = () => {
      this.state.isConnected = false;
      console.log('Humoniq: Disconnected');

      // Attempt reconnect
      if (this.reconnectAttempts < this.maxReconnectAttempts) {
        this.reconnectAttempts++;
        setTimeout(() => this.connect(), this.reconnectDelay * this.reconnectAttempts);
      }
    };

    this.ws.onerror = (error) => {
      console.error('Humoniq: WebSocket error', error);
    };
  }

  private handleMessage(data: Record<string, unknown>): void {
    const type = data.type as string;

    switch (type) {
      case 'message':
        this.addMessage({
          id: crypto.randomUUID(),
          type: 'agent',
          content: data.content as string,
          timestamp: new Date(),
          metadata: data.metadata as Record<string, unknown>,
        });
        this.handleRichContent(data.metadata as Record<string, unknown>);
        break;

      case 'typing':
        this.showTyping((data.metadata as Record<string, boolean>)?.is_typing ?? true);
        break;

      case 'system':
        if (data.content !== 'connected') {
          this.addSystemMessage(data.content as string);
        }
        break;

      case 'error':
        this.addSystemMessage(data.content as string || 'An error occurred');
        break;
    }
  }

  private handleRichContent(metadata: Record<string, unknown> | undefined): void {
    if (!metadata?.rich_content) return;

    const richContent = metadata.rich_content as Record<string, unknown>;

    // Handle quick replies
    if (richContent.quick_replies) {
      this.renderQuickReplies(richContent.quick_replies as Array<{ label: string; value: string }>);
    }

    // Handle buttons
    if (richContent.buttons) {
      this.renderButtons(richContent.buttons as Array<{ label: string; value: string }>);
    }
  }

  private renderQuickReplies(replies: Array<{ label: string; value: string }>): void {
    const messagesContainer = this.container?.querySelector('.humoniq-messages');
    if (!messagesContainer) return;

    const buttonsDiv = document.createElement('div');
    buttonsDiv.className = 'humoniq-rich-buttons';

    replies.forEach((reply) => {
      const button = document.createElement('button');
      button.className = 'humoniq-rich-button';
      button.textContent = reply.label;
      button.addEventListener('click', () => {
        this.sendMessage(reply.value);
        buttonsDiv.remove();
      });
      buttonsDiv.appendChild(button);
    });

    messagesContainer.appendChild(buttonsDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
  }

  private renderButtons(buttons: Array<{ label: string; value: string }>): void {
    // Same as quick replies for now
    this.renderQuickReplies(buttons);
  }

  private sendMessage(text?: string): void {
    const input = this.container?.querySelector('.humoniq-input') as HTMLTextAreaElement;
    const content = text || input?.value?.trim();

    if (!content || !this.ws || this.ws.readyState !== WebSocket.OPEN) return;

    // Add message to UI
    this.addMessage({
      id: crypto.randomUUID(),
      type: 'customer',
      content,
      timestamp: new Date(),
    });

    // Send via WebSocket
    this.ws.send(JSON.stringify({
      type: 'message',
      content,
    }));

    // Clear input
    if (input && !text) {
      input.value = '';
      input.style.height = 'auto';
    }
  }

  private addMessage(message: Message): void {
    this.state.messages.push(message);
    this.saveMessages();
    this.renderMessage(message);
  }

  private addSystemMessage(content: string): void {
    this.addMessage({
      id: crypto.randomUUID(),
      type: 'system',
      content,
      timestamp: new Date(),
    });
  }

  private renderMessage(message: Message): void {
    const messagesContainer = this.container?.querySelector('.humoniq-messages');
    if (!messagesContainer) return;

    // Remove welcome message on first real message
    const welcome = messagesContainer.querySelector('.humoniq-welcome');
    if (welcome && this.state.messages.length > 0) {
      welcome.remove();
    }

    const div = document.createElement('div');
    div.className = `humoniq-message ${message.type}`;
    div.textContent = message.content;
    messagesContainer.appendChild(div);

    // Scroll to bottom
    messagesContainer.scrollTop = messagesContainer.scrollHeight;

    // Hide typing indicator
    this.showTyping(false);
  }

  private showTyping(show: boolean): void {
    this.state.isTyping = show;
    const typing = this.container?.querySelector('.humoniq-typing') as HTMLElement;
    if (typing) {
      typing.style.display = show ? 'flex' : 'none';
    }
  }

  private loadSessionId(): string | null {
    try {
      return localStorage.getItem('humoniq_session_id');
    } catch {
      return null;
    }
  }

  private saveSessionId(sessionId: string): void {
    try {
      localStorage.setItem('humoniq_session_id', sessionId);
    } catch {
      // Ignore storage errors
    }
  }

  private loadMessages(): void {
    try {
      const stored = localStorage.getItem('humoniq_messages');
      if (stored) {
        const messages = JSON.parse(stored) as Message[];
        // Only load recent messages (last 24 hours)
        const cutoff = Date.now() - 24 * 60 * 60 * 1000;
        this.state.messages = messages.filter(
          (m) => new Date(m.timestamp).getTime() > cutoff
        );
        // Render stored messages
        this.state.messages.forEach((m) => this.renderMessage(m));
      }
    } catch {
      // Ignore storage errors
    }
  }

  private saveMessages(): void {
    try {
      // Keep only last 50 messages
      const toSave = this.state.messages.slice(-50);
      localStorage.setItem('humoniq_messages', JSON.stringify(toSave));
    } catch {
      // Ignore storage errors
    }
  }

  public destroy(): void {
    if (this.ws) {
      this.ws.close();
    }
    if (this.container) {
      this.container.remove();
    }
  }
}

// Auto-initialize
declare global {
  interface Window {
    humoniqSettings?: HumoniqSettings;
    HumoniqWidget?: typeof HumoniqWidget;
    humoniq?: HumoniqWidget;
  }
}

// Export for manual initialization
window.HumoniqWidget = HumoniqWidget;

// Auto-initialize if settings provided
if (window.humoniqSettings) {
  window.humoniq = new HumoniqWidget(window.humoniqSettings);
}
