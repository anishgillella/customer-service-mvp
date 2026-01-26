"use client";

import * as React from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  BarChart3,
  TrendingUp,
  TrendingDown,
  Users,
  MessageSquare,
  CheckCircle2,
  AlertTriangle,
  Brain,
  Lightbulb,
  RefreshCw,
  Loader2,
  Target,
  Heart,
  ShieldCheck,
  AlertCircle,
  Zap,
  BookOpen,
  Phone,
  Mail,
  MessageCircle,
} from "lucide-react";
import { analyticsApi, AnalyticsDashboardResponse, BackfillStatusResponse } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";

// Simple bar chart component using CSS
function SimpleBarChart({ data, maxValue }: { data: { label: string; value: number; color?: string }[]; maxValue?: number }) {
  const max = maxValue || Math.max(...data.map(d => d.value), 1);

  return (
    <div className="space-y-2">
      {data.map((item, index) => (
        <div key={index} className="flex items-center gap-3">
          <span className="text-sm text-muted-foreground w-24 truncate">{item.label}</span>
          <div className="flex-1 h-6 bg-muted rounded-full overflow-hidden">
            <div
              className={cn("h-full rounded-full transition-all", item.color || "bg-primary")}
              style={{ width: `${(item.value / max) * 100}%` }}
            />
          </div>
          <span className="text-sm font-medium w-12 text-right">{item.value}</span>
        </div>
      ))}
    </div>
  );
}

// KPI Card component
function KPICard({
  title,
  value,
  subtitle,
  icon: Icon,
  trend,
  trendValue,
  className,
}: {
  title: string;
  value: string | number;
  subtitle?: string;
  icon: React.ElementType;
  trend?: "up" | "down" | "neutral";
  trendValue?: string;
  className?: string;
}) {
  return (
    <Card className={className}>
      <CardContent className="p-6">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-sm font-medium text-muted-foreground">{title}</p>
            <p className="text-2xl font-bold mt-1">{value}</p>
            {subtitle && <p className="text-xs text-muted-foreground mt-1">{subtitle}</p>}
            {trendValue && (
              <div className={cn(
                "flex items-center gap-1 mt-2 text-xs",
                trend === "up" ? "text-green-600" : trend === "down" ? "text-red-600" : "text-muted-foreground"
              )}>
                {trend === "up" && <TrendingUp className="h-3 w-3" />}
                {trend === "down" && <TrendingDown className="h-3 w-3" />}
                <span>{trendValue}</span>
              </div>
            )}
          </div>
          <div className="h-12 w-12 rounded-full bg-primary/10 flex items-center justify-center">
            <Icon className="h-6 w-6 text-primary" />
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

// Score gauge component
function ScoreGauge({ score, label, maxScore = 5 }: { score: number | null; label: string; maxScore?: number }) {
  if (score === null) return (
    <div className="text-center">
      <div className="text-2xl font-bold text-muted-foreground">-</div>
      <div className="text-xs text-muted-foreground">{label}</div>
    </div>
  );

  const percentage = (score / maxScore) * 100;
  const color = percentage >= 80 ? "text-green-600" : percentage >= 60 ? "text-yellow-600" : "text-red-600";

  return (
    <div className="text-center">
      <div className={cn("text-2xl font-bold", color)}>{score.toFixed(1)}</div>
      <div className="text-xs text-muted-foreground">{label}</div>
      <Progress value={percentage} className="h-1 mt-1" />
    </div>
  );
}

// Distribution ring component
function DistributionRing({ data, size = 120 }: { data: { label: string; value: number; color: string }[]; size?: number }) {
  const total = data.reduce((sum, d) => sum + d.value, 0);
  if (total === 0) {
    return (
      <div className="flex items-center justify-center" style={{ width: size, height: size }}>
        <span className="text-muted-foreground text-sm">No data</span>
      </div>
    );
  }

  let currentAngle = 0;
  const radius = size / 2 - 10;
  const center = size / 2;

  return (
    <svg width={size} height={size}>
      {data.map((item, index) => {
        const angle = (item.value / total) * 360;
        const startAngle = currentAngle;
        const endAngle = currentAngle + angle;
        currentAngle = endAngle;

        const startRad = (startAngle - 90) * (Math.PI / 180);
        const endRad = (endAngle - 90) * (Math.PI / 180);

        const x1 = center + radius * Math.cos(startRad);
        const y1 = center + radius * Math.sin(startRad);
        const x2 = center + radius * Math.cos(endRad);
        const y2 = center + radius * Math.sin(endRad);

        const largeArc = angle > 180 ? 1 : 0;

        const pathD = `M ${center} ${center} L ${x1} ${y1} A ${radius} ${radius} 0 ${largeArc} 1 ${x2} ${y2} Z`;

        return (
          <path
            key={index}
            d={pathD}
            fill={item.color}
            className="transition-opacity hover:opacity-80"
          />
        );
      })}
      <circle cx={center} cy={center} r={radius * 0.5} fill="white" />
      <text x={center} y={center} textAnchor="middle" dominantBaseline="middle" className="text-xl font-bold fill-current">
        {total}
      </text>
    </svg>
  );
}

export default function AnalyticsPage() {
  const { token } = useAuth();
  const [loading, setLoading] = React.useState(true);
  const [backfillLoading, setBackfillLoading] = React.useState(false);
  const [data, setData] = React.useState<AnalyticsDashboardResponse | null>(null);
  const [backfillStatus, setBackfillStatus] = React.useState<BackfillStatusResponse | null>(null);
  const [days, setDays] = React.useState<string>("30");
  const [channel, setChannel] = React.useState<string>("all");
  const [error, setError] = React.useState<string | null>(null);

  const loadData = React.useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const [dashboardData, statusData] = await Promise.all([
        analyticsApi.getDashboard(token, {
          days: parseInt(days),
          channel: channel === "all" ? undefined : channel,
        }),
        analyticsApi.getBackfillStatus(token),
      ]);
      setData(dashboardData);
      setBackfillStatus(statusData);
    } catch (err) {
      console.error("Failed to load analytics:", err);
      setError("Failed to load analytics data");
    } finally {
      setLoading(false);
    }
  }, [token, days, channel]);

  React.useEffect(() => {
    loadData();
  }, [loadData]);

  const handleBackfill = async () => {
    if (!token) return;
    setBackfillLoading(true);
    try {
      const result = await analyticsApi.triggerBackfill(token, 50);
      alert(`Backfill complete: ${result.success} succeeded, ${result.failed} failed, ${result.skipped} skipped`);
      loadData();
    } catch (err) {
      console.error("Backfill failed:", err);
      alert("Backfill failed. Check console for details.");
    } finally {
      setBackfillLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold">Analytics</h1>
          <p className="text-muted-foreground">View conversation metrics and insights</p>
        </div>
        <Card>
          <CardContent className="p-6">
            <div className="flex flex-col items-center justify-center py-8 text-center">
              <AlertCircle className="h-12 w-12 text-muted-foreground mb-4" />
              <p className="text-lg font-medium">{error}</p>
              <Button onClick={loadData} className="mt-4">
                <RefreshCw className="h-4 w-4 mr-2" />
                Retry
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  const sentimentColors: Record<string, string> = {
    positive: "bg-green-500",
    neutral: "bg-yellow-500",
    negative: "bg-red-500",
  };

  const churnColors: Record<string, string> = {
    low: "bg-green-500",
    medium: "bg-yellow-500",
    high: "bg-red-500",
  };

  const channelIcons: Record<string, React.ElementType> = {
    voice: Phone,
    chat: MessageCircle,
    email: Mail,
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Analytics</h1>
          <p className="text-muted-foreground">
            AI-extracted insights from {data?.total_conversations_analyzed || 0} conversations
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Select value={days} onValueChange={setDays}>
            <SelectTrigger className="w-[130px]">
              <SelectValue placeholder="Time range" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="7">Last 7 days</SelectItem>
              <SelectItem value="30">Last 30 days</SelectItem>
              <SelectItem value="90">Last 90 days</SelectItem>
              <SelectItem value="365">Last year</SelectItem>
            </SelectContent>
          </Select>
          <Select value={channel} onValueChange={setChannel}>
            <SelectTrigger className="w-[130px]">
              <SelectValue placeholder="Channel" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All Channels</SelectItem>
              <SelectItem value="voice">Voice</SelectItem>
              <SelectItem value="chat">Chat</SelectItem>
              <SelectItem value="email">Email</SelectItem>
            </SelectContent>
          </Select>
          <Button variant="outline" onClick={loadData}>
            <RefreshCw className="h-4 w-4 mr-2" />
            Refresh
          </Button>
        </div>
      </div>

      {/* Backfill Status Banner */}
      {backfillStatus && backfillStatus.coverage_percentage < 100 && (
        <Card className="border-yellow-200 bg-yellow-50 dark:border-yellow-900 dark:bg-yellow-950">
          <CardContent className="p-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <AlertTriangle className="h-5 w-5 text-yellow-600" />
                <div>
                  <p className="font-medium">Analytics Incomplete</p>
                  <p className="text-sm text-muted-foreground">
                    {backfillStatus.without_analytics} of {backfillStatus.total_conversations} conversations need analysis ({backfillStatus.coverage_percentage}% coverage)
                  </p>
                </div>
              </div>
              <Button onClick={handleBackfill} disabled={backfillLoading}>
                {backfillLoading ? (
                  <>
                    <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                    Processing...
                  </>
                ) : (
                  <>
                    <Brain className="h-4 w-4 mr-2" />
                    Extract Analytics
                  </>
                )}
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* KPI Row */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <KPICard
          title="Resolution Rate"
          value={`${data?.resolution_metrics.resolution_rate || 0}%`}
          subtitle={`${data?.resolution_metrics.resolved_count || 0} resolved`}
          icon={CheckCircle2}
          trend={data?.resolution_metrics.resolution_rate && data.resolution_metrics.resolution_rate >= 70 ? "up" : "down"}
        />
        <KPICard
          title="First Contact Resolution"
          value={`${data?.resolution_metrics.first_contact_resolution_rate || 0}%`}
          subtitle="Resolved in first interaction"
          icon={Zap}
        />
        <KPICard
          title="High Churn Risk"
          value={data?.churn_risk_distribution.find(c => c.risk_level === "high")?.count || 0}
          subtitle={`${data?.churn_risk_distribution.find(c => c.risk_level === "high")?.percentage || 0}% of conversations`}
          icon={AlertTriangle}
          className={data?.churn_risk_distribution.find(c => c.risk_level === "high")?.percentage && data.churn_risk_distribution.find(c => c.risk_level === "high")!.percentage > 20 ? "border-red-200" : ""}
        />
        <KPICard
          title="Follow-ups Needed"
          value={data?.follow_up_needed_count || 0}
          subtitle={`${data?.follow_up_rate || 0}% of conversations`}
          icon={Target}
        />
      </div>

      {/* Main Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Intent Distribution */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <MessageSquare className="h-5 w-5" />
              Intent Distribution
            </CardTitle>
            <CardDescription>What customers are contacting about</CardDescription>
          </CardHeader>
          <CardContent>
            {data?.intent_distribution.length ? (
              <SimpleBarChart
                data={data.intent_distribution.slice(0, 8).map(item => ({
                  label: item.intent.replace(/_/g, " "),
                  value: item.count,
                  color: "bg-blue-500",
                }))}
              />
            ) : (
              <p className="text-muted-foreground text-center py-8">No intent data available</p>
            )}
          </CardContent>
        </Card>

        {/* Sentiment Distribution */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Heart className="h-5 w-5" />
              Sentiment Distribution
            </CardTitle>
            <CardDescription>
              Avg frustration peak: {data?.avg_frustration_peak !== null ? `${(data.avg_frustration_peak * 100).toFixed(0)}%` : "N/A"}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex items-center gap-8">
              <DistributionRing
                data={data?.sentiment_distribution.map(s => ({
                  label: s.sentiment,
                  value: s.count,
                  color: sentimentColors[s.sentiment] || "#gray",
                })) || []}
                size={120}
              />
              <div className="flex-1 space-y-3">
                {data?.sentiment_distribution.map((item, index) => (
                  <div key={index} className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <div className={cn("w-3 h-3 rounded-full", sentimentColors[item.sentiment])} />
                      <span className="capitalize">{item.sentiment}</span>
                    </div>
                    <div className="text-right">
                      <span className="font-medium">{item.count}</span>
                      <span className="text-muted-foreground text-sm ml-2">({item.percentage}%)</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Agent Performance */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Brain className="h-5 w-5" />
              AI Performance Scores
            </CardTitle>
            <CardDescription>Quality metrics from extracted analytics</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-6">
              <ScoreGauge score={data?.performance_metrics.avg_helpfulness || null} label="Helpfulness" />
              <ScoreGauge score={data?.performance_metrics.avg_empathy || null} label="Empathy" />
              <ScoreGauge score={data?.performance_metrics.avg_appropriateness || null} label="Appropriateness" />
              <ScoreGauge score={data?.performance_metrics.avg_accuracy || null} label="Accuracy" />
            </div>
            <div className="grid grid-cols-2 gap-4 mt-6 pt-6 border-t">
              <div className="text-center">
                <div className="text-2xl font-bold">{data?.performance_metrics.tools_effective_rate?.toFixed(0) || "-"}%</div>
                <div className="text-xs text-muted-foreground">Tools Used Effectively</div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold">{data?.performance_metrics.personalization_rate?.toFixed(0) || "-"}%</div>
                <div className="text-xs text-muted-foreground">Personalization Used</div>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* AI Containment */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="h-5 w-5" />
              AI Containment Analysis
            </CardTitle>
            <CardDescription>How well AI handled conversations</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-6">
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-sm">AI Appropriate Handler</span>
                  <span className="font-medium">{data?.containment_metrics.ai_appropriate_rate?.toFixed(0) || "-"}%</span>
                </div>
                <Progress value={data?.containment_metrics.ai_appropriate_rate || 0} className="h-2" />
              </div>
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-sm">Should Have Escalated Sooner</span>
                  <span className="font-medium text-yellow-600">{data?.containment_metrics.should_have_escalated_rate?.toFixed(0) || "-"}%</span>
                </div>
                <Progress value={data?.containment_metrics.should_have_escalated_rate || 0} className="h-2 [&>div]:bg-yellow-500" />
              </div>
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-sm">Self-Service Candidates</span>
                  <span className="font-medium">{data?.containment_metrics.self_service_candidate_rate?.toFixed(0) || "-"}%</span>
                </div>
                <Progress value={data?.containment_metrics.self_service_candidate_rate || 0} className="h-2" />
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Top Topics */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <BarChart3 className="h-5 w-5" />
              Top Topics
            </CardTitle>
            <CardDescription>Most discussed topics</CardDescription>
          </CardHeader>
          <CardContent>
            <ScrollArea className="h-[200px]">
              <div className="space-y-2">
                {data?.top_topics.slice(0, 10).map((topic, index) => (
                  <div key={index} className="flex items-center justify-between py-2 border-b last:border-0">
                    <span className="capitalize">{topic.topic.replace(/_/g, " ")}</span>
                    <Badge variant="secondary">{topic.count}</Badge>
                  </div>
                ))}
                {!data?.top_topics.length && (
                  <p className="text-muted-foreground text-center py-4">No topics available</p>
                )}
              </div>
            </ScrollArea>
          </CardContent>
        </Card>

        {/* Churn Risk */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <AlertTriangle className="h-5 w-5" />
              Churn Risk Distribution
            </CardTitle>
            <CardDescription>Customer retention risk levels</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex items-center gap-8">
              <DistributionRing
                data={data?.churn_risk_distribution.map(c => ({
                  label: c.risk_level,
                  value: c.count,
                  color: churnColors[c.risk_level] || "#gray",
                })) || []}
                size={120}
              />
              <div className="flex-1 space-y-3">
                {["low", "medium", "high"].map((level) => {
                  const item = data?.churn_risk_distribution.find(c => c.risk_level === level);
                  return (
                    <div key={level} className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <div className={cn("w-3 h-3 rounded-full", churnColors[level])} />
                        <span className="capitalize">{level}</span>
                      </div>
                      <div className="text-right">
                        <span className="font-medium">{item?.count || 0}</span>
                        <span className="text-muted-foreground text-sm ml-2">({item?.percentage || 0}%)</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Knowledge Gaps Section */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Lightbulb className="h-5 w-5" />
              Knowledge Gaps Detected
            </CardTitle>
            <CardDescription>Questions AI couldn't answer well</CardDescription>
          </CardHeader>
          <CardContent>
            <ScrollArea className="h-[200px]">
              <div className="space-y-2">
                {data?.knowledge_gaps.slice(0, 10).map((gap, index) => (
                  <div key={index} className="flex items-center justify-between py-2 border-b last:border-0">
                    <span className="text-sm">{gap.gap}</span>
                    <Badge variant="outline">{gap.frequency}x</Badge>
                  </div>
                ))}
                {!data?.knowledge_gaps.length && (
                  <p className="text-muted-foreground text-center py-4">No knowledge gaps detected</p>
                )}
              </div>
            </ScrollArea>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <BookOpen className="h-5 w-5" />
              New FAQ Candidates
            </CardTitle>
            <CardDescription>Topics that should be added to knowledge base</CardDescription>
          </CardHeader>
          <CardContent>
            <ScrollArea className="h-[200px]">
              <div className="space-y-2">
                {data?.faq_candidates.slice(0, 10).map((faq, index) => (
                  <div key={index} className="flex items-center justify-between py-2 border-b last:border-0">
                    <span className="text-sm">{faq.gap}</span>
                    <Badge variant="outline">{faq.frequency}x</Badge>
                  </div>
                ))}
                {!data?.faq_candidates.length && (
                  <p className="text-muted-foreground text-center py-4">No FAQ candidates detected</p>
                )}
              </div>
            </ScrollArea>
          </CardContent>
        </Card>
      </div>

      {/* Key Issues */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <AlertCircle className="h-5 w-5" />
            Top Issues Identified
          </CardTitle>
          <CardDescription>Main problems identified across conversations</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-2">
            {data?.top_issues.slice(0, 15).map((issue, index) => (
              <Badge key={index} variant="secondary" className="py-1.5 px-3">
                {issue.topic} ({issue.count})
              </Badge>
            ))}
            {!data?.top_issues.length && (
              <p className="text-muted-foreground">No issues identified</p>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Customer Effort Distribution */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Users className="h-5 w-5" />
            Customer Effort Distribution
          </CardTitle>
          <CardDescription>How hard customers had to work to get help</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-3 gap-6">
            {["low", "medium", "high"].map((level) => {
              const item = data?.customer_effort_distribution.find(e => e.effort === level);
              const colors: Record<string, string> = {
                low: "text-green-600 bg-green-100",
                medium: "text-yellow-600 bg-yellow-100",
                high: "text-red-600 bg-red-100",
              };
              return (
                <div key={level} className={cn("rounded-lg p-4 text-center", colors[level])}>
                  <div className="text-3xl font-bold">{item?.count || 0}</div>
                  <div className="text-sm capitalize font-medium">{level} Effort</div>
                  <div className="text-xs opacity-75">{item?.percentage || 0}%</div>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
