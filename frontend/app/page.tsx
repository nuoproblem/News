import { loadDashboardData } from "@/lib/api";

function formatNumber(value: number | null | undefined) {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 }).format(value);
}

function formatDateTime(value: string | null | undefined) {
  if (!value) return "未记录";
  return new Intl.DateTimeFormat("zh-CN", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function sourceLabel(source: string) {
  return source.replace(/^./, (char) => char.toUpperCase());
}

export default async function Page() {
  const { stats, articles, demands, report, errors } = await loadDashboardData();
  const today = new Intl.DateTimeFormat("zh-CN", {
    dateStyle: "full",
    timeZone: "Asia/Shanghai",
  }).format(new Date());

  return (
    <main className="shell">
      <section className="hero">
        <div className="hero__copy">
          <p className="eyebrow">Idea Generator</p>
          <h1>AI 情报仪表盘</h1>
          <p className="lede">
            聚合文章、需求和日报摘要，优先展示有商业价值的信号。
          </p>
        </div>
        <div className="hero__meta">
          <div className="glass stat-card">
            <span>Today</span>
            <strong>{today}</strong>
          </div>
          <div className="glass stat-card">
            <span>API Base</span>
            <strong>{process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000"}</strong>
          </div>
        </div>
      </section>

      {errors.length > 0 && (
        <section className="alert glass">
          <strong>部分数据加载失败</strong>
          <p>{errors.join(" | ")}</p>
        </section>
      )}

      <section className="stats-grid">
        <StatCard label="Articles" value={stats?.total_articles ?? null} hint="已入库文章" />
        <StatCard label="Analyzed" value={stats?.analyzed_articles ?? null} hint="已完成分析" />
        <StatCard label="Demands" value={stats?.total_demands ?? null} hint="提取需求数" />
        <StatCard label="Cost Today" value={stats?.today_cost ?? null} hint="美元" prefix="$" />
      </section>

      <section className="content-grid">
        <article className="panel panel--wide">
          <header className="panel__header">
            <div>
              <p className="panel__eyebrow">Latest Articles</p>
              <h2>最新文章</h2>
            </div>
            <span>{articles.length} items</span>
          </header>
          <div className="list">
            {articles.length === 0 ? (
              <EmptyState text="暂无文章数据" />
            ) : (
              articles.map((article) => (
                <a
                  className="list-item"
                  href={article.url}
                  target="_blank"
                  rel="noreferrer"
                  key={article.id}
                >
                  <div className="list-item__main">
                    <div className="list-item__topline">
                      <span className="pill">{sourceLabel(article.source)}</span>
                      <span className="muted">{formatDateTime(article.collected_at)}</span>
                    </div>
                    <h3>{article.title}</h3>
                  </div>
                  <div className="list-item__meta">
                    <span>Score {formatNumber(article.score)}</span>
                    <span>Relevance {formatNumber(article.relevance_score)}</span>
                  </div>
                </a>
              ))
            )}
          </div>
        </article>

        <aside className="panel">
          <header className="panel__header">
            <div>
              <p className="panel__eyebrow">Daily Report</p>
              <h2>日报预览</h2>
            </div>
            <span>{report?.date ?? "no report"}</span>
          </header>
          {report ? (
            <div className="report">
              <dl className="report__facts">
                <div>
                  <dt>Articles</dt>
                  <dd>{report.article_count}</dd>
                </div>
                <div>
                  <dt>Analyzed</dt>
                  <dd>{report.analyzed_count}</dd>
                </div>
                <div>
                  <dt>Cost</dt>
                  <dd>${formatNumber(report.total_cost)}</dd>
                </div>
              </dl>
              <pre>{report.full_markdown}</pre>
            </div>
          ) : (
            <EmptyState text="暂无日报内容" />
          )}
        </aside>
      </section>

      <section className="content-grid content-grid--compact">
        <article className="panel">
          <header className="panel__header">
            <div>
              <p className="panel__eyebrow">Top Demands</p>
              <h2>需求列表</h2>
            </div>
            <span>{demands.length} items</span>
          </header>
          <div className="stack">
            {demands.length === 0 ? (
              <EmptyState text="暂无需求数据" />
            ) : (
              demands.map((demand) => (
                <div className="demand-card" key={demand.id}>
                  <div className="demand-card__head">
                    <span className="pill pill--accent">{demand.demand_type || "demand"}</span>
                    <span className="muted">Article #{demand.article_id}</span>
                  </div>
                  <p>{demand.description}</p>
                  <div className="demand-card__meta">
                    <span>Audience: {demand.audience || "—"}</span>
                    <span>Value: {formatNumber(demand.commercial_value)}</span>
                    <span>Solvability: {formatNumber(demand.solvability)}</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </article>
      </section>
    </main>
  );
}

function StatCard({
  label,
  value,
  hint,
  prefix = "",
}: {
  label: string;
  value: number | null;
  hint: string;
  prefix?: string;
}) {
  return (
    <div className="glass stat-card stat-card--large">
      <span>{label}</span>
      <strong>
        {prefix}
        {formatNumber(value)}
      </strong>
      <small>{hint}</small>
    </div>
  );
}

function EmptyState({ text }: { text: string }) {
  return <div className="empty-state">{text}</div>;
}
