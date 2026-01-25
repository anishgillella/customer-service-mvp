"use client";

import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type {
  KnowledgeDocumentResponse,
  KnowledgeDocumentCreateRequest,
  KnowledgeDocumentUpdateRequest,
  DocumentCategory,
} from "@/lib/api";

const knowledgeFormSchema = z.object({
  title: z.string().min(1, "Title is required").max(255),
  category: z.enum(["policy", "faq", "procedure", "product", "general"]),
  content: z.string().min(1, "Content is required"),
  published: z.boolean(),
});

type KnowledgeFormData = z.infer<typeof knowledgeFormSchema>;

interface KnowledgeDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  document?: KnowledgeDocumentResponse | null;
  onSubmit: (data: KnowledgeDocumentCreateRequest | KnowledgeDocumentUpdateRequest) => Promise<void>;
  isLoading?: boolean;
}

export function KnowledgeDialog({
  open,
  onOpenChange,
  document,
  onSubmit,
  isLoading = false,
}: KnowledgeDialogProps) {
  const isEditing = !!document;

  const {
    register,
    handleSubmit,
    reset,
    setValue,
    watch,
    formState: { errors },
  } = useForm<KnowledgeFormData>({
    resolver: zodResolver(knowledgeFormSchema),
    defaultValues: {
      title: "",
      category: "general",
      content: "",
      published: true,
    },
  });

  const category = watch("category");
  const published = watch("published");

  useEffect(() => {
    if (open) {
      if (document) {
        reset({
          title: document.title,
          category: document.category,
          content: document.content,
          published: document.published,
        });
      } else {
        reset({
          title: "",
          category: "general",
          content: "",
          published: true,
        });
      }
    }
  }, [open, document, reset]);

  const handleFormSubmit = async (data: KnowledgeFormData) => {
    await onSubmit(data);
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[700px] max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{isEditing ? "Edit Document" : "Create Document"}</DialogTitle>
          <DialogDescription>
            {isEditing
              ? "Update the knowledge document below."
              : "Create a new knowledge base document."}
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit(handleFormSubmit)}>
          <div className="grid gap-4 py-4">
            <div className="space-y-2">
              <Label htmlFor="title">Title *</Label>
              <Input
                id="title"
                {...register("title")}
                placeholder="e.g., Baggage Allowance Policy"
              />
              {errors.title && (
                <p className="text-sm text-destructive">{errors.title.message}</p>
              )}
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label>Category *</Label>
                <Select
                  value={category}
                  onValueChange={(value) => setValue("category", value as DocumentCategory)}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="Select category" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="policy">Policy</SelectItem>
                    <SelectItem value="faq">FAQ</SelectItem>
                    <SelectItem value="procedure">Procedure</SelectItem>
                    <SelectItem value="product">Product</SelectItem>
                    <SelectItem value="general">General</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label>Status</Label>
                <Select
                  value={published ? "published" : "draft"}
                  onValueChange={(value) => setValue("published", value === "published")}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="published">Published</SelectItem>
                    <SelectItem value="draft">Draft</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>

            <div className="space-y-2">
              <Label htmlFor="content">Content *</Label>
              <Textarea
                id="content"
                {...register("content")}
                placeholder="Enter the document content..."
                className="min-h-[300px] font-mono text-sm"
              />
              {errors.content && (
                <p className="text-sm text-destructive">{errors.content.message}</p>
              )}
              <p className="text-xs text-muted-foreground">
                Use plain text or basic formatting. This content will be searchable by the AI.
              </p>
            </div>
          </div>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
              disabled={isLoading}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={isLoading}>
              {isLoading ? "Saving..." : isEditing ? "Save Changes" : "Create Document"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
