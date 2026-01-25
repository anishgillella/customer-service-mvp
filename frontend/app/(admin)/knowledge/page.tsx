"use client";

import { useState, useEffect, useCallback } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  BookOpen,
  FileText,
  Plus,
  Search,
  Eye,
  EyeOff,
  ScrollText,
  HelpCircle,
  Package,
} from "lucide-react";
import { KnowledgeCard } from "@/components/knowledge/knowledge-card";
import { KnowledgeDialog } from "@/components/knowledge/knowledge-dialog";
import {
  knowledgeApi,
  type KnowledgeDocumentListItem,
  type KnowledgeDocumentResponse,
  type KnowledgeDocumentCreateRequest,
  type KnowledgeDocumentUpdateRequest,
  type KnowledgeStatsResponse,
  type DocumentCategory,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";

const categoryIcons: Record<DocumentCategory, React.ReactNode> = {
  policy: <ScrollText className="h-4 w-4" />,
  faq: <HelpCircle className="h-4 w-4" />,
  procedure: <FileText className="h-4 w-4" />,
  product: <Package className="h-4 w-4" />,
  general: <BookOpen className="h-4 w-4" />,
};

const categoryColors: Record<DocumentCategory, string> = {
  policy: "bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200",
  faq: "bg-purple-100 text-purple-800 dark:bg-purple-900 dark:text-purple-200",
  procedure: "bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200",
  product: "bg-orange-100 text-orange-800 dark:bg-orange-900 dark:text-orange-200",
  general: "bg-gray-100 text-gray-800 dark:bg-gray-800 dark:text-gray-200",
};

function formatCategory(category: DocumentCategory): string {
  return category.charAt(0).toUpperCase() + category.slice(1);
}

export default function KnowledgePage() {
  const { accessToken } = useAuth();
  const [documents, setDocuments] = useState<KnowledgeDocumentListItem[]>([]);
  const [stats, setStats] = useState<KnowledgeStatsResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [categoryFilter, setCategoryFilter] = useState<string>("all");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [total, setTotal] = useState(0);

  // Dialog states
  const [isCreateDialogOpen, setIsCreateDialogOpen] = useState(false);
  const [editDocument, setEditDocument] = useState<KnowledgeDocumentResponse | null>(null);
  const [viewDocument, setViewDocument] = useState<KnowledgeDocumentResponse | null>(null);
  const [deleteDocument, setDeleteDocument] = useState<KnowledgeDocumentListItem | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const fetchDocuments = useCallback(async () => {
    if (!accessToken) return;

    setIsLoading(true);
    try {
      const params: Record<string, string | number | boolean> = {
        limit: 100,
      };

      if (searchQuery) {
        params.search = searchQuery;
      }
      if (categoryFilter && categoryFilter !== "all") {
        params.category = categoryFilter;
      }
      if (statusFilter === "published") {
        params.published = true;
      } else if (statusFilter === "draft") {
        params.published = false;
      }

      const response = await knowledgeApi.list(accessToken, params);
      setDocuments(response.documents);
      setTotal(response.total);
    } catch (error) {
      console.error("Failed to fetch documents:", error);
    } finally {
      setIsLoading(false);
    }
  }, [accessToken, searchQuery, categoryFilter, statusFilter]);

  const fetchStats = useCallback(async () => {
    if (!accessToken) return;

    try {
      const response = await knowledgeApi.getStats(accessToken);
      setStats(response);
    } catch (error) {
      console.error("Failed to fetch stats:", error);
    }
  }, [accessToken]);

  useEffect(() => {
    fetchDocuments();
    fetchStats();
  }, [fetchDocuments, fetchStats]);

  const handleView = async (doc: KnowledgeDocumentListItem) => {
    if (!accessToken) return;

    try {
      const fullDoc = await knowledgeApi.get(accessToken, doc.id);
      setViewDocument(fullDoc);
    } catch (error) {
      console.error("Failed to fetch document:", error);
    }
  };

  const handleEdit = async (doc: KnowledgeDocumentListItem) => {
    if (!accessToken) return;

    try {
      const fullDoc = await knowledgeApi.get(accessToken, doc.id);
      setEditDocument(fullDoc);
    } catch (error) {
      console.error("Failed to fetch document:", error);
    }
  };

  const handleDelete = (doc: KnowledgeDocumentListItem) => {
    setDeleteDocument(doc);
  };

  const handleTogglePublish = async (doc: KnowledgeDocumentListItem) => {
    if (!accessToken) return;

    try {
      await knowledgeApi.togglePublish(accessToken, doc.id);
      fetchDocuments();
      fetchStats();
    } catch (error) {
      console.error("Failed to toggle publish:", error);
    }
  };

  const handleCreateSubmit = async (data: KnowledgeDocumentCreateRequest | KnowledgeDocumentUpdateRequest) => {
    if (!accessToken) return;

    setIsSubmitting(true);
    try {
      await knowledgeApi.create(accessToken, data as KnowledgeDocumentCreateRequest);
      setIsCreateDialogOpen(false);
      fetchDocuments();
      fetchStats();
    } catch (error) {
      console.error("Failed to create document:", error);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleEditSubmit = async (data: KnowledgeDocumentCreateRequest | KnowledgeDocumentUpdateRequest) => {
    if (!accessToken || !editDocument) return;

    setIsSubmitting(true);
    try {
      await knowledgeApi.update(accessToken, editDocument.id, data as KnowledgeDocumentUpdateRequest);
      setEditDocument(null);
      fetchDocuments();
      fetchStats();
    } catch (error) {
      console.error("Failed to update document:", error);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDeleteConfirm = async () => {
    if (!accessToken || !deleteDocument) return;

    setIsSubmitting(true);
    try {
      await knowledgeApi.delete(accessToken, deleteDocument.id);
      setDeleteDocument(null);
      fetchDocuments();
      fetchStats();
    } catch (error) {
      console.error("Failed to delete document:", error);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Knowledge Base</h1>
          <p className="text-muted-foreground">
            Manage FAQ and knowledge articles for AI agent responses
          </p>
        </div>
        <Button onClick={() => setIsCreateDialogOpen(true)}>
          <Plus className="h-4 w-4 mr-2" />
          Add Document
        </Button>
      </div>

      {/* Stats Cards */}
      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Total Documents</CardTitle>
            <FileText className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{stats?.total_documents ?? 0}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Published</CardTitle>
            <Eye className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{stats?.published_documents ?? 0}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Drafts</CardTitle>
            <EyeOff className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {stats ? stats.total_documents - stats.published_documents : 0}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Category Breakdown */}
      {stats && stats.categories.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm font-medium">Documents by Category</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap gap-2">
              {stats.categories.map((cat) => (
                <Badge
                  key={cat.category}
                  variant="secondary"
                  className={cn("text-sm", categoryColors[cat.category])}
                >
                  {categoryIcons[cat.category]}
                  <span className="ml-1">
                    {formatCategory(cat.category)}: {cat.count}
                  </span>
                </Badge>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Filters */}
      <div className="flex flex-col sm:flex-row gap-4">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search documents..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="pl-10"
          />
        </div>
        <Select value={categoryFilter} onValueChange={setCategoryFilter}>
          <SelectTrigger className="w-full sm:w-[180px]">
            <SelectValue placeholder="Category" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Categories</SelectItem>
            <SelectItem value="policy">Policy</SelectItem>
            <SelectItem value="faq">FAQ</SelectItem>
            <SelectItem value="procedure">Procedure</SelectItem>
            <SelectItem value="product">Product</SelectItem>
            <SelectItem value="general">General</SelectItem>
          </SelectContent>
        </Select>
        <Select value={statusFilter} onValueChange={setStatusFilter}>
          <SelectTrigger className="w-full sm:w-[180px]">
            <SelectValue placeholder="Status" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Status</SelectItem>
            <SelectItem value="published">Published</SelectItem>
            <SelectItem value="draft">Draft</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {/* Documents Grid */}
      {isLoading ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {[...Array(6)].map((_, i) => (
            <Card key={i}>
              <CardHeader>
                <Skeleton className="h-4 w-20 mb-2" />
                <Skeleton className="h-5 w-3/4" />
              </CardHeader>
              <CardContent>
                <Skeleton className="h-16 w-full mb-3" />
                <div className="flex justify-between">
                  <Skeleton className="h-3 w-16" />
                  <Skeleton className="h-3 w-24" />
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : documents.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-12">
            <BookOpen className="h-12 w-12 text-muted-foreground mb-4" />
            <h3 className="text-lg font-semibold mb-2">No documents found</h3>
            <p className="text-muted-foreground text-center mb-4">
              {searchQuery || categoryFilter !== "all" || statusFilter !== "all"
                ? "Try adjusting your search or filters"
                : "Get started by adding your first knowledge document"}
            </p>
            {!searchQuery && categoryFilter === "all" && statusFilter === "all" && (
              <Button onClick={() => setIsCreateDialogOpen(true)}>
                <Plus className="h-4 w-4 mr-2" />
                Add Document
              </Button>
            )}
          </CardContent>
        </Card>
      ) : (
        <>
          <p className="text-sm text-muted-foreground">
            Showing {documents.length} of {total} documents
          </p>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {documents.map((doc) => (
              <KnowledgeCard
                key={doc.id}
                document={doc}
                onView={handleView}
                onEdit={handleEdit}
                onDelete={handleDelete}
                onTogglePublish={handleTogglePublish}
              />
            ))}
          </div>
        </>
      )}

      {/* Create Dialog */}
      <KnowledgeDialog
        open={isCreateDialogOpen}
        onOpenChange={setIsCreateDialogOpen}
        onSubmit={handleCreateSubmit}
        isLoading={isSubmitting}
      />

      {/* Edit Dialog */}
      <KnowledgeDialog
        open={!!editDocument}
        onOpenChange={(open) => !open && setEditDocument(null)}
        document={editDocument}
        onSubmit={handleEditSubmit}
        isLoading={isSubmitting}
      />

      {/* View Dialog */}
      <Dialog open={!!viewDocument} onOpenChange={(open) => !open && setViewDocument(null)}>
        <DialogContent className="sm:max-w-[700px] max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <div className="flex items-center gap-2 mb-2">
              <Badge className={cn("text-xs", viewDocument && categoryColors[viewDocument.category])}>
                {viewDocument && categoryIcons[viewDocument.category]}
                <span className="ml-1">{viewDocument && formatCategory(viewDocument.category)}</span>
              </Badge>
              {viewDocument && !viewDocument.published && (
                <Badge variant="outline" className="text-xs">
                  <EyeOff className="h-3 w-3 mr-1" />
                  Draft
                </Badge>
              )}
            </div>
            <DialogTitle>{viewDocument?.title}</DialogTitle>
            <DialogDescription>
              {viewDocument && `Last updated: ${new Date(viewDocument.updated_at).toLocaleDateString()}`}
            </DialogDescription>
          </DialogHeader>
          <div className="mt-4">
            <pre className="whitespace-pre-wrap font-sans text-sm bg-muted p-4 rounded-lg">
              {viewDocument?.content}
            </pre>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setViewDocument(null)}>
              Close
            </Button>
            <Button
              onClick={() => {
                if (viewDocument) {
                  setEditDocument(viewDocument);
                  setViewDocument(null);
                }
              }}
            >
              Edit Document
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Delete Confirmation Dialog */}
      <AlertDialog open={!!deleteDocument} onOpenChange={(open) => !open && setDeleteDocument(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete Document</AlertDialogTitle>
            <AlertDialogDescription>
              Are you sure you want to delete &quot;{deleteDocument?.title}&quot;? This action cannot be
              undone.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={isSubmitting}>Cancel</AlertDialogCancel>
            <AlertDialogAction
              onClick={handleDeleteConfirm}
              disabled={isSubmitting}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {isSubmitting ? "Deleting..." : "Delete"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
