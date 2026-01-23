# Tools Reference

## Overview

Tools are functions that AI agents can invoke to retrieve information or perform actions. This document provides a comprehensive reference for all available tools, including their parameters, return values, and usage examples.

---

## Tool Design Principles

### 1. Clear Purpose
Each tool does one thing well. Complex operations are composed of multiple tool calls.

### 2. Descriptive Names
Tool names describe what they do: `get_flight_status`, `modify_booking`, `search_flights`.

### 3. Structured I/O
All tools use structured input (parameters) and output (JSON responses).

### 4. Error Handling
Tools return clear error messages that help the agent adapt its approach.

### 5. Tenant Context
Tools automatically operate within the current tenant's context.

---

## Tool Categories

| Category | Purpose | Tools |
|----------|---------|-------|
| **Flight Data** | Real-time flight information | `get_flight_status`, `search_flights`, `get_airport_info` |
| **Booking Management** | CRUD operations on bookings | `lookup_booking`, `create_booking`, `modify_booking`, `cancel_booking` |
| **Ancillaries** | Add-ons to bookings | `get_seat_map`, `select_seat`, `add_baggage`, `add_meal` |
| **Check-in** | Check-in process | `process_checkin`, `get_boarding_pass` |
| **Knowledge** | RAG search | `search_knowledge_base` |
| **Memory** | Customer context | `get_customer_memory`, `store_customer_memory` |
| **Loyalty** | Frequent flyer | `get_loyalty_info`, `add_bonus_miles` |
| **Complaints** | Issue handling | `log_complaint`, `check_eu261_eligibility`, `calculate_compensation`, `offer_compensation` |
| **Notifications** | Outbound comms | `send_notification` |
| **Escalation** | Human handoff | `escalate_to_human`, `transfer_to_complaints`, `transfer_to_vip` |

---

## Flight Data Tools

### get_flight_status

Retrieves real-time status for a specific flight.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `flight_number` | string | Yes | Flight number (e.g., "AA123") |
| `date` | string | Yes | Flight date in YYYY-MM-DD format |

**Returns:**

```json
{
  "flight_number": "AA123",
  "airline": "American Airlines",
  "status": "delayed",
  "origin": {
    "code": "JFK",
    "name": "John F. Kennedy International Airport",
    "city": "New York",
    "terminal": "4",
    "gate": "B22"
  },
  "destination": {
    "code": "LAX",
    "name": "Los Angeles International Airport",
    "city": "Los Angeles",
    "terminal": "4",
    "gate": "45A"
  },
  "scheduled": {
    "departure": "2024-01-20T14:30:00-05:00",
    "arrival": "2024-01-20T17:45:00-08:00"
  },
  "estimated": {
    "departure": "2024-01-20T16:30:00-05:00",
    "arrival": "2024-01-20T19:45:00-08:00"
  },
  "delay_minutes": 120,
  "delay_reason": "Weather conditions at destination",
  "aircraft": {
    "type": "Boeing 737-800",
    "registration": "N12345"
  },
  "last_updated": "2024-01-20T12:15:00Z"
}
```

**Possible Statuses:**
- `scheduled` - On schedule
- `delayed` - Delayed departure
- `boarding` - Currently boarding
- `departed` - In flight
- `landed` - Arrived at destination
- `cancelled` - Flight cancelled
- `diverted` - Diverted to alternate airport

**Errors:**

| Error Code | Description |
|------------|-------------|
| `FLIGHT_NOT_FOUND` | No flight found for given number and date |
| `INVALID_DATE` | Date format invalid or out of range |
| `API_ERROR` | External API unavailable |

**Usage Example:**

```
Agent: Let me check the status of your flight.
[Calls get_flight_status(flight_number="AA123", date="2024-01-20")]
Agent: Your flight AA123 is currently showing a 2-hour delay due to weather
       conditions. The new departure time is 4:30 PM instead of 2:30 PM.
```

---

### search_flights

Searches for available flights between two airports.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `origin` | string | Yes | Origin airport code (e.g., "JFK") |
| `destination` | string | Yes | Destination airport code (e.g., "LAX") |
| `departure_date` | string | Yes | Departure date (YYYY-MM-DD) |
| `return_date` | string | No | Return date for round trip |
| `passengers` | object | Yes | Passenger counts |
| `cabin_class` | string | No | "economy", "premium_economy", "business", "first" |
| `direct_only` | boolean | No | Only show non-stop flights |
| `max_results` | integer | No | Maximum results (default: 10) |

**Passengers Object:**

```json
{
  "adults": 1,
  "children": 0,
  "infants": 0
}
```

**Returns:**

```json
{
  "search_id": "search_abc123",
  "flights": [
    {
      "id": "flight_offer_1",
      "segments": [
        {
          "flight_number": "AA123",
          "airline": "American Airlines",
          "origin": "JFK",
          "destination": "LAX",
          "departure": "2024-01-20T08:00:00-05:00",
          "arrival": "2024-01-20T11:15:00-08:00",
          "duration": "PT6H15M",
          "aircraft": "Boeing 737-800",
          "cabin_class": "economy"
        }
      ],
      "stops": 0,
      "total_duration": "PT6H15M",
      "pricing": {
        "total": 349.00,
        "currency": "USD",
        "breakdown": {
          "base_fare": 299.00,
          "taxes": 45.00,
          "fees": 5.00
        }
      },
      "seats_available": 23,
      "fare_rules": {
        "changeable": true,
        "change_fee": 75.00,
        "refundable": false
      }
    }
  ],
  "filters": {
    "airlines": ["AA", "UA", "DL"],
    "stops": [0, 1, 2],
    "price_range": {"min": 299, "max": 1250},
    "departure_times": {"earliest": "06:00", "latest": "22:00"}
  }
}
```

**Usage Example:**

```
Customer: I need to fly from New York to LA next Tuesday
Agent: Let me search for flights for you.
[Calls search_flights(origin="JFK", destination="LAX", departure_date="2024-01-23",
                       passengers={"adults": 1})]
Agent: I found several options. The earliest is an American Airlines flight
       departing at 8:00 AM, arriving at 11:15 AM local time, for $349.
       There's also a midday option at 1:30 PM for $299. Which works better?
```

---

### get_airport_info

Retrieves information about an airport.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `airport_code` | string | Yes | IATA airport code (e.g., "JFK") |

**Returns:**

```json
{
  "code": "JFK",
  "name": "John F. Kennedy International Airport",
  "city": "New York",
  "country": "United States",
  "timezone": "America/New_York",
  "terminals": ["1", "2", "4", "5", "7", "8"],
  "coordinates": {
    "latitude": 40.6413,
    "longitude": -73.7781
  },
  "contact": {
    "phone": "+1-718-244-4444",
    "website": "https://www.jfkairport.com"
  },
  "facilities": ["lounges", "wifi", "restaurants", "shops", "currency_exchange"]
}
```

---

## Booking Management Tools

### lookup_booking

Retrieves booking details by PNR and last name.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `pnr` | string | Yes | 6-character booking reference |
| `last_name` | string | Yes | Last name on booking |

**Returns:**

```json
{
  "pnr": "ABC123",
  "status": "confirmed",
  "created_at": "2024-01-10T15:30:00Z",
  "contact": {
    "email": "john.smith@email.com",
    "phone": "+1-555-123-4567"
  },
  "passengers": [
    {
      "id": "pax_1",
      "first_name": "John",
      "last_name": "Smith",
      "type": "adult",
      "date_of_birth": "1985-06-15",
      "seat_preferences": "window",
      "meal_preferences": "vegetarian",
      "loyalty_number": "AA123456789"
    },
    {
      "id": "pax_2",
      "first_name": "Jane",
      "last_name": "Smith",
      "type": "adult",
      "date_of_birth": "1987-03-22"
    }
  ],
  "segments": [
    {
      "id": "seg_1",
      "flight_number": "AA123",
      "origin": "JFK",
      "destination": "LAX",
      "departure": "2024-01-20T14:30:00-05:00",
      "arrival": "2024-01-20T17:45:00-08:00",
      "cabin_class": "economy",
      "status": "confirmed",
      "seats": [
        {"passenger_id": "pax_1", "seat": "14A"},
        {"passenger_id": "pax_2", "seat": "14B"}
      ]
    }
  ],
  "pricing": {
    "total": 698.00,
    "currency": "USD",
    "paid": true,
    "breakdown": {
      "base_fare": 598.00,
      "taxes": 90.00,
      "fees": 10.00,
      "ancillaries": 0.00
    }
  },
  "ancillaries": {
    "baggage": [
      {"passenger_id": "pax_1", "quantity": 1, "weight": "23kg"}
    ],
    "seats": [
      {"passenger_id": "pax_1", "seat": "14A", "price": 0},
      {"passenger_id": "pax_2", "seat": "14B", "price": 0}
    ]
  },
  "checkin": {
    "available": true,
    "opens_at": "2024-01-19T14:30:00-05:00",
    "status": "not_checked_in"
  }
}
```

**Errors:**

| Error Code | Description |
|------------|-------------|
| `BOOKING_NOT_FOUND` | No booking matches PNR + last name |
| `BOOKING_EXPIRED` | Booking is too old (>30 days past travel) |
| `ACCESS_DENIED` | Booking belongs to different tenant |

---

### modify_booking

Modifies an existing booking (dates, route, passengers).

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `pnr` | string | Yes | Booking reference |
| `modifications` | object | Yes | Changes to apply |

**Modifications Object:**

```json
{
  "segments": [
    {
      "segment_id": "seg_1",
      "action": "change",
      "new_flight": {
        "flight_number": "AA456",
        "date": "2024-01-25"
      }
    }
  ],
  "passengers": {
    "add": [
      {
        "first_name": "Bob",
        "last_name": "Smith",
        "type": "adult",
        "date_of_birth": "1990-01-01"
      }
    ],
    "remove": ["pax_3"]
  }
}
```

**Returns:**

```json
{
  "success": true,
  "pnr": "ABC123",
  "modifications_applied": [
    "Changed flight from AA123 to AA456 on 2024-01-25",
    "Added passenger Bob Smith"
  ],
  "price_difference": {
    "amount": 125.00,
    "currency": "USD",
    "breakdown": {
      "fare_difference": 50.00,
      "change_fee": 75.00
    }
  },
  "new_total": 823.00,
  "payment_required": true,
  "confirmation_sent": false,
  "updated_booking": { /* Full booking object */ }
}
```

**Errors:**

| Error Code | Description |
|------------|-------------|
| `BOOKING_NOT_FOUND` | Booking doesn't exist |
| `MODIFICATION_NOT_ALLOWED` | Fare rules don't allow change |
| `FLIGHT_NOT_AVAILABLE` | New flight is full |
| `INVALID_PASSENGER` | Passenger data invalid |

---

### cancel_booking

Cancels a booking and calculates refund if applicable.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `pnr` | string | Yes | Booking reference |
| `reason` | string | No | Cancellation reason |

**Returns:**

```json
{
  "success": true,
  "pnr": "ABC123",
  "cancellation_reference": "CXL789456",
  "refund": {
    "eligible": true,
    "amount": 523.00,
    "currency": "USD",
    "method": "original_payment",
    "processing_time": "5-7 business days",
    "breakdown": {
      "fare_refund": 598.00,
      "taxes_refund": 90.00,
      "cancellation_fee": -165.00
    }
  },
  "confirmation_sent": true
}
```

---

## Ancillary Tools

### get_seat_map

Retrieves the seat map for a flight.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `flight_number` | string | Yes | Flight number |
| `date` | string | Yes | Flight date |
| `cabin_class` | string | No | Filter by cabin |

**Returns:**

```json
{
  "flight_number": "AA123",
  "aircraft": "Boeing 737-800",
  "cabins": [
    {
      "class": "business",
      "rows": [
        {
          "number": 1,
          "seats": [
            {"code": "1A", "available": true, "price": 0, "features": ["window", "extra_legroom"]},
            {"code": "1B", "available": false, "features": ["aisle"]},
            {"code": "1C", "available": true, "price": 0, "features": ["aisle"]},
            {"code": "1D", "available": true, "price": 0, "features": ["window"]}
          ]
        }
      ]
    },
    {
      "class": "economy",
      "rows": [
        {
          "number": 10,
          "is_exit_row": false,
          "has_extra_legroom": false,
          "seats": [
            {"code": "10A", "available": true, "price": 15, "features": ["window"]},
            {"code": "10B", "available": true, "price": 0, "features": ["middle"]},
            {"code": "10C", "available": false, "features": ["aisle"]},
            {"code": "10D", "available": true, "price": 0, "features": ["aisle"]},
            {"code": "10E", "available": true, "price": 0, "features": ["middle"]},
            {"code": "10F", "available": true, "price": 15, "features": ["window"]}
          ]
        }
      ]
    }
  ],
  "legend": {
    "available": "Can be selected",
    "unavailable": "Already assigned or blocked",
    "extra_legroom": "Additional legroom",
    "exit_row": "Emergency exit row - restrictions apply"
  }
}
```

---

### select_seat

Assigns a seat to a passenger.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `pnr` | string | Yes | Booking reference |
| `segment_id` | string | Yes | Flight segment ID |
| `passenger_id` | string | Yes | Passenger ID |
| `seat_code` | string | Yes | Seat code (e.g., "14A") |

**Returns:**

```json
{
  "success": true,
  "seat_assigned": "14A",
  "passenger": "John Smith",
  "flight": "AA123 on 2024-01-20",
  "price": {
    "amount": 15.00,
    "currency": "USD",
    "charged": true
  },
  "previous_seat": "auto-assigned"
}
```

---

### add_baggage

Adds checked baggage to a booking.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `pnr` | string | Yes | Booking reference |
| `passenger_id` | string | Yes | Passenger ID |
| `quantity` | integer | Yes | Number of bags |
| `weight_category` | string | No | "standard" (23kg) or "heavy" (32kg) |

**Returns:**

```json
{
  "success": true,
  "baggage_added": {
    "quantity": 1,
    "weight": "23kg",
    "passenger": "John Smith"
  },
  "price": {
    "amount": 35.00,
    "currency": "USD",
    "per_bag": 35.00
  },
  "total_baggage": {
    "checked": 2,
    "carry_on": 1
  }
}
```

---

## Check-in Tools

### process_checkin

Processes online check-in for a booking.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `pnr` | string | Yes | Booking reference |
| `passenger_ids` | array | No | Specific passengers (default: all) |

**Returns:**

```json
{
  "success": true,
  "checkin_status": "complete",
  "passengers": [
    {
      "passenger_id": "pax_1",
      "name": "John Smith",
      "status": "checked_in",
      "seat": "14A",
      "boarding_position": "Group 3"
    },
    {
      "passenger_id": "pax_2",
      "name": "Jane Smith",
      "status": "checked_in",
      "seat": "14B",
      "boarding_position": "Group 3"
    }
  ],
  "boarding_passes_available": true,
  "next_steps": [
    "Boarding passes have been sent to john.smith@email.com",
    "Arrive at airport at least 2 hours before departure",
    "Proceed to security with mobile or printed boarding pass"
  ]
}
```

**Errors:**

| Error Code | Description |
|------------|-------------|
| `CHECKIN_NOT_OPEN` | Check-in window not yet open |
| `CHECKIN_CLOSED` | Check-in window has closed |
| `DOCUMENTS_REQUIRED` | Travel documents need verification |
| `PAYMENT_REQUIRED` | Outstanding balance on booking |

---

### get_boarding_pass

Generates boarding pass for checked-in passengers.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `pnr` | string | Yes | Booking reference |
| `passenger_id` | string | No | Specific passenger |
| `format` | string | No | "pdf", "pkpass", "link" |

**Returns:**

```json
{
  "success": true,
  "boarding_passes": [
    {
      "passenger": "John Smith",
      "flight": "AA123",
      "date": "2024-01-20",
      "departure": "14:30",
      "gate": "B22",
      "seat": "14A",
      "boarding_group": "3",
      "barcode": "M1SMITH/JOHN          EABC123 JFKLAXAA 0123...",
      "download_url": "https://api.example.com/boarding-pass/abc123.pdf",
      "expires_at": "2024-01-20T18:00:00Z"
    }
  ]
}
```

---

## Knowledge & Memory Tools

### search_knowledge_base

Searches the tenant's knowledge base using semantic search.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `query` | string | Yes | Search query |
| `category` | string | No | Filter by category |
| `limit` | integer | No | Max results (default: 5) |

**Returns:**

```json
{
  "results": [
    {
      "id": "doc_123",
      "title": "Baggage Allowance Policy",
      "category": "policy",
      "content": "Economy passengers are entitled to one carry-on bag (max 10kg) and one personal item. Checked baggage must be purchased separately...",
      "relevance_score": 0.92,
      "last_updated": "2024-01-15"
    },
    {
      "id": "doc_456",
      "title": "Oversized Baggage FAQ",
      "category": "faq",
      "content": "Sports equipment and musical instruments are subject to special handling...",
      "relevance_score": 0.78,
      "last_updated": "2024-01-10"
    }
  ],
  "query_understood_as": "baggage policies and allowances"
}
```

---

### get_customer_memory

Retrieves stored memories about a customer from Mem0.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `customer_id` | string | Yes | Customer identifier |

**Returns:**

```json
{
  "customer_id": "cust_123",
  "memories": {
    "preferences": {
      "seat": "window",
      "meal": "vegetarian",
      "communication": "email",
      "language": "English"
    },
    "travel_patterns": {
      "frequent_routes": ["JFK-LAX", "JFK-LHR"],
      "typical_cabin": "economy",
      "books_in_advance_days": 14
    },
    "past_issues": [
      {
        "date": "2023-11-15",
        "type": "delayed_baggage",
        "resolution": "delivered_next_day",
        "satisfaction": "positive"
      }
    ],
    "notes": [
      "Mentioned traveling for daughter's graduation in May 2024",
      "Prefers morning flights"
    ]
  },
  "last_interaction": "2024-01-05T10:30:00Z"
}
```

---

### store_customer_memory

Stores a new memory about a customer.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `customer_id` | string | Yes | Customer identifier |
| `memory_type` | string | Yes | "preference", "note", "issue" |
| `content` | object | Yes | Memory content |

**Returns:**

```json
{
  "success": true,
  "memory_id": "mem_789",
  "stored": {
    "type": "preference",
    "content": {"seat": "aisle"},
    "timestamp": "2024-01-20T15:30:00Z"
  }
}
```

---

## Complaint & Compensation Tools

### log_complaint

Records a customer complaint.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `pnr` | string | No | Related booking |
| `category` | string | Yes | Complaint category |
| `description` | string | Yes | Complaint details |
| `severity` | string | No | "low", "medium", "high" |

**Categories:**
- `flight_delay`
- `flight_cancellation`
- `baggage_lost`
- `baggage_damaged`
- `service_quality`
- `overbooking`
- `other`

**Returns:**

```json
{
  "complaint_id": "COMP-2024-001234",
  "status": "logged",
  "category": "flight_delay",
  "severity": "medium",
  "created_at": "2024-01-20T15:30:00Z",
  "estimated_response": "24-48 hours if escalated"
}
```

---

### check_eu261_eligibility

Checks if a flight disruption qualifies for EU261 compensation.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `pnr` | string | Yes | Booking reference |
| `disruption_type` | string | Yes | "delay", "cancellation", "denied_boarding" |
| `segment_id` | string | No | Specific segment |

**Returns:**

```json
{
  "eligible": true,
  "regulation": "EU261/2004",
  "flight_details": {
    "flight_number": "AA123",
    "route": "JFK-LHR",
    "distance_km": 5540,
    "scheduled_departure": "2024-01-20T14:30:00Z",
    "actual_departure": "2024-01-20T18:45:00Z",
    "delay_minutes": 255
  },
  "eligibility_analysis": {
    "eu_departure_or_arrival": true,
    "eu_carrier_or_departure": true,
    "delay_threshold_met": true,
    "within_claim_period": true,
    "extraordinary_circumstances": false
  },
  "compensation": {
    "amount": 600,
    "currency": "EUR",
    "category": "Long-haul (>3500km) with 4+ hour delay"
  },
  "notes": [
    "Flight departed from EU and delay exceeds 4 hours",
    "No extraordinary circumstances identified",
    "Customer is entitled to full compensation"
  ]
}
```

**When NOT Eligible:**

```json
{
  "eligible": false,
  "reason": "extraordinary_circumstances",
  "details": "Flight delayed due to severe weather conditions, which is classified as extraordinary circumstances under EU261.",
  "alternatives_offered": [
    "Rebooking at no cost",
    "Partial refund for unused segments",
    "Travel voucher as goodwill gesture"
  ]
}
```

---

### offer_compensation

Offers compensation to a customer.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `pnr` | string | No | Related booking |
| `compensation_type` | string | Yes | Type of compensation |
| `amount` | number | Yes | Amount (for monetary) |
| `currency` | string | No | Currency code |
| `reason` | string | Yes | Reason for compensation |

**Compensation Types:**
- `monetary` - Cash refund
- `voucher` - Travel voucher
- `miles` - Frequent flyer miles
- `upgrade` - Cabin upgrade
- `lounge_pass` - Lounge access

**Returns:**

```json
{
  "offer_id": "OFFER-2024-005678",
  "status": "pending_acceptance",
  "offer_details": {
    "type": "monetary",
    "amount": 600,
    "currency": "EUR",
    "reason": "EU261 compensation for 4+ hour delay"
  },
  "delivery_method": "Bank transfer to original payment method",
  "processing_time": "5-10 business days after acceptance",
  "expires_at": "2024-02-20T00:00:00Z",
  "acceptance_required": true
}
```

---

## Notification Tools

### send_notification

Sends a notification to a customer.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `recipient` | object | Yes | Recipient details |
| `channel` | string | Yes | "email", "sms", "both" |
| `template` | string | Yes | Notification template |
| `variables` | object | No | Template variables |

**Returns:**

```json
{
  "success": true,
  "notifications_sent": [
    {
      "channel": "email",
      "recipient": "john.smith@email.com",
      "status": "sent",
      "message_id": "msg_abc123"
    }
  ],
  "template_used": "booking_confirmation"
}
```

**Available Templates:**
- `booking_confirmation`
- `booking_modification`
- `booking_cancellation`
- `checkin_reminder`
- `flight_delay_alert`
- `gate_change_alert`
- `boarding_reminder`
- `compensation_offer`

---

## Escalation Tools

### escalate_to_human

Creates a support ticket for human agent handling.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `reason` | string | Yes | Escalation reason |
| `priority` | string | No | "low", "medium", "high", "urgent" |
| `summary` | string | Yes | AI-generated context summary |
| `suggested_resolution` | string | No | AI's suggested approach |

**Returns:**

```json
{
  "ticket_id": "TKT-2024-001234",
  "status": "created",
  "priority": "high",
  "queue_position": 3,
  "estimated_response": "Within 2 hours",
  "customer_message": "I've created a support ticket for you. A specialist will review your case and reach out within 2 hours. Your reference number is TKT-2024-001234."
}
```

---

### transfer_to_complaints

Transfers the conversation to the Complaints Agent.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `reason` | string | Yes | Transfer reason |
| `context_summary` | string | No | Summary for receiving agent |

**Returns:**

```json
{
  "success": true,
  "transferred_to": "complaints_agent",
  "context_preserved": true,
  "customer_notified": false
}
```

**Note:** For voice channel, this triggers a VAPI squad handoff with seamless voice transition.

---

### transfer_to_vip

Transfers the conversation to the VIP Concierge Agent.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `reason` | string | Yes | Transfer reason |
| `vip_tier` | string | No | Customer's VIP tier |

**Returns:**

```json
{
  "success": true,
  "transferred_to": "vip_concierge_agent",
  "context_preserved": true,
  "customer_notified": false
}
```

---

## Loyalty Tools

### get_loyalty_info

Retrieves customer's loyalty program information.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `loyalty_number` | string | Yes | Loyalty program number |

**Returns:**

```json
{
  "member_number": "AA123456789",
  "name": "John Smith",
  "tier": "Gold",
  "tier_since": "2023-01-01",
  "tier_expires": "2025-01-01",
  "balance": {
    "available_miles": 125000,
    "pending_miles": 5000,
    "miles_expiring": {
      "amount": 10000,
      "date": "2024-06-30"
    }
  },
  "qualification": {
    "elite_miles_ytd": 45000,
    "segments_ytd": 32,
    "miles_to_next_tier": 30000
  },
  "benefits": [
    "Priority boarding",
    "Free checked bag",
    "Lounge access",
    "Upgrade priority"
  ]
}
```

---

### add_bonus_miles

Adds bonus miles to a customer's loyalty account.

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `loyalty_number` | string | Yes | Loyalty program number |
| `miles` | integer | Yes | Miles to add |
| `reason` | string | Yes | Reason for bonus |
| `expiration_months` | integer | No | Months until expiration |

**Returns:**

```json
{
  "success": true,
  "miles_added": 10000,
  "reason": "Service recovery - delayed baggage",
  "new_balance": 135000,
  "transaction_id": "MILES-2024-001234"
}
```

---

## Error Handling

### Standard Error Response

All tools return errors in a consistent format:

```json
{
  "success": false,
  "error": {
    "code": "BOOKING_NOT_FOUND",
    "message": "No booking found with PNR ABC123 and last name Smith",
    "details": {
      "pnr_provided": "ABC123",
      "last_name_provided": "Smith"
    },
    "suggestions": [
      "Verify the booking reference is correct (6 characters)",
      "Check that the last name matches exactly as on the booking",
      "The booking may have been made under a different name"
    ]
  }
}
```

### Common Error Codes

| Code | Description | Agent Action |
|------|-------------|--------------|
| `BOOKING_NOT_FOUND` | Booking doesn't exist | Ask customer to verify details |
| `FLIGHT_NOT_FOUND` | Flight doesn't exist | Verify flight number and date |
| `INVALID_PARAMETERS` | Bad input | Check and correct parameters |
| `UNAUTHORIZED` | Access denied | Verify customer identity |
| `SERVICE_UNAVAILABLE` | External API down | Inform customer, try again |
| `RATE_LIMITED` | Too many requests | Wait and retry |
| `BUSINESS_RULE_VIOLATION` | Action not allowed | Explain policy to customer |

---

## Tool Implementation Notes

### Idempotency

Tools that modify state include idempotency:

```python
@tool
async def modify_booking(
    pnr: str,
    modifications: dict,
    idempotency_key: str = None  # Auto-generated if not provided
) -> dict:
    """
    Modifications with same idempotency_key return same result
    without re-executing the action.
    """
```

### Timeout Handling

| Tool Category | Default Timeout | Retry Strategy |
|---------------|-----------------|----------------|
| Read operations | 5 seconds | 2 retries |
| Write operations | 10 seconds | 1 retry |
| External APIs | 15 seconds | 2 retries with backoff |

### Audit Logging

All tool calls are logged:

```json
{
  "timestamp": "2024-01-20T15:30:00Z",
  "tool": "modify_booking",
  "conversation_id": "conv_123",
  "tenant_id": "tenant_456",
  "agent": "main_support",
  "parameters": {"pnr": "ABC123", "modifications": {...}},
  "result": "success",
  "duration_ms": 245
}
```
