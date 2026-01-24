"use client";

import * as React from "react";
import { Phone, Monitor, Loader2 } from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface VoiceCallOptionsDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSelectBrowser: () => void;
  onSelectPhone: () => void;
  customerPhone?: string | null;
  customerName?: string | null;
  isCallingPhone?: boolean;
}

export function VoiceCallOptionsDialog({
  open,
  onOpenChange,
  onSelectBrowser,
  onSelectPhone,
  customerPhone,
  customerName,
  isCallingPhone = false,
}: VoiceCallOptionsDialogProps) {
  const hasPhone = Boolean(customerPhone);

  const formatPhoneDisplay = (phone: string) => {
    // Simple formatting - show last 4 digits masked
    if (phone.length > 4) {
      return `•••• ${phone.slice(-4)}`;
    }
    return phone;
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Start Voice Call</DialogTitle>
          <DialogDescription>
            Choose how you'd like to connect with our AI assistant
          </DialogDescription>
        </DialogHeader>

        <div className="grid gap-4 py-4">
          {/* Browser Call Option */}
          <Button
            variant="outline"
            className="h-auto p-4 justify-start gap-4"
            onClick={() => {
              onSelectBrowser();
              onOpenChange(false);
            }}
          >
            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-blue-100 text-blue-600">
              <Monitor className="h-5 w-5" />
            </div>
            <div className="text-left">
              <div className="font-medium">Talk in Browser</div>
              <div className="text-sm text-muted-foreground">
                Use your microphone for a web-based call
              </div>
            </div>
          </Button>

          {/* Phone Call Option */}
          <Button
            variant="outline"
            className={cn(
              "h-auto p-4 justify-start gap-4",
              !hasPhone && "opacity-50 cursor-not-allowed"
            )}
            onClick={() => {
              if (hasPhone) {
                onSelectPhone();
                onOpenChange(false);
              }
            }}
            disabled={!hasPhone || isCallingPhone}
          >
            <div className={cn(
              "flex h-10 w-10 items-center justify-center rounded-full",
              hasPhone ? "bg-green-100 text-green-600" : "bg-gray-100 text-gray-400"
            )}>
              {isCallingPhone ? (
                <Loader2 className="h-5 w-5 animate-spin" />
              ) : (
                <Phone className="h-5 w-5" />
              )}
            </div>
            <div className="text-left">
              <div className="font-medium">
                {isCallingPhone ? "Calling..." : "Call Me on My Phone"}
              </div>
              <div className="text-sm text-muted-foreground">
                {hasPhone ? (
                  <>
                    We'll call {customerName ? `${customerName} at ` : ""}
                    {formatPhoneDisplay(customerPhone!)}
                  </>
                ) : (
                  "No phone number on file"
                )}
              </div>
            </div>
          </Button>

          {!hasPhone && (
            <p className="text-xs text-muted-foreground text-center">
              Add a phone number to your profile to enable phone calls
            </p>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
