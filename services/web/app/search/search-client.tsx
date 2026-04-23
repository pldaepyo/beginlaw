"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

type ResultType = "law" | "decision" | "ordinance" | "interpretation";

type SearchHit = {
  type: ResultType;
  title: string;
  date: string;
  summary: string;
  sourceUrl: string;
  id: string;
};

type SearchError = { scope: "law" | "decision"; message: string };

type SearchResponse = {
  query: string;
  count: number;
  results: SearchHit[];
  errors: SearchError[];
};

const TYPE_BADGE: Record<ResultType, { label: string; bg: string; fg: string }> = {
  law: { label: "법령", bg: "#e3f0ff", fg: "#0b4b8a" },
  decision: { label: "판례", bg: "#efe5ff", fg: "#4a2a8c" },
  ordinance: { label: "자치법규", bg: "#e7f7ec", fg: "#1f6b3a" },
  interpretation: { label: "행정해석", bg: "#fdf3d8", fg: "#7a5a00" }
};

export default function SearchClient({
  initialQuery,
  initialLimit
}: {
  initialQuery: string;
  initialLimit: number;
}) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [input, setInput] = useState(initialQuery);
  const [data, setData] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runSearch = useCallback(
    async (q: string) => {
      const query = q.trim();
      if (!query) {
        setData(null);
        setError(null);
        return;
      }
      setLoading(true);
      setError(null);
      try {
        const url = `/api/search?q=${encodeURIComponent(query)}&limit=${initialLimit}`;
        const res = await fetch(url);
        if (!res.ok) {
          throw new Error(`검색 요청 실패 (HTTP ${res.status})`);
        }
        const payload: SearchResponse = await res.json();
        setData(payload);
      } catch (err) {
        const message = err instanceof Error ? err.message : "알 수 없는 오류가 발생했습니다.";
        setError(message);
        setData(null);
      } finally {
        setLoading(false);
      }
    },
    [initialLimit]
  );

  // URL 의 q 파라미터가 변경되면 자동 검색
  useEffect(() => {
    const qp = searchParams.get("q") ?? "";
    if (qp !== input) setInput(qp);
    if (qp) runSearch(qp);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);

  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const query = input.trim();
    const params = new URLSearchParams();
    if (query) params.set("q", query);
    router.push(`/search${query ? `?${params.toString()}` : ""}`);
  };

  return (
    <section style={{ marginTop: "1.5rem" }}>
      <form onSubmit={onSubmit} style={{ display: "flex", gap: "0.5rem", marginBottom: "1.25rem" }}>
        <input
          type="search"
          name="q"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="예: 전세 보증금 반환, 산업안전 과태료, 상표 유사성"
          aria-label="검색어"
          style={{
            flex: 1,
            padding: "0.75rem 0.9rem",
            fontSize: "1rem",
            border: "1px solid #d0d0d0",
            borderRadius: 6,
            outline: "none"
          }}
        />
        <button
          type="submit"
          disabled={loading}
          style={{
            padding: "0.75rem 1.25rem",
            fontSize: "0.95rem",
            background: loading ? "#999" : "#0b4b8a",
            color: "#fff",
            border: "none",
            borderRadius: 6,
            cursor: loading ? "default" : "pointer"
          }}
        >
          {loading ? "검색 중..." : "검색"}
        </button>
      </form>

      {!input.trim() && !data && !loading && (
        <p style={{ color: "#777", fontSize: "0.95rem" }}>
          검색어를 입력하고 엔터를 누르면 법령·판례가 병렬로 조회됩니다.
        </p>
      )}

      {loading && (
        <p style={{ color: "#666", fontSize: "0.95rem" }}>법제처 API 조회 중… (최대 10초)</p>
      )}

      {error && (
        <div
          role="alert"
          style={{
            background: "#fdecec",
            border: "1px solid #f5b5b5",
            color: "#8a1f1f",
            borderRadius: 6,
            padding: "0.75rem 1rem",
            fontSize: "0.9rem"
          }}
        >
          {error}
        </div>
      )}

      {data && !loading && (
        <ResultsBlock data={data} />
      )}
    </section>
  );
}

function ResultsBlock({ data }: { data: SearchResponse }) {
  if (data.count === 0) {
    return (
      <div
        style={{
          background: "#f7f7f7",
          border: "1px solid #e0e0e0",
          borderRadius: 6,
          padding: "1rem 1.25rem",
          color: "#555"
        }}
      >
        <p style={{ margin: 0 }}>
          "<strong>{data.query}</strong>" 에 해당하는 결과가 없습니다.
        </p>
        {data.errors.length > 0 && (
          <ul style={{ marginTop: "0.5rem", marginBottom: 0, fontSize: "0.85rem", color: "#8a1f1f" }}>
            {data.errors.map((e, i) => (
              <li key={i}>
                [{e.scope}] {e.message}
              </li>
            ))}
          </ul>
        )}
      </div>
    );
  }

  return (
    <>
      <p style={{ color: "#555", fontSize: "0.9rem", marginBottom: "0.75rem" }}>
        "{data.query}" 검색 결과 {data.count}건
      </p>
      <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: "0.75rem" }}>
        {data.results.map((hit, idx) => (
          <ResultCard key={`${hit.type}-${hit.id || idx}`} hit={hit} />
        ))}
      </ul>
      {data.errors.length > 0 && (
        <p style={{ marginTop: "1rem", color: "#8a1f1f", fontSize: "0.85rem" }}>
          일부 도메인 조회 실패:{" "}
          {data.errors.map((e) => `${e.scope}(${e.message})`).join(", ")}
        </p>
      )}
      <p
        style={{
          marginTop: "1.25rem",
          color: "#666",
          fontSize: "0.82rem",
          borderTop: "1px dashed #ddd",
          paddingTop: "0.75rem"
        }}
      >
        본 검색 결과는 참고용이며 법률 자문이 아닙니다. 개별 사안은 변호사와 상담하시기 바랍니다.
      </p>
    </>
  );
}

function ResultCard({ hit }: { hit: SearchHit }) {
  const badge = TYPE_BADGE[hit.type] ?? TYPE_BADGE.law;
  return (
    <li
      style={{
        border: "1px solid #e5e5e5",
        borderRadius: 8,
        padding: "0.9rem 1rem",
        background: "#fff"
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.4rem" }}>
        <span
          style={{
            background: badge.bg,
            color: badge.fg,
            fontSize: "0.75rem",
            fontWeight: 600,
            padding: "0.15rem 0.55rem",
            borderRadius: 999
          }}
        >
          {badge.label}
        </span>
        {hit.date && (
          <span style={{ color: "#888", fontSize: "0.8rem" }}>{hit.date}</span>
        )}
      </div>
      <h3 style={{ margin: "0 0 0.35rem 0", fontSize: "1.05rem", lineHeight: 1.4 }}>
        {hit.sourceUrl ? (
          <a
            href={hit.sourceUrl}
            target="_blank"
            rel="noopener noreferrer"
            style={{ color: "#0b4b8a", textDecoration: "none" }}
          >
            {hit.title}
          </a>
        ) : (
          hit.title
        )}
      </h3>
      {hit.summary && (
        <p style={{ margin: 0, color: "#555", fontSize: "0.88rem" }}>{hit.summary}</p>
      )}
    </li>
  );
}
