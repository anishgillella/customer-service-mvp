"use client";

import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  BookOpen,
  Edit,
  Eye,
  EyeOff,
  FileText,
  HelpCircle,
  MoreVertical,
  Package,
  ScrollText,
  Trash2,
} from "lucide-react";
import type { KnowledgeDocumentListItem, DocumentCategory } from "@/lib/api";
import { cn } from "@/lib/utils";

interface KnowledgeCardProps {
  document: KnowledgeDocumentListItem;
  onView: (document: KnowledgeDocumentListItem) => void;
  onEdit: (document: KnowledgeDocumentListItem) => void;
  onDelete: (document: KnowledgeDocumentListItem) => void;
  onTogglePublish: (document: KnowledgeDocumentListItem) => void;
}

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

function formatDate(dateStr: string): string {
  const date = new Date(dateStr);
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export function KnowledgeCard({
  document,
  onView,
  onEdit,
  onDelete,
  onTogglePublish,
}: KnowledgeCardProps) {
  return (
    <Card
      className={cn(
        "hover:shadow-md transition-shadow cursor-pointer",
        !document.published && "opacity-60"
      )}
      onClick={() => onView(document)}
    >
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-2">
              <Badge className={cn("text-xs", categoryColors[document.category])}>
                {categoryIcons[document.category]}
                <span className="ml-1">{formatCategory(document.category)}</span>
              </Badge>
              {!document.published && (
                <Badge variant="outline" className="text-xs">
                  <EyeOff className="h-3 w-3 mr-1" />
                  Draft
                </Badge>
              )}
            </div>
            <h3 className="font-semibold text-base truncate">{document.title}</h3>
          </div>
          <DropdownMenu>
            <DropdownMenuTrigger asChild onClick={(e) => e.stopPropagation()}>
              <Button variant="ghost" size="icon" className="h-8 w-8 shrink-0">
                <MoreVertical className="h-4 w-4" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem
                onClick={(e) => {
                  e.stopPropagation();
                  onView(document);
                }}
              >
                <Eye className="h-4 w-4 mr-2" />
                View
              </DropdownMenuItem>
              <DropdownMenuItem
                onClick={(e) => {
                  e.stopPropagation();
                  onEdit(document);
                }}
              >
                <Edit className="h-4 w-4 mr-2" />
                Edit
              </DropdownMenuItem>
              <DropdownMenuItem
                onClick={(e) => {
                  e.stopPropagation();
                  onTogglePublish(document);
                }}
              >
                {document.published ? (
                  <>
                    <EyeOff className="h-4 w-4 mr-2" />
                    Unpublish
                  </>
                ) : (
                  <>
                    <Eye className="h-4 w-4 mr-2" />
                    Publish
                  </>
                )}
              </DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem
                onClick={(e) => {
                  e.stopPropagation();
                  onDelete(document);
                }}
                className="text-destructive focus:text-destructive"
              >
                <Trash2 className="h-4 w-4 mr-2" />
                Delete
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </CardHeader>
      <CardContent className="pt-0">
        <p className="text-sm text-muted-foreground line-clamp-3 mb-3">
          {document.content_preview}
        </p>
        <div className="flex items-center justify-between text-xs text-muted-foreground">
          <span>{document.word_count} words</span>
          <span>Updated {formatDate(document.updated_at)}</span>
        </div>
      </CardContent>
    </Card>
  );
}
