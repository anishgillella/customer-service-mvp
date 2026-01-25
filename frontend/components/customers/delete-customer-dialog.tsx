"use client";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import type { CustomerListItem } from "@/lib/api";

interface DeleteCustomerDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  customer: CustomerListItem | null;
  onConfirm: () => Promise<void>;
  isLoading?: boolean;
}

export function DeleteCustomerDialog({
  open,
  onOpenChange,
  customer,
  onConfirm,
  isLoading = false,
}: DeleteCustomerDialogProps) {
  if (!customer) return null;

  const fullName = [customer.first_name, customer.last_name].filter(Boolean).join(" ") || "Unknown Customer";

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[425px]">
        <DialogHeader>
          <DialogTitle>Delete Customer</DialogTitle>
          <DialogDescription>
            Are you sure you want to delete <strong>{fullName}</strong>? This action cannot be undone.
            {customer.conversation_count > 0 && (
              <span className="block mt-2 text-amber-600">
                Note: This customer has {customer.conversation_count} conversation(s) that will be unlinked.
              </span>
            )}
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button
            type="button"
            variant="outline"
            onClick={() => onOpenChange(false)}
            disabled={isLoading}
          >
            Cancel
          </Button>
          <Button
            type="button"
            variant="destructive"
            onClick={onConfirm}
            disabled={isLoading}
          >
            {isLoading ? "Deleting..." : "Delete"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
