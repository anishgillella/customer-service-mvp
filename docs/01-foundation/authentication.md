# Authentication

## Overview

The platform has two distinct authentication flows:

1. **Admin Authentication** - Dashboard users (tenant employees) who manage the platform
2. **Customer Identification** - End customers who contact support

These serve different purposes and have different security requirements.

---

## Admin Authentication

### User Types

| Role | Description | Permissions |
|------|-------------|-------------|
| **admin** | Tenant administrators | Full access to all features, user management, configuration |
| **agent** | Human support agents | Handle escalated tickets, view conversations, limited settings |
| **viewer** | Read-only users | View analytics and conversations, no actions |

### Authentication Method

**Email + Password with JWT tokens**

| Component | Implementation |
|-----------|----------------|
| Password Storage | bcrypt hash with cost factor 12 |
| Token Type | JWT (JSON Web Token) |
| Token Lifetime | Access: 15 minutes, Refresh: 7 days |
| Token Storage | HTTP-only cookies (web), secure storage (mobile) |

### Session Management

| Aspect | Specification |
|--------|---------------|
| Concurrent Sessions | Allowed (up to 5 per user) |
| Session Invalidation | On password change, explicit logout, admin revocation |
| Inactivity Timeout | 30 minutes (configurable per tenant) |
| Remember Me | Extends refresh token to 30 days |

### Login Flow

1. User submits email + password
2. Server validates credentials against hashed password
3. Server checks user belongs to valid tenant
4. Server generates access token + refresh token
5. Tokens returned via HTTP-only cookies
6. Client includes tokens in subsequent requests
7. Access token refreshed automatically before expiry

### Token Payload

| Field | Description |
|-------|-------------|
| sub | User ID (UUID) |
| tenant_id | Tenant ID (UUID) |
| role | User role (admin, agent, viewer) |
| email | User email |
| iat | Issued at timestamp |
| exp | Expiration timestamp |

### Password Requirements

| Requirement | Value |
|-------------|-------|
| Minimum Length | 8 characters |
| Complexity | At least 1 uppercase, 1 lowercase, 1 number |
| Special Characters | Recommended, not required |
| Common Password Check | Reject top 10,000 common passwords |
| Password History | Cannot reuse last 5 passwords |

### Account Security

| Feature | Implementation |
|---------|----------------|
| Failed Login Lockout | 5 attempts, then 15-minute lockout |
| Brute Force Protection | Rate limit: 10 attempts per minute per IP |
| Password Reset | Email link, expires in 1 hour |
| Email Verification | Required for new accounts |
| Two-Factor Auth | Optional, TOTP-based (future enhancement) |

---

## Customer Identification

### Identification vs Authentication

Customers are **identified**, not authenticated. The goal is to match them to their booking or account, not to secure a protected resource.

| Aspect | Admin Auth | Customer ID |
|--------|------------|-------------|
| Purpose | Protect dashboard access | Match to booking/account |
| Security Level | High (full access) | Medium (limited scope) |
| Method | Email + password | PNR + Last Name or Phone |
| Persistence | Long sessions | Per-conversation |

### Identification Methods

#### Method 1: PNR + Last Name

The primary identification method for booking-related inquiries.

| Field | Format | Example |
|-------|--------|---------|
| PNR (Booking Reference) | 6 alphanumeric characters | ABC123 |
| Last Name | String, case-insensitive | Smith |

**Validation Rules:**
- PNR must exist in system
- Last name must match any passenger on booking
- Booking must belong to current tenant
- Booking must not be expired (> 30 days past travel)

#### Method 2: Phone Number

For voice and SMS channels where caller ID is available.

| Aspect | Specification |
|--------|---------------|
| Format | E.164 international format (+1234567890) |
| Matching | Exact match to customer record |
| Confidence | High (carrier-verified for voice) |

#### Method 3: Email Address

For email channel and chat widget.

| Aspect | Specification |
|--------|---------------|
| Format | Valid email address |
| Matching | Case-insensitive exact match |
| Verification | Optional email confirmation for sensitive actions |

#### Method 4: Loyalty Number

For frequent flyers or members.

| Aspect | Specification |
|--------|---------------|
| Format | Tenant-specific format |
| Matching | Exact match to customer record |
| Additional | May trigger VIP agent routing |

### Channel-Specific Identification

| Channel | Primary Method | Secondary Method | Auto-Identify |
|---------|---------------|------------------|---------------|
| Voice | Phone (Caller ID) | PNR + Last Name | Yes (if known caller) |
| Chat | Email (if logged in) | PNR + Last Name | Partial |
| Email | Sender address | PNR in subject/body | Yes |
| SMS | Phone number | - | Yes |

### Identification Flow

1. **Channel receives contact**
2. **Check for automatic identification:**
   - Voice: Match caller ID to known customers
   - Email: Match sender address
   - SMS: Match phone number
   - Chat: Check for existing session/cookie
3. **If not auto-identified, ask for details:**
   - "Can I have your booking reference?"
   - "What's the last name on the booking?"
4. **Validate provided information**
5. **Link customer to conversation**
6. **Load customer context** (past conversations, preferences, bookings)

### Verification for Sensitive Actions

Some actions require additional verification even after identification:

| Action | Verification Required |
|--------|----------------------|
| View booking details | None (after ID) |
| Check flight status | None |
| Modify booking | Confirm last 4 digits of payment card OR email confirmation |
| Cancel booking | Email confirmation with OTP |
| Request refund | Email confirmation with OTP |
| Change contact details | Email confirmation to old address |

### OTP (One-Time Password) Verification

| Aspect | Specification |
|--------|---------------|
| Delivery | Email or SMS (customer choice) |
| Length | 6 digits |
| Validity | 10 minutes |
| Attempts | 3 attempts before regeneration required |
| Rate Limit | 3 OTPs per hour per customer |

---

## API Authentication

### External API Access

For tenants integrating programmatically with the platform.

| Method | Use Case |
|--------|----------|
| API Keys | Server-to-server integration |
| OAuth 2.0 | Third-party app authorization (future) |

### API Key Structure

| Component | Description |
|-----------|-------------|
| Prefix | Environment identifier (prod_, test_) |
| Key ID | Unique identifier for the key |
| Secret | 32-character random string |

**Format:** `prod_key_abc123:secret_xyz789...`

### API Key Permissions

| Permission | Description |
|------------|-------------|
| read:bookings | Read booking data |
| write:bookings | Create/modify bookings |
| read:conversations | Read conversation history |
| write:conversations | Send messages |
| read:analytics | Access analytics data |
| admin | Full administrative access |

### API Key Management

| Feature | Specification |
|---------|---------------|
| Keys per Tenant | Up to 10 active keys |
| Key Rotation | Old key valid for 24 hours after rotation |
| Expiration | Optional, can set expiry date |
| IP Allowlist | Optional, restrict to specific IPs |
| Usage Tracking | Log all API calls per key |

### Rate Limiting

| Tier | Requests/Minute | Requests/Day |
|------|-----------------|--------------|
| Standard | 60 | 10,000 |
| Premium | 300 | 100,000 |
| Enterprise | 1,000 | Unlimited |

---

## Webhook Authentication

### Inbound Webhooks

For receiving events from external services (VAPI, Twilio).

| Service | Authentication Method |
|---------|----------------------|
| VAPI | Shared secret in header + signature verification |
| Twilio | Request signature validation |
| Email (IMAP) | Username + password (service account) |

### Webhook Signature Verification

1. Extract signature from request header
2. Compute expected signature using shared secret
3. Compare signatures (timing-safe comparison)
4. Reject if mismatch
5. Check timestamp to prevent replay attacks (5-minute window)

### Outbound Webhooks

For sending events to tenant systems.

| Aspect | Specification |
|--------|---------------|
| Authentication | Bearer token or HMAC signature |
| Retry Policy | 3 retries with exponential backoff |
| Timeout | 30 seconds |
| Signature Header | X-Webhook-Signature |

---

## Security Best Practices

### Token Security

| Practice | Implementation |
|----------|----------------|
| Secure transmission | HTTPS only, HSTS enabled |
| Token storage | HTTP-only, Secure, SameSite cookies |
| Token rotation | Refresh tokens rotated on use |
| Revocation | Maintain token blacklist for critical revocations |

### Audit Logging

All authentication events are logged:

| Event | Data Captured |
|-------|---------------|
| Login attempt | User, IP, timestamp, success/failure |
| Logout | User, timestamp |
| Password change | User, timestamp |
| API key usage | Key ID, endpoint, timestamp |
| Customer identification | Method, success, conversation ID |

### Security Headers

| Header | Value |
|--------|-------|
| Strict-Transport-Security | max-age=31536000; includeSubDomains |
| X-Content-Type-Options | nosniff |
| X-Frame-Options | DENY |
| X-XSS-Protection | 1; mode=block |
| Content-Security-Policy | Appropriate policy for dashboard |

---

## Multi-Tenant Considerations

### Tenant Isolation in Auth

| Aspect | Implementation |
|--------|----------------|
| User belongs to tenant | Enforced at database level |
| Token includes tenant_id | Cannot access other tenants |
| API keys scoped to tenant | Key only works for issuing tenant |
| Customer data isolated | Identification only within tenant |

### Cross-Tenant Access

Not supported. Each tenant is completely isolated. Super-admin access (for platform operators) is handled separately via a dedicated admin interface.

---

## Future Enhancements

| Feature | Priority | Description |
|---------|----------|-------------|
| Two-Factor Authentication | High | TOTP for admin users |
| SSO/SAML | Medium | Enterprise SSO integration |
| Biometric (Voice) | Low | Voice print verification for repeat callers |
| OAuth 2.0 Provider | Medium | Allow tenants to build integrations |
| Passwordless Auth | Medium | Magic link login for admins |
