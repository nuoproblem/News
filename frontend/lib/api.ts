export type Stats = {
  total_articles: number;
  analyzed_articles: number;
  total_demands: number;
  today_cost: number;
};

export type Article = {
  id: number;
  title: string;
  url: string;
  source: string;
  score: number;
  relevance_score: number | null;
  published_at: string | null;
  collected_at: string | null;
  is_analyzed: boolean;
};

export type Demand = {
  id: number;
  description: string;
  demand_type: string | null;
  audience: string | null;
  commercial_value: number | null;
  solvability: number | null;
  article_id: number;
};

export type Report = {
  date: string;
  article_count: number;
  analyzed_count: number;
  total_cost: number;
  full_markdown: string;
};

export type DashboardData = {
  stats: Stats | null;
  articles: Article[];
  demands: Demand[];
  report: Report | null;
  errors: string[];
};

const DEFAULT_API_BASE = "http://localhost:8000";

function getApiBase() {
  return process.env.NEXT_PUBLIC_API_BASE?.replace(/\/$/, "") || DEFAULT_API_BASE;
}

async function fetchJson<T>(path: string): Promise<T> {
  const response = await fetch(`${getApiBase()}${path}`, {
    cache: "no-store",
    headers: {
      Accept: "application/json",
    },
  });

  if (!response.ok) {
    throw new Error(`${path} 请求失败: ${response.status} ${response.statusText}`);
  }

  return response.json() as Promise<T>;
}

function todayString() {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Shanghai",
  }).format(new Date());
}

export async function loadDashboardData(): Promise<DashboardData> {
  const errors: string[] = [];
  const today = todayString();

  const [statsResult, articlesResult, demandsResult, reportResult] = await Promise.allSettled([
    fetchJson<Stats>("/api/stats"),
    fetchJson<Article[]>("/api/articles?limit=12"),
    fetchJson<Demand[]>("/api/demands?limit=8"),
    fetchJson<Report>(`/api/reports/${today}`),
  ]);

  const stats = statsResult.status === "fulfilled" ? statsResult.value : null;
  const articles = articlesResult.status === "fulfilled" ? articlesResult.value : [];
  const demands = demandsResult.status === "fulfilled" ? demandsResult.value : [];
  const report = reportResult.status === "fulfilled" ? reportResult.value : null;

  for (const result of [statsResult, articlesResult, demandsResult, reportResult]) {
    if (result.status === "rejected") {
      errors.push(result.reason instanceof Error ? result.reason.message : "未知请求错误");
    }
  }

  return { stats, articles, demands, report, errors };
}

