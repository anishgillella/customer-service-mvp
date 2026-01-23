# Tenant Configuration

## Overview

Each tenant (airline, OTA, TMC) has isolated configuration that controls branding, channels, AI behavior, and escalation rules. This document covers the configuration schema and management.

---

## Configuration Schema

### Complete Tenant Config

```python
@dataclass
class TenantConfig:
    """
    Complete tenant configuration.
    """
    # Identity
    id: UUID
    name: str
    slug: str                       # URL-friendly identifier
    type: TenantType                # airline, ota, tmc

    # Status
    status: TenantStatus            # active, suspended, trial
    created_at: datetime
    updated_at: datetime

    # Nested configurations
    branding: BrandingConfig
    channels: ChannelConfig
    ai_settings: AIConfig
    escalation: EscalationConfig
    integrations: IntegrationConfig
    policies: PolicyConfig
    notifications: NotificationConfig


class TenantType(Enum):
    AIRLINE = "airline"
    OTA = "ota"
    TMC = "tmc"


class TenantStatus(Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    TRIAL = "trial"
```

---

## Branding Configuration

```python
@dataclass
class BrandingConfig:
    """
    Visual branding settings.
    """
    # Company info
    company_name: str
    tagline: Optional[str]

    # Logo
    logo_url: str
    logo_dark_url: Optional[str]    # For dark mode
    favicon_url: Optional[str]

    # Colors
    primary_color: str              # Hex color (#0066CC)
    secondary_color: str
    accent_color: Optional[str]

    # Typography
    font_family: str = "Inter"

    # Chat widget
    widget_title: str = "Support"
    widget_subtitle: str = "We're here to help"

    # Email
    email_header_image: Optional[str]
    email_footer_text: str


# Example
branding = BrandingConfig(
    company_name="SkyWay Airlines",
    tagline="Fly Higher",
    logo_url="https://cdn.skyway.com/logo.png",
    primary_color="#0066CC",
    secondary_color="#00CC66",
    widget_title="SkyWay Support",
    widget_subtitle="How can we help you today?",
    email_footer_text="Thank you for flying with SkyWay Airlines"
)
```

---

## Channel Configuration

```python
@dataclass
class ChannelConfig:
    """
    Configuration for all communication channels.
    """
    voice: VoiceChannelConfig
    chat: ChatChannelConfig
    email: EmailChannelConfig
    sms: SMSChannelConfig


@dataclass
class VoiceChannelConfig:
    enabled: bool = False

    # Phone number
    phone_number: str = ""          # E.164 format
    vapi_assistant_id: str = ""

    # Voice settings
    voice_id: str = "rachel"        # ElevenLabs voice
    speaking_rate: float = 1.0
    voice_stability: float = 0.5

    # Messages
    welcome_message: str = "Thank you for calling {company}. How can I help you today?"
    hold_message: str = "Please hold while I look that up for you."
    transfer_message: str = "I'm connecting you with a specialist who can help."
    goodbye_message: str = "Thank you for calling. Have a great day!"

    # Operating hours
    working_hours: Optional[WorkingHours] = None
    after_hours_message: str = "We're currently closed. Please call back during business hours."

    # Call handling
    max_call_duration_minutes: int = 30
    silence_timeout_seconds: int = 10


@dataclass
class ChatChannelConfig:
    enabled: bool = True

    # Widget settings
    widget_id: str = ""             # Unique widget identifier
    position: str = "bottom-right"  # bottom-right, bottom-left
    theme: str = "light"            # light, dark, auto

    # Appearance
    button_icon: str = "chat"       # chat, help, message
    button_text: Optional[str] = None
    z_index: int = 9999

    # Behavior
    auto_open: bool = False
    auto_open_delay_seconds: int = 30
    show_typing_indicator: bool = True
    enable_file_upload: bool = True
    max_file_size_mb: int = 10
    allowed_file_types: List[str] = field(default_factory=lambda: ["image/*", "application/pdf"])

    # Messages
    welcome_message: str = "Hi! How can I help you today?"
    offline_message: str = "We're not available right now. Leave a message!"
    placeholder_text: str = "Type your message..."


@dataclass
class EmailChannelConfig:
    enabled: bool = False

    # Inbound
    inbound_address: str = ""       # support@tenant.com
    imap_host: str = ""
    imap_port: int = 993

    # Outbound
    smtp_host: str = ""
    smtp_port: int = 587
    from_address: str = ""
    from_name: str = ""
    reply_to: Optional[str] = None

    # Processing
    auto_reply: bool = True
    auto_reply_message: str = "Thank you for contacting us. We'll respond shortly."
    max_thread_age_hours: int = 72

    # Signature
    signature_html: str = ""
    signature_plain: str = ""


@dataclass
class SMSChannelConfig:
    enabled: bool = False

    # Phone number
    phone_number: str = ""          # Twilio number
    sender_id: Optional[str] = None # Alphanumeric sender ID

    # Templates (use {variable} placeholders)
    templates: Dict[str, str] = field(default_factory=lambda: {
        "delay": "SkyWay: Flight {flight} delayed {minutes} mins. New dep: {new_time}. Reply HELP for options.",
        "cancellation": "SkyWay: Flight {flight} cancelled. Call {phone} or visit {url} for rebooking.",
        "gate_change": "SkyWay: Gate change for {flight}. New gate: {gate}.",
        "checkin": "SkyWay: Online check-in open for {flight}. Check in: {url}",
        "boarding": "SkyWay: Boarding now for {flight} at gate {gate}."
    })


@dataclass
class WorkingHours:
    timezone: str = "America/New_York"
    schedule: Dict[str, DaySchedule] = None  # mon, tue, wed, thu, fri, sat, sun


@dataclass
class DaySchedule:
    enabled: bool
    start: time
    end: time
```

---

## AI Configuration

```python
@dataclass
class AIConfig:
    """
    AI behavior settings.
    """
    # Model settings
    primary_model: str = "claude-3-5-sonnet"  # Via OpenRouter
    fallback_model: str = "gpt-4o"
    temperature: float = 0.7
    max_tokens: int = 1000

    # Agent settings
    agents_enabled: List[str] = field(default_factory=lambda: [
        "main_support", "complaints", "vip_concierge"
    ])
    vip_agent_enabled: bool = True

    # Response style
    tone: str = "professional"      # professional, friendly, formal
    verbosity: str = "balanced"     # concise, balanced, detailed
    use_emojis: bool = False
    max_response_sentences: int = 5

    # Language
    primary_language: str = "en"
    supported_languages: List[str] = field(default_factory=lambda: ["en", "es", "fr"])
    auto_detect_language: bool = True

    # Knowledge base
    knowledge_search_limit: int = 5
    knowledge_min_relevance: float = 0.7

    # Tool settings
    tools_enabled: List[str] = field(default_factory=lambda: [
        "search_flights", "lookup_booking", "modify_booking",
        "get_flight_status", "get_seat_map", "select_seat",
        "search_knowledge_base", "cancel_booking"
    ])
    require_confirmation_for: List[str] = field(default_factory=lambda: [
        "modify_booking", "cancel_booking", "create_booking"
    ])

    # Safety
    pii_masking: bool = True
    content_filtering: bool = True
    max_turns_per_conversation: int = 50
```

---

## Escalation Configuration

```python
@dataclass
class EscalationConfig:
    """
    Human escalation rules.
    """
    # Sentiment triggers
    frustration_threshold: float = 0.8      # 0-1 scale
    frustration_message_count: int = 2      # Consecutive messages

    # Keyword triggers
    auto_escalate_keywords: List[str] = field(default_factory=lambda: [
        "lawyer", "sue", "legal", "court", "attorney",
        "supervisor", "manager", "human", "person",
        "ridiculous", "unacceptable", "worst"
    ])

    # Resolution triggers
    max_ai_attempts: int = 3                # Before forcing escalation
    max_tool_failures: int = 2              # Before escalation

    # VIP handling
    vip_always_offer_human: bool = True
    vip_tiers: List[str] = field(default_factory=lambda: ["gold", "platinum"])

    # Complex issue triggers
    complex_intents: List[str] = field(default_factory=lambda: [
        "eu261_claim", "legal_complaint", "injury_report",
        "discrimination", "lost_minor"
    ])

    # Escalation behavior
    escalation_message: str = (
        "I understand this is important. Let me connect you with "
        "one of our specialists who can help you better."
    )
    create_ticket: bool = True
    notify_on_escalation: List[str] = []    # Email addresses

    # Working hours for human agents
    human_available_hours: Optional[WorkingHours] = None
    outside_hours_message: str = (
        "Our specialists are currently unavailable. "
        "I've created a priority ticket and someone will "
        "contact you within 24 hours."
    )
```

---

## Integration Configuration

```python
@dataclass
class IntegrationConfig:
    """
    External service integrations.
    """
    # LLM (OpenRouter)
    openrouter_api_key: str = ""

    # Voice (VAPI)
    vapi_api_key: str = ""
    vapi_phone_number_id: str = ""

    # Flight data
    aeroapi_key: str = ""
    aviation_stack_key: str = ""

    # Memory
    mem0_api_key: str = ""
    mem0_org_id: str = ""

    # Notifications
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    sendgrid_api_key: str = ""

    # Observability
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""

    # Future: GDS/NDC
    amadeus_api_key: Optional[str] = None
    sabre_credentials: Optional[Dict] = None
```

---

## Policy Configuration

```python
@dataclass
class PolicyConfig:
    """
    Business policy automation settings.
    """
    # Refunds
    refund_auto_process: bool = False
    refund_auto_max_amount: float = 500.00
    refund_requires_approval_above: float = 500.00

    # Compensation
    compensation_auto_offer: bool = True
    compensation_types: List[str] = field(default_factory=lambda: [
        "voucher", "miles", "cash"
    ])
    eu261_auto_calculate: bool = True

    # Rebooking
    rebooking_auto_offer: bool = True
    rebooking_same_day_free: bool = True
    rebooking_max_price_increase_percent: float = 20.0

    # Baggage
    delayed_bag_expense_limit: float = 50.00  # Per day
    lost_bag_compensation_limit: float = 3500.00

    # Customer identification
    require_pnr_verification: bool = True
    require_last_name_match: bool = True
    allow_phone_verification: bool = True
```

---

## Configuration API

### Endpoints

```python
@router.get("/tenants/{tenant_id}/config")
async def get_tenant_config(
    tenant_id: UUID,
    current_user: User = Depends(get_current_admin_user)
) -> TenantConfig:
    """Get complete tenant configuration."""

    tenant = await get_tenant(tenant_id)
    if not tenant:
        raise HTTPException(404, "Tenant not found")

    return tenant.config


@router.patch("/tenants/{tenant_id}/config")
async def update_tenant_config(
    tenant_id: UUID,
    updates: Dict[str, Any],
    current_user: User = Depends(get_current_admin_user)
) -> TenantConfig:
    """Update tenant configuration (partial update)."""

    tenant = await get_tenant(tenant_id)
    if not tenant:
        raise HTTPException(404, "Tenant not found")

    # Merge updates
    updated_config = deep_merge(tenant.config.dict(), updates)

    # Validate
    try:
        new_config = TenantConfig(**updated_config)
    except ValidationError as e:
        raise HTTPException(400, str(e))

    # Save
    tenant.config = new_config
    tenant.updated_at = datetime.utcnow()
    await save_tenant(tenant)

    # Invalidate caches
    await invalidate_tenant_cache(tenant_id)

    return new_config


@router.put("/tenants/{tenant_id}/config/{section}")
async def update_config_section(
    tenant_id: UUID,
    section: str,
    data: Dict[str, Any],
    current_user: User = Depends(get_current_admin_user)
) -> Dict[str, Any]:
    """Update a specific configuration section."""

    valid_sections = [
        "branding", "channels", "ai_settings",
        "escalation", "integrations", "policies"
    ]

    if section not in valid_sections:
        raise HTTPException(400, f"Invalid section: {section}")

    tenant = await get_tenant(tenant_id)
    setattr(tenant.config, section, data)
    await save_tenant(tenant)

    return {section: data}
```

---

## Configuration Validation

```python
class ConfigValidator:
    """Validates tenant configuration."""

    def validate(self, config: TenantConfig) -> List[ValidationError]:
        errors = []

        # Validate channels
        if config.channels.voice.enabled:
            if not config.channels.voice.phone_number:
                errors.append(ValidationError(
                    field="channels.voice.phone_number",
                    message="Phone number required when voice is enabled"
                ))
            if not config.channels.voice.vapi_assistant_id:
                errors.append(ValidationError(
                    field="channels.voice.vapi_assistant_id",
                    message="VAPI assistant ID required"
                ))

        # Validate integrations
        if config.channels.sms.enabled:
            if not config.integrations.twilio_account_sid:
                errors.append(ValidationError(
                    field="integrations.twilio_account_sid",
                    message="Twilio credentials required for SMS"
                ))

        # Validate AI settings
        if config.ai_settings.temperature < 0 or config.ai_settings.temperature > 2:
            errors.append(ValidationError(
                field="ai_settings.temperature",
                message="Temperature must be between 0 and 2"
            ))

        return errors
```

---

## Configuration UI

### Settings Form Component

```typescript
interface TenantSettingsFormProps {
  config: TenantConfig;
  onSave: (updates: Partial<TenantConfig>) => Promise<void>;
}

const TenantSettingsForm: React.FC<TenantSettingsFormProps> = ({
  config,
  onSave
}) => {
  const [formData, setFormData] = useState(config);
  const [saving, setSaving] = useState(false);

  const handleSave = async () => {
    setSaving(true);
    try {
      await onSave(formData);
      toast.success('Settings saved');
    } catch (error) {
      toast.error('Failed to save settings');
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSave}>
      <Tabs defaultValue="branding">
        <TabsList>
          <TabsTrigger value="branding">Branding</TabsTrigger>
          <TabsTrigger value="channels">Channels</TabsTrigger>
          <TabsTrigger value="ai">AI Settings</TabsTrigger>
          <TabsTrigger value="escalation">Escalation</TabsTrigger>
        </TabsList>

        <TabsContent value="branding">
          <BrandingForm
            data={formData.branding}
            onChange={(branding) => setFormData({...formData, branding})}
          />
        </TabsContent>

        <TabsContent value="channels">
          <ChannelsForm
            data={formData.channels}
            onChange={(channels) => setFormData({...formData, channels})}
          />
        </TabsContent>

        {/* ... other tabs */}
      </Tabs>

      <Button type="submit" disabled={saving}>
        {saving ? 'Saving...' : 'Save Changes'}
      </Button>
    </form>
  );
};
```
