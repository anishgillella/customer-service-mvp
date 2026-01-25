"use client";

import * as React from "react";
import {
  User,
  Mail,
  Phone,
  Crown,
  Plane,
  Edit2,
  Save,
  X,
  PhoneCall,
  ChevronDown,
  ChevronUp,
  Clock,
  FileText,
  Play,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn } from "@/lib/utils";
import { CustomerDetails } from "@/lib/api";

interface CallSummary {
  transcript?: string;
  summary?: string;
  outcome?: string;
  key_topics?: string[];
  duration?: number;
  recording_url?: string;
  timestamp: Date;
}

interface CustomerPanelProps {
  customer: CustomerDetails | null;
  bookingPnr: string | null;
  callSummaries: CallSummary[];
  onSave: (data: {
    name?: string;
    email?: string;
    phone?: string;
    loyaltyTier?: string;
    bookingPnr?: string;
  }) => Promise<void>;
  onCall: () => void;
  isCallActive?: boolean;
  isCallingCustomer?: boolean;
}

const loyaltyTiers = [
  { value: "", label: "None", color: "bg-slate-100 text-slate-600" },
  { value: "bronze", label: "Bronze", color: "bg-amber-100 text-amber-700" },
  { value: "silver", label: "Silver", color: "bg-slate-200 text-slate-700" },
  { value: "gold", label: "Gold", color: "bg-yellow-100 text-yellow-700" },
  { value: "platinum", label: "Platinum", color: "bg-slate-300 text-slate-800" },
  { value: "diamond", label: "Diamond", color: "bg-cyan-100 text-cyan-700" },
];

function getAvatarColor(name: string): string {
  const colors = [
    "from-violet-500 to-purple-600",
    "from-blue-500 to-cyan-600",
    "from-emerald-500 to-teal-600",
    "from-orange-500 to-amber-600",
    "from-pink-500 to-rose-600",
  ];
  const index = (name || "").split("").reduce((acc, char) => acc + char.charCodeAt(0), 0);
  return colors[index % colors.length];
}

function getInitials(name: string): string {
  if (!name) return "?";
  const parts = name.trim().split(" ");
  if (parts.length >= 2) {
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }
  return name.slice(0, 2).toUpperCase();
}

function formatDuration(seconds?: number): string {
  if (!seconds) return "0:00";
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

function getOutcomeStyle(outcome?: string) {
  switch (outcome) {
    case "resolved":
      return "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300";
    case "escalated":
      return "bg-orange-100 text-orange-700 dark:bg-orange-950 dark:text-orange-300";
    case "callback_needed":
      return "bg-yellow-100 text-yellow-700 dark:bg-yellow-950 dark:text-yellow-300";
    case "complaint_filed":
      return "bg-red-100 text-red-700 dark:bg-red-950 dark:text-red-300";
    default:
      return "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400";
  }
}

export function CustomerPanel({
  customer,
  bookingPnr,
  callSummaries,
  onSave,
  onCall,
  isCallActive = false,
  isCallingCustomer = false,
}: CustomerPanelProps) {
  const [isEditing, setIsEditing] = React.useState(false);
  const [isSaving, setIsSaving] = React.useState(false);
  const [expandedCalls, setExpandedCalls] = React.useState<Set<number>>(new Set());
  const [editData, setEditData] = React.useState({
    name: "",
    email: "",
    phone: "",
    loyaltyTier: "",
    bookingPnr: "",
  });

  // Sync edit data when customer changes
  React.useEffect(() => {
    setEditData({
      name: customer?.name || "",
      email: customer?.email || "",
      phone: customer?.phone || "",
      loyaltyTier: customer?.loyalty_tier || "",
      bookingPnr: bookingPnr || "",
    });
  }, [customer, bookingPnr]);

  const handleSave = async () => {
    setIsSaving(true);
    try {
      await onSave(editData);
      setIsEditing(false);
    } finally {
      setIsSaving(false);
    }
  };

  const toggleCallExpanded = (index: number) => {
    setExpandedCalls((prev) => {
      const newSet = new Set(prev);
      if (newSet.has(index)) {
        newSet.delete(index);
      } else {
        newSet.add(index);
      }
      return newSet;
    });
  };

  const customerName = customer?.name || editData.name || "Unknown Customer";
  const loyaltyTier = loyaltyTiers.find(
    (t) => t.value === (customer?.loyalty_tier || editData.loyaltyTier)
  );
  const isVip = ["platinum", "diamond"].includes(customer?.loyalty_tier || editData.loyaltyTier || "");

  return (
    <div className="w-80 flex flex-col bg-white dark:bg-slate-900 border-l border-slate-200 dark:border-slate-800">
      <ScrollArea className="flex-1">
        <div className="p-4">
          {/* Customer Header */}
          <div className="text-center mb-6">
            {/* Avatar */}
            <div
              className={cn(
                "w-20 h-20 rounded-full mx-auto flex items-center justify-center text-white text-2xl font-semibold bg-gradient-to-br shadow-lg",
                getAvatarColor(customerName)
              )}
            >
              {getInitials(customerName)}
            </div>

            {/* Name & VIP Badge */}
            <div className="mt-3">
              <h3 className="text-lg font-semibold text-slate-900 dark:text-slate-100">
                {customerName}
              </h3>
              {isVip && (
                <Badge className="mt-1 bg-gradient-to-r from-amber-500 to-yellow-500 text-white">
                  <Crown className="h-3 w-3 mr-1" />
                  VIP Member
                </Badge>
              )}
            </div>

            {/* Loyalty Tier */}
            {loyaltyTier && loyaltyTier.value && (
              <Badge className={cn("mt-2", loyaltyTier.color)}>
                {loyaltyTier.label} Tier
              </Badge>
            )}
          </div>

          {/* Quick Actions */}
          <div className="flex gap-2 mb-6">
            <Button
              className={cn(
                "flex-1",
                isCallActive
                  ? "bg-emerald-600 hover:bg-emerald-700"
                  : "bg-indigo-600 hover:bg-indigo-700"
              )}
              onClick={onCall}
              disabled={isCallingCustomer || (!customer?.phone && !editData.phone)}
            >
              <PhoneCall className={cn("h-4 w-4 mr-2", isCallActive && "animate-pulse")} />
              {isCallActive ? "In Call" : isCallingCustomer ? "Calling..." : "Call"}
            </Button>
            <Button
              variant="outline"
              onClick={() => setIsEditing(!isEditing)}
              className="px-3"
            >
              {isEditing ? <X className="h-4 w-4" /> : <Edit2 className="h-4 w-4" />}
            </Button>
          </div>

          {/* Customer Info / Edit Form */}
          {isEditing ? (
            <div className="space-y-4 mb-6">
              <div>
                <Label className="text-xs text-slate-500">Name</Label>
                <Input
                  value={editData.name}
                  onChange={(e) => setEditData((p) => ({ ...p, name: e.target.value }))}
                  placeholder="Customer name"
                  className="mt-1"
                />
              </div>
              <div>
                <Label className="text-xs text-slate-500">Email</Label>
                <Input
                  type="email"
                  value={editData.email}
                  onChange={(e) => setEditData((p) => ({ ...p, email: e.target.value }))}
                  placeholder="customer@example.com"
                  className="mt-1"
                />
              </div>
              <div>
                <Label className="text-xs text-slate-500">Phone</Label>
                <Input
                  value={editData.phone}
                  onChange={(e) => setEditData((p) => ({ ...p, phone: e.target.value }))}
                  placeholder="+1 234 567 8900"
                  className="mt-1"
                />
              </div>
              <div>
                <Label className="text-xs text-slate-500">Loyalty Tier</Label>
                <select
                  value={editData.loyaltyTier}
                  onChange={(e) => setEditData((p) => ({ ...p, loyaltyTier: e.target.value }))}
                  className="mt-1 flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                >
                  {loyaltyTiers.map((tier) => (
                    <option key={tier.value} value={tier.value}>
                      {tier.label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <Label className="text-xs text-slate-500">Booking PNR</Label>
                <Input
                  value={editData.bookingPnr}
                  onChange={(e) =>
                    setEditData((p) => ({ ...p, bookingPnr: e.target.value.toUpperCase() }))
                  }
                  placeholder="ABC123"
                  className="mt-1"
                />
              </div>
              <Button className="w-full" onClick={handleSave} disabled={isSaving}>
                <Save className="h-4 w-4 mr-2" />
                {isSaving ? "Saving..." : "Save Changes"}
              </Button>
            </div>
          ) : (
            <div className="space-y-3 mb-6">
              {(customer?.email || editData.email) && (
                <div className="flex items-center gap-3 text-sm">
                  <Mail className="h-4 w-4 text-slate-400" />
                  <span className="text-slate-600 dark:text-slate-400">
                    {customer?.email || editData.email}
                  </span>
                </div>
              )}
              {(customer?.phone || editData.phone) && (
                <div className="flex items-center gap-3 text-sm">
                  <Phone className="h-4 w-4 text-slate-400" />
                  <span className="text-slate-600 dark:text-slate-400">
                    {customer?.phone || editData.phone}
                  </span>
                </div>
              )}
              {(bookingPnr || editData.bookingPnr) && (
                <div className="flex items-center gap-3 text-sm">
                  <Plane className="h-4 w-4 text-slate-400" />
                  <span className="text-slate-600 dark:text-slate-400 font-mono">
                    {bookingPnr || editData.bookingPnr}
                  </span>
                </div>
              )}
              {!customer?.email && !customer?.phone && !bookingPnr && !editData.email && !editData.phone && !editData.bookingPnr && (
                <p className="text-sm text-slate-400 text-center py-4">
                  No contact info available. Click edit to add.
                </p>
              )}
            </div>
          )}

          {/* Call History */}
          {callSummaries.length > 0 && (
            <div className="border-t border-slate-200 dark:border-slate-800 pt-4">
              <h4 className="text-sm font-semibold text-slate-900 dark:text-slate-100 mb-3">
                Call History
              </h4>
              <div className="space-y-3">
                {callSummaries.map((call, index) => (
                  <div
                    key={index}
                    className="bg-slate-50 dark:bg-slate-800/50 rounded-lg p-3"
                  >
                    {/* Call Header */}
                    <div className="flex items-center justify-between mb-2">
                      <div className="flex items-center gap-2">
                        <div className="w-8 h-8 rounded-full bg-emerald-100 dark:bg-emerald-900/50 flex items-center justify-center">
                          <Phone className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                        </div>
                        <div>
                          <p className="text-xs font-medium text-slate-700 dark:text-slate-300">
                            Voice Call
                          </p>
                          <p className="text-xs text-slate-500">
                            {call.timestamp.toLocaleTimeString()}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-1 text-xs text-slate-500">
                        <Clock className="h-3 w-3" />
                        {formatDuration(call.duration)}
                      </div>
                    </div>

                    {/* Outcome */}
                    {call.outcome && (
                      <Badge className={cn("mb-2", getOutcomeStyle(call.outcome))}>
                        {call.outcome.replace(/_/g, " ")}
                      </Badge>
                    )}

                    {/* Summary */}
                    {call.summary && (
                      <p className="text-xs text-slate-600 dark:text-slate-400 mb-2 line-clamp-2">
                        {call.summary}
                      </p>
                    )}

                    {/* Key Topics */}
                    {call.key_topics && call.key_topics.length > 0 && (
                      <div className="flex flex-wrap gap-1 mb-2">
                        {call.key_topics.slice(0, 3).map((topic, i) => (
                          <Badge
                            key={i}
                            variant="secondary"
                            className="text-xs px-1.5 py-0"
                          >
                            {topic}
                          </Badge>
                        ))}
                      </div>
                    )}

                    {/* Expand/Collapse */}
                    {call.transcript && (
                      <Button
                        variant="ghost"
                        size="sm"
                        className="w-full h-7 text-xs"
                        onClick={() => toggleCallExpanded(index)}
                      >
                        <FileText className="h-3 w-3 mr-1" />
                        {expandedCalls.has(index) ? (
                          <>
                            Hide Transcript <ChevronUp className="h-3 w-3 ml-1" />
                          </>
                        ) : (
                          <>
                            View Transcript <ChevronDown className="h-3 w-3 ml-1" />
                          </>
                        )}
                      </Button>
                    )}

                    {/* Transcript */}
                    {expandedCalls.has(index) && call.transcript && (
                      <div className="mt-2 p-2 bg-white dark:bg-slate-900 rounded text-xs max-h-40 overflow-y-auto whitespace-pre-wrap text-slate-600 dark:text-slate-400">
                        {call.transcript}
                      </div>
                    )}

                    {/* Recording */}
                    {call.recording_url && (
                      <a
                        href={call.recording_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex items-center gap-1 text-xs text-indigo-600 hover:text-indigo-700 mt-2"
                      >
                        <Play className="h-3 w-3" />
                        Listen to Recording
                      </a>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </ScrollArea>
    </div>
  );
}
