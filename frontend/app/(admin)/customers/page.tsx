"use client";

import * as React from "react";
import { useAuth } from "@/lib/auth";
import {
  customersApi,
  CustomerListItem,
  CustomerCreateRequest,
  CustomerUpdateRequest,
  LoyaltyTier,
} from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { CustomerCard } from "@/components/customers/customer-card";
import { CustomerDialog } from "@/components/customers/customer-dialog";
import { DeleteCustomerDialog } from "@/components/customers/delete-customer-dialog";
import {
  Plus,
  RefreshCw,
  Search,
  Users,
  X,
  Crown,
} from "lucide-react";
import { cn } from "@/lib/utils";

export default function CustomersPage() {
  const { user, accessToken } = useAuth();

  // Customer list state
  const [customers, setCustomers] = React.useState<CustomerListItem[]>([]);
  const [total, setTotal] = React.useState(0);
  const [isLoading, setIsLoading] = React.useState(false);

  // Pagination
  const [page, setPage] = React.useState(0);
  const limit = 20;

  // Filters
  const [searchQuery, setSearchQuery] = React.useState("");
  const [loyaltyFilter, setLoyaltyFilter] = React.useState<string>("all");
  const [vipFilter, setVipFilter] = React.useState<boolean | null>(null);
  const [sortBy, setSortBy] = React.useState<"name" | "last_interaction" | "conversation_count">("last_interaction");

  // Dialog state
  const [createDialogOpen, setCreateDialogOpen] = React.useState(false);
  const [editCustomer, setEditCustomer] = React.useState<CustomerListItem | null>(null);
  const [deleteCustomer, setDeleteCustomer] = React.useState<CustomerListItem | null>(null);
  const [isSubmitting, setIsSubmitting] = React.useState(false);

  // Load customers
  const loadCustomers = React.useCallback(async () => {
    if (!accessToken) return;

    setIsLoading(true);
    try {
      const result = await customersApi.list(accessToken, {
        skip: page * limit,
        limit,
        search: searchQuery || undefined,
        loyalty_tier: loyaltyFilter !== "all" ? (loyaltyFilter as LoyaltyTier) : undefined,
        is_vip: vipFilter ?? undefined,
        sort_by: sortBy,
      });
      setCustomers(result.customers);
      setTotal(result.total);
    } catch (error) {
      console.error("Failed to load customers:", error);
    } finally {
      setIsLoading(false);
    }
  }, [accessToken, page, searchQuery, loyaltyFilter, vipFilter, sortBy]);

  // Load on mount and when filters change
  React.useEffect(() => {
    loadCustomers();
  }, [loadCustomers]);

  // Handle search submit
  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(0);
    loadCustomers();
  };

  // Handle create customer
  const handleCreate = async (data: CustomerCreateRequest) => {
    if (!accessToken) return;
    setIsSubmitting(true);
    try {
      await customersApi.create(accessToken, data);
      setCreateDialogOpen(false);
      loadCustomers();
    } catch (error) {
      console.error("Failed to create customer:", error);
      throw error;
    } finally {
      setIsSubmitting(false);
    }
  };

  // Handle update customer
  const handleUpdate = async (data: CustomerUpdateRequest) => {
    if (!accessToken || !editCustomer) return;
    setIsSubmitting(true);
    try {
      await customersApi.update(accessToken, editCustomer.id, data);
      setEditCustomer(null);
      loadCustomers();
    } catch (error) {
      console.error("Failed to update customer:", error);
      throw error;
    } finally {
      setIsSubmitting(false);
    }
  };

  // Handle delete customer
  const handleDelete = async () => {
    if (!accessToken || !deleteCustomer) return;
    setIsSubmitting(true);
    try {
      await customersApi.delete(accessToken, deleteCustomer.id);
      setDeleteCustomer(null);
      loadCustomers();
    } catch (error) {
      console.error("Failed to delete customer:", error);
      throw error;
    } finally {
      setIsSubmitting(false);
    }
  };

  // Clear all filters
  const clearFilters = () => {
    setSearchQuery("");
    setLoyaltyFilter("all");
    setVipFilter(null);
    setSortBy("last_interaction");
    setPage(0);
  };

  const hasActiveFilters = searchQuery || loyaltyFilter !== "all" || vipFilter !== null || sortBy !== "last_interaction";

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Users className="h-6 w-6" />
            Customers
          </h1>
          <p className="text-muted-foreground">
            View and manage customer profiles
          </p>
        </div>
        <Button onClick={() => setCreateDialogOpen(true)}>
          <Plus className="h-4 w-4 mr-2" />
          Add Customer
        </Button>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-4 items-center">
        {/* Search */}
        <form onSubmit={handleSearch} className="flex gap-2 flex-1 min-w-[200px] max-w-md">
          <div className="relative flex-1">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Search by name, email, or phone..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="pl-8"
            />
          </div>
          {searchQuery && (
            <Button
              type="button"
              variant="ghost"
              size="icon"
              onClick={() => {
                setSearchQuery("");
                setPage(0);
              }}
            >
              <X className="h-4 w-4" />
            </Button>
          )}
        </form>

        {/* Loyalty Tier Filter */}
        <Select value={loyaltyFilter} onValueChange={(value) => { setLoyaltyFilter(value); setPage(0); }}>
          <SelectTrigger className="w-[150px]">
            <SelectValue placeholder="Loyalty Tier" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Tiers</SelectItem>
            <SelectItem value="standard">Standard</SelectItem>
            <SelectItem value="silver">Silver</SelectItem>
            <SelectItem value="gold">Gold</SelectItem>
            <SelectItem value="platinum">Platinum</SelectItem>
          </SelectContent>
        </Select>

        {/* VIP Filter */}
        <Button
          variant={vipFilter === true ? "default" : "outline"}
          size="sm"
          onClick={() => {
            setVipFilter(vipFilter === true ? null : true);
            setPage(0);
          }}
        >
          <Crown className="h-4 w-4 mr-1" />
          VIP Only
        </Button>

        {/* Sort */}
        <Select value={sortBy} onValueChange={(value) => { setSortBy(value as typeof sortBy); setPage(0); }}>
          <SelectTrigger className="w-[180px]">
            <SelectValue placeholder="Sort by" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="last_interaction">Last Interaction</SelectItem>
            <SelectItem value="name">Name</SelectItem>
            <SelectItem value="conversation_count">Most Conversations</SelectItem>
          </SelectContent>
        </Select>

        {/* Refresh */}
        <Button variant="ghost" size="icon" onClick={loadCustomers} disabled={isLoading}>
          <RefreshCw className={cn("h-4 w-4", isLoading && "animate-spin")} />
        </Button>

        {/* Clear Filters */}
        {hasActiveFilters && (
          <Button variant="ghost" size="sm" onClick={clearFilters}>
            Clear Filters
          </Button>
        )}
      </div>

      {/* Stats Bar */}
      <div className="flex items-center gap-4 text-sm text-muted-foreground">
        <span>
          Showing {customers.length} of {total} customers
        </span>
        {total > limit && (
          <div className="flex items-center gap-2 ml-auto">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setPage(Math.max(0, page - 1))}
              disabled={page === 0}
            >
              Previous
            </Button>
            <span>
              Page {page + 1} of {Math.ceil(total / limit)}
            </span>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setPage(page + 1)}
              disabled={(page + 1) * limit >= total}
            >
              Next
            </Button>
          </div>
        )}
      </div>

      {/* Customer Grid */}
      {isLoading ? (
        // Loading skeleton
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {[...Array(8)].map((_, i) => (
            <div
              key={i}
              className="h-[280px] rounded-lg border bg-muted animate-pulse"
            />
          ))}
        </div>
      ) : customers.length === 0 ? (
        // Empty state
        <div className="flex flex-col items-center justify-center py-16 text-muted-foreground">
          <Users className="h-16 w-16 mb-4 opacity-50" />
          <p className="text-lg font-medium">No customers found</p>
          {hasActiveFilters ? (
            <>
              <p className="text-sm mt-1">Try adjusting your filters</p>
              <Button variant="link" onClick={clearFilters} className="mt-2">
                Clear all filters
              </Button>
            </>
          ) : (
            <>
              <p className="text-sm mt-1">Get started by adding your first customer</p>
              <Button className="mt-4" onClick={() => setCreateDialogOpen(true)}>
                <Plus className="h-4 w-4 mr-2" />
                Add Customer
              </Button>
            </>
          )}
        </div>
      ) : (
        // Customer cards grid
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {customers.map((customer) => (
            <CustomerCard
              key={customer.id}
              customer={customer}
              onEdit={setEditCustomer}
              onDelete={setDeleteCustomer}
            />
          ))}
        </div>
      )}

      {/* Create Dialog */}
      <CustomerDialog
        open={createDialogOpen}
        onOpenChange={setCreateDialogOpen}
        customer={null}
        onSubmit={handleCreate}
        isLoading={isSubmitting}
      />

      {/* Edit Dialog */}
      <CustomerDialog
        open={!!editCustomer}
        onOpenChange={(open) => !open && setEditCustomer(null)}
        customer={editCustomer}
        onSubmit={handleUpdate}
        isLoading={isSubmitting}
      />

      {/* Delete Dialog */}
      <DeleteCustomerDialog
        open={!!deleteCustomer}
        onOpenChange={(open) => !open && setDeleteCustomer(null)}
        customer={deleteCustomer}
        onConfirm={handleDelete}
        isLoading={isSubmitting}
      />
    </div>
  );
}
