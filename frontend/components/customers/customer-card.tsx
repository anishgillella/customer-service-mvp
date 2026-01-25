"use client";

import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Crown,
  Edit,
  Mail,
  MessageCircle,
  MoreVertical,
  Phone,
  PhoneCall,
  Star,
  Trash2,
  MessageSquare,
} from "lucide-react";
import type { CustomerListItem, LoyaltyTier } from "@/lib/api";

interface CustomerCardProps {
  customer: CustomerListItem;
  onEdit: (customer: CustomerListItem) => void;
  onDelete: (customer: CustomerListItem) => void;
}

function getInitials(firstName: string | null, lastName: string | null): string {
  const first = firstName?.charAt(0)?.toUpperCase() || "";
  const last = lastName?.charAt(0)?.toUpperCase() || "";
  return first + last || "?";
}

function getAvatarColor(name: string): string {
  const colors = [
    "bg-blue-500",
    "bg-green-500",
    "bg-purple-500",
    "bg-orange-500",
    "bg-pink-500",
    "bg-cyan-500",
    "bg-indigo-500",
    "bg-teal-500",
  ];
  const hash = name.split("").reduce((acc, char) => acc + char.charCodeAt(0), 0);
  return colors[hash % colors.length];
}

function getLoyaltyBadgeVariant(tier: LoyaltyTier | null): "default" | "secondary" | "warning" | "success" {
  switch (tier) {
    case "platinum":
      return "default";
    case "gold":
      return "warning";
    case "silver":
      return "secondary";
    default:
      return "secondary";
  }
}

function formatLoyaltyTier(tier: LoyaltyTier | null): string {
  if (!tier) return "Standard";
  return tier.charAt(0).toUpperCase() + tier.slice(1);
}

function formatLastInteraction(dateStr: string | null): string {
  if (!dateStr) return "Never";
  const date = new Date(dateStr);
  const now = new Date();
  const diff = now.getTime() - date.getTime();
  const days = Math.floor(diff / (1000 * 60 * 60 * 24));

  if (days === 0) return "Today";
  if (days === 1) return "Yesterday";
  if (days < 7) return `${days} days ago`;
  if (days < 30) return `${Math.floor(days / 7)} weeks ago`;
  return `${Math.floor(days / 30)} months ago`;
}

function renderStars(rating: number | null): React.ReactNode {
  if (rating === null) return <span className="text-muted-foreground text-xs">No rating</span>;
  const stars = [];
  const fullStars = Math.round(rating);
  for (let i = 0; i < 5; i++) {
    stars.push(
      <Star
        key={i}
        className={`h-3 w-3 ${i < fullStars ? "fill-yellow-400 text-yellow-400" : "text-gray-300"}`}
      />
    );
  }
  return <div className="flex gap-0.5">{stars}</div>;
}

export function CustomerCard({ customer, onEdit, onDelete }: CustomerCardProps) {
  const fullName = [customer.first_name, customer.last_name].filter(Boolean).join(" ") || "Unknown Customer";
  const avatarColor = getAvatarColor(fullName);

  return (
    <Card className="hover:shadow-md transition-shadow">
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-3">
            <div
              className={`h-12 w-12 rounded-full ${avatarColor} flex items-center justify-center text-white font-semibold text-lg`}
            >
              {getInitials(customer.first_name, customer.last_name)}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="font-semibold text-lg">{fullName}</h3>
                {customer.is_vip && (
                  <Crown className="h-4 w-4 text-yellow-500" />
                )}
              </div>
              <Badge variant={getLoyaltyBadgeVariant(customer.loyalty_tier)} className="text-xs mt-1">
                {formatLoyaltyTier(customer.loyalty_tier)}
              </Badge>
            </div>
          </div>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" size="icon" className="h-8 w-8">
                <MoreVertical className="h-4 w-4" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem onClick={() => onEdit(customer)}>
                <Edit className="h-4 w-4 mr-2" />
                Edit
              </DropdownMenuItem>
              <DropdownMenuItem
                onClick={() => onDelete(customer)}
                className="text-destructive focus:text-destructive"
              >
                <Trash2 className="h-4 w-4 mr-2" />
                Delete
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {/* Contact Info */}
        <div className="space-y-2 text-sm">
          {customer.email && (
            <div className="flex items-center gap-2 text-muted-foreground">
              <Mail className="h-4 w-4" />
              <span className="truncate">{customer.email}</span>
            </div>
          )}
          {customer.phone && (
            <div className="flex items-center gap-2 text-muted-foreground">
              <Phone className="h-4 w-4" />
              <span>{customer.phone}</span>
            </div>
          )}
        </div>

        {/* Stats */}
        <div className="border-t pt-3">
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <p className="text-muted-foreground text-xs">Conversations</p>
              <p className="font-semibold">{customer.conversation_count}</p>
            </div>
            <div>
              <p className="text-muted-foreground text-xs">Avg. Satisfaction</p>
              {renderStars(customer.avg_satisfaction)}
            </div>
          </div>
        </div>

        {/* Channel Breakdown */}
        <div className="border-t pt-3">
          <p className="text-muted-foreground text-xs mb-2">Channel Activity</p>
          <div className="flex gap-3">
            {customer.channel_breakdown.voice > 0 && (
              <div className="flex items-center gap-1 text-sm">
                <PhoneCall className="h-4 w-4 text-green-500" />
                <span>{customer.channel_breakdown.voice}</span>
              </div>
            )}
            {customer.channel_breakdown.chat > 0 && (
              <div className="flex items-center gap-1 text-sm">
                <MessageCircle className="h-4 w-4 text-blue-500" />
                <span>{customer.channel_breakdown.chat}</span>
              </div>
            )}
            {customer.channel_breakdown.email > 0 && (
              <div className="flex items-center gap-1 text-sm">
                <Mail className="h-4 w-4 text-purple-500" />
                <span>{customer.channel_breakdown.email}</span>
              </div>
            )}
            {customer.channel_breakdown.sms > 0 && (
              <div className="flex items-center gap-1 text-sm">
                <MessageSquare className="h-4 w-4 text-orange-500" />
                <span>{customer.channel_breakdown.sms}</span>
              </div>
            )}
            {customer.channel_breakdown.voice === 0 &&
              customer.channel_breakdown.chat === 0 &&
              customer.channel_breakdown.email === 0 &&
              customer.channel_breakdown.sms === 0 && (
                <span className="text-muted-foreground text-xs">No activity</span>
              )}
          </div>
        </div>

        {/* Last Interaction */}
        <div className="border-t pt-3">
          <p className="text-muted-foreground text-xs">
            Last Interaction: <span className="text-foreground">{formatLastInteraction(customer.last_interaction)}</span>
          </p>
        </div>
      </CardContent>
    </Card>
  );
}
