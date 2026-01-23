# Chat Widget

## Overview

The chat widget is a custom-built, embeddable component that enables real-time conversations via WebSocket. It's designed to be white-labeled for each tenant.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                      TENANT WEBSITE                                  │
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │                     CHAT WIDGET                              │   │
│   │                                                              │   │
│   │   ┌─────────────────────────────────────────────────────┐   │   │
│   │   │              Message History                         │   │   │
│   │   │                                                      │   │   │
│   │   │  🤖 Hi! How can I help you today?                   │   │   │
│   │   │                                                      │   │   │
│   │   │  👤 Is my flight AA123 tomorrow on time?            │   │   │
│   │   │                                                      │   │   │
│   │   │  🤖 Let me check that for you...                    │   │   │
│   │   │     ✈️ Flight AA123 is on schedule                  │   │   │
│   │   │     Departure: 2:30 PM from Gate B22                │   │   │
│   │   │                                                      │   │   │
│   │   └─────────────────────────────────────────────────────┘   │   │
│   │                                                              │   │
│   │   ┌─────────────────────────────────────────────────────┐   │   │
│   │   │  Type a message...                           [Send] │   │   │
│   │   └─────────────────────────────────────────────────────┘   │   │
│   │                                                              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
        │
        │ WebSocket
        ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       BACKEND                                        │
│                                                                      │
│   WebSocket Server ─────▶ Message Router ─────▶ AI Agents           │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Widget Features

| Feature | Description |
|---------|-------------|
| **Real-time messaging** | WebSocket for instant communication |
| **Typing indicators** | Show when agent is "typing" |
| **Rich messages** | Buttons, cards, images |
| **File upload** | Attach images (baggage claims) |
| **Persistent history** | Messages saved, resumable |
| **White-labeling** | Tenant branding (colors, logo) |
| **Mobile responsive** | Works on all screen sizes |
| **Offline handling** | Queue messages, reconnect |

---

## Widget Implementation

### Embed Code

Tenants add this to their website:

```html
<!-- Humoniq Chat Widget -->
<script>
  window.humoniqSettings = {
    tenantId: "tenant_abc123",
    position: "bottom-right",
    theme: {
      primaryColor: "#0066cc",
      headerText: "Support"
    }
  };
</script>
<script src="https://cdn.humoniq.ai/widget.js" async></script>
```

### Widget Entry Point

```typescript
// widget/src/index.ts

interface WidgetSettings {
  tenantId: string;
  position?: 'bottom-right' | 'bottom-left';
  theme?: {
    primaryColor?: string;
    headerText?: string;
    logo?: string;
  };
}

class HumoniqWidget {
  private settings: WidgetSettings;
  private container: HTMLElement;
  private socket: WebSocket | null = null;
  private conversationId: string | null = null;

  constructor(settings: WidgetSettings) {
    this.settings = settings;
    this.container = this.createContainer();
    this.render();
    this.connect();
  }

  private createContainer(): HTMLElement {
    const container = document.createElement('div');
    container.id = 'humoniq-widget';
    container.className = `humoniq-widget humoniq-${this.settings.position || 'bottom-right'}`;
    document.body.appendChild(container);
    return container;
  }

  private connect(): void {
    const wsUrl = `wss://api.humoniq.ai/ws/chat?tenant=${this.settings.tenantId}`;
    this.socket = new WebSocket(wsUrl);

    this.socket.onopen = () => {
      console.log('Connected to Humoniq');
      this.onConnected();
    };

    this.socket.onmessage = (event) => {
      const message = JSON.parse(event.data);
      this.onMessage(message);
    };

    this.socket.onclose = () => {
      console.log('Disconnected, reconnecting...');
      setTimeout(() => this.connect(), 3000);
    };
  }

  public sendMessage(content: string): void {
    if (!this.socket || this.socket.readyState !== WebSocket.OPEN) {
      this.queueMessage(content);
      return;
    }

    this.socket.send(JSON.stringify({
      type: 'message',
      conversationId: this.conversationId,
      content: content,
      timestamp: new Date().toISOString()
    }));
  }
}

// Auto-initialize
if (window.humoniqSettings) {
  new HumoniqWidget(window.humoniqSettings);
}
```

---

## Backend WebSocket Server

### WebSocket Handler

```python
# app/channels/chat.py

from fastapi import WebSocket, WebSocketDisconnect
from app.services.conversation import ConversationService
from app.services.ai import AIService

class ChatWebSocketManager:
    """
    Manages WebSocket connections for chat.
    """

    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.conversation_service = ConversationService()
        self.ai_service = AIService()

    async def connect(self, websocket: WebSocket, tenant_id: str):
        """Accept new WebSocket connection."""

        await websocket.accept()

        # Generate session ID
        session_id = str(uuid.uuid4())
        self.active_connections[session_id] = websocket

        # Load tenant configuration
        tenant = await self.get_tenant(tenant_id)

        # Send welcome message
        await self.send_message(websocket, {
            "type": "connected",
            "sessionId": session_id,
            "welcomeMessage": tenant.chat_config.welcome_message
        })

        return session_id

    async def handle_message(
        self,
        websocket: WebSocket,
        session_id: str,
        data: dict
    ):
        """Process incoming chat message."""

        message_type = data.get("type")

        if message_type == "message":
            await self.process_chat_message(websocket, session_id, data)

        elif message_type == "typing":
            # Customer is typing - could trigger proactive actions
            pass

        elif message_type == "file":
            await self.process_file_upload(websocket, session_id, data)

    async def process_chat_message(
        self,
        websocket: WebSocket,
        session_id: str,
        data: dict
    ):
        """Process a chat message through AI."""

        content = data.get("content")
        conversation_id = data.get("conversationId")

        # Get or create conversation
        if not conversation_id:
            conversation = await self.conversation_service.create_conversation(
                tenant_id=data.get("tenantId"),
                channel="chat",
                session_id=session_id
            )
            conversation_id = conversation.id

            # Notify client of conversation ID
            await self.send_message(websocket, {
                "type": "conversation_started",
                "conversationId": conversation_id
            })

        # Store customer message
        await self.conversation_service.add_message(
            conversation_id=conversation_id,
            role="customer",
            content=content
        )

        # Send typing indicator
        await self.send_message(websocket, {
            "type": "typing",
            "isTyping": True
        })

        # Process through AI
        try:
            response = await self.ai_service.process_message(
                conversation_id=conversation_id,
                message=content
            )

            # Stop typing indicator
            await self.send_message(websocket, {
                "type": "typing",
                "isTyping": False
            })

            # Send AI response
            await self.send_message(websocket, {
                "type": "message",
                "role": "agent",
                "content": response.text,
                "richContent": response.rich_content,  # Buttons, cards, etc.
                "timestamp": datetime.utcnow().isoformat()
            })

            # Store agent response
            await self.conversation_service.add_message(
                conversation_id=conversation_id,
                role="agent",
                content=response.text
            )

        except Exception as e:
            logger.error(f"AI processing error: {e}")
            await self.send_message(websocket, {
                "type": "error",
                "message": "I'm having trouble processing that. Please try again."
            })

    async def send_message(self, websocket: WebSocket, data: dict):
        """Send message to client."""
        await websocket.send_json(data)

    async def disconnect(self, session_id: str):
        """Handle disconnection."""
        if session_id in self.active_connections:
            del self.active_connections[session_id]


# FastAPI WebSocket endpoint
chat_manager = ChatWebSocketManager()


@router.websocket("/ws/chat")
async def websocket_endpoint(
    websocket: WebSocket,
    tenant: str = Query(...)
):
    """WebSocket endpoint for chat."""

    session_id = await chat_manager.connect(websocket, tenant)

    try:
        while True:
            data = await websocket.receive_json()
            await chat_manager.handle_message(websocket, session_id, data)

    except WebSocketDisconnect:
        await chat_manager.disconnect(session_id)
```

---

## Rich Message Types

### Button Response

```python
# AI can return rich responses with buttons

@dataclass
class RichResponse:
    text: str
    rich_content: Optional[dict] = None


# Example: Flight options with buttons
response = RichResponse(
    text="I found a few options for you:",
    rich_content={
        "type": "buttons",
        "buttons": [
            {
                "label": "9:00 AM Flight - $299",
                "action": "select_flight",
                "data": {"flight_id": "fl_123"}
            },
            {
                "label": "1:30 PM Flight - $349",
                "action": "select_flight",
                "data": {"flight_id": "fl_456"}
            },
            {
                "label": "Show more options",
                "action": "show_more_flights"
            }
        ]
    }
)
```

### Card Response

```python
# Flight status card
response = RichResponse(
    text="Here's your flight status:",
    rich_content={
        "type": "card",
        "card": {
            "title": "Flight AA123",
            "subtitle": "New York (JFK) → Los Angeles (LAX)",
            "image": "https://cdn.humoniq.ai/airlines/aa.png",
            "fields": [
                {"label": "Status", "value": "On Time", "color": "green"},
                {"label": "Departure", "value": "2:30 PM"},
                {"label": "Gate", "value": "B22"},
                {"label": "Terminal", "value": "4"}
            ],
            "actions": [
                {"label": "Set Alert", "action": "set_flight_alert"},
                {"label": "Check-in", "action": "start_checkin"}
            ]
        }
    }
)
```

### Quick Replies

```python
# Quick reply suggestions
response = RichResponse(
    text="What would you like help with?",
    rich_content={
        "type": "quick_replies",
        "replies": [
            "Check flight status",
            "Change my booking",
            "Baggage information",
            "Talk to a human"
        ]
    }
)
```

---

## Widget Styling

### CSS Variables for Theming

```css
/* widget/src/styles.css */

:root {
  --humoniq-primary: #0066cc;
  --humoniq-primary-dark: #0052a3;
  --humoniq-text: #333333;
  --humoniq-text-light: #666666;
  --humoniq-background: #ffffff;
  --humoniq-bubble-customer: #0066cc;
  --humoniq-bubble-agent: #f0f0f0;
  --humoniq-border-radius: 12px;
}

.humoniq-widget {
  position: fixed;
  z-index: 999999;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.humoniq-bottom-right {
  bottom: 20px;
  right: 20px;
}

.humoniq-bottom-left {
  bottom: 20px;
  left: 20px;
}

/* Chat window */
.humoniq-chat-window {
  width: 380px;
  height: 600px;
  max-height: 80vh;
  background: var(--humoniq-background);
  border-radius: var(--humoniq-border-radius);
  box-shadow: 0 5px 40px rgba(0, 0, 0, 0.16);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

/* Header */
.humoniq-header {
  background: var(--humoniq-primary);
  color: white;
  padding: 16px;
  display: flex;
  align-items: center;
  gap: 12px;
}

/* Messages */
.humoniq-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
}

.humoniq-message {
  margin-bottom: 12px;
  display: flex;
  flex-direction: column;
}

.humoniq-message-customer {
  align-items: flex-end;
}

.humoniq-message-agent {
  align-items: flex-start;
}

.humoniq-bubble {
  max-width: 80%;
  padding: 12px 16px;
  border-radius: 18px;
  line-height: 1.4;
}

.humoniq-bubble-customer {
  background: var(--humoniq-bubble-customer);
  color: white;
  border-bottom-right-radius: 4px;
}

.humoniq-bubble-agent {
  background: var(--humoniq-bubble-agent);
  color: var(--humoniq-text);
  border-bottom-left-radius: 4px;
}

/* Input */
.humoniq-input-container {
  padding: 12px;
  border-top: 1px solid #eee;
  display: flex;
  gap: 8px;
}

.humoniq-input {
  flex: 1;
  padding: 12px;
  border: 1px solid #ddd;
  border-radius: 24px;
  outline: none;
}

.humoniq-send-button {
  background: var(--humoniq-primary);
  color: white;
  border: none;
  border-radius: 50%;
  width: 40px;
  height: 40px;
  cursor: pointer;
}

/* Typing indicator */
.humoniq-typing {
  display: flex;
  gap: 4px;
  padding: 12px 16px;
}

.humoniq-typing-dot {
  width: 8px;
  height: 8px;
  background: #999;
  border-radius: 50%;
  animation: humoniq-bounce 1.4s infinite;
}

@keyframes humoniq-bounce {
  0%, 80%, 100% { transform: translateY(0); }
  40% { transform: translateY(-6px); }
}

/* Mobile responsive */
@media (max-width: 480px) {
  .humoniq-chat-window {
    width: 100%;
    height: 100%;
    max-height: 100%;
    border-radius: 0;
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
  }
}
```

---

## File Upload

### Image Upload for Baggage Claims

```typescript
// widget/src/fileUpload.ts

async function uploadFile(file: File): Promise<string> {
  // Get presigned URL from backend
  const presignedResponse = await fetch('/api/chat/upload-url', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      filename: file.name,
      contentType: file.type,
      size: file.size
    })
  });

  const { uploadUrl, fileId } = await presignedResponse.json();

  // Upload to S3/storage
  await fetch(uploadUrl, {
    method: 'PUT',
    body: file,
    headers: { 'Content-Type': file.type }
  });

  return fileId;
}

// In widget
async function handleFileSelect(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];

  if (!file) return;

  // Validate file
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
    showError('Please upload an image file (JPEG, PNG, or WebP)');
    return;
  }

  if (file.size > 10 * 1024 * 1024) {
    showError('File size must be less than 10MB');
    return;
  }

  // Show upload progress
  showUploadProgress();

  try {
    const fileId = await uploadFile(file);

    // Send message with file attachment
    sendMessage({
      type: 'message',
      content: 'I\'ve attached an image',
      attachments: [{ fileId, filename: file.name }]
    });

  } catch (error) {
    showError('Failed to upload file');
  }
}
```

---

## Session Persistence

### Local Storage

```typescript
// widget/src/storage.ts

const STORAGE_KEY = 'humoniq_session';

interface StoredSession {
  conversationId: string;
  sessionId: string;
  messages: Message[];
  lastActivity: string;
}

function saveSession(session: StoredSession): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
}

function loadSession(): StoredSession | null {
  const stored = localStorage.getItem(STORAGE_KEY);
  if (!stored) return null;

  const session = JSON.parse(stored) as StoredSession;

  // Check if session is still valid (24 hours)
  const lastActivity = new Date(session.lastActivity);
  const now = new Date();
  const hoursSinceActivity = (now.getTime() - lastActivity.getTime()) / (1000 * 60 * 60);

  if (hoursSinceActivity > 24) {
    clearSession();
    return null;
  }

  return session;
}

function clearSession(): void {
  localStorage.removeItem(STORAGE_KEY);
}
```

---

## Testing

### Local Development

```bash
# Start backend with WebSocket support
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Start widget development server
cd widget
npm run dev
# Opens http://localhost:5173

# Test page includes widget embed
```

### Test HTML Page

```html
<!-- widget/test/index.html -->
<!DOCTYPE html>
<html>
<head>
  <title>Widget Test</title>
</head>
<body>
  <h1>Test Page</h1>
  <p>The chat widget should appear in the bottom-right corner.</p>

  <script>
    window.humoniqSettings = {
      tenantId: "test_tenant",
      theme: {
        primaryColor: "#007bff",
        headerText: "Test Support"
      }
    };
  </script>
  <script src="http://localhost:5173/widget.js"></script>
</body>
</html>
```

### WebSocket Test

```python
# scripts/test_websocket.py

import asyncio
import websockets
import json

async def test_chat():
    uri = "ws://localhost:8000/ws/chat?tenant=test_tenant"

    async with websockets.connect(uri) as ws:
        # Receive welcome
        welcome = await ws.recv()
        print(f"Welcome: {welcome}")

        # Send message
        await ws.send(json.dumps({
            "type": "message",
            "content": "Is my flight AA123 tomorrow on time?"
        }))

        # Receive typing indicator
        typing = await ws.recv()
        print(f"Typing: {typing}")

        # Receive response
        response = await ws.recv()
        print(f"Response: {response}")

asyncio.run(test_chat())
```

---

## Production Considerations

### Widget Bundle

```javascript
// widget/vite.config.ts

export default defineConfig({
  build: {
    lib: {
      entry: 'src/index.ts',
      name: 'HumoniqWidget',
      fileName: 'widget',
      formats: ['iife']  // Single file, self-contained
    },
    rollupOptions: {
      output: {
        inlineDynamicImports: true
      }
    }
  }
});

// Output: dist/widget.js (~50KB gzipped)
```

### CDN Deployment

```bash
# Upload to CDN
aws s3 cp dist/widget.js s3://cdn.humoniq.ai/widget.js
aws cloudfront create-invalidation --distribution-id XXX --paths "/widget.js"
```

### WebSocket Scaling

For production, use Redis for pub/sub across multiple backend instances:

```python
# Multiple backend instances sharing WebSocket state
# via Redis pub/sub (implementation in production docs)
```
