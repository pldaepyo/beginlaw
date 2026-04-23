import SearchClient from "./search-client";

export const metadata = {
  title: "검색 — BeginLaw",
  description: "법령·판례 통합 검색"
};

type SearchPageProps = {
  searchParams: Promise<{ q?: string; limit?: string }>;
};

export default async function SearchPage({ searchParams }: SearchPageProps) {
  const params = await searchParams;
  const initialQuery = (params.q ?? "").trim();
  const initialLimit = Number.parseInt(params.limit ?? "10", 10);

  return (
    <>
      <div
        role="note"
        aria-label="법률 자문 고지 배너"
        style={{
          background: "#fff4e5",
          borderBottom: "1px solid #f0c96b",
          color: "#7a4b00",
          padding: "0.75rem 1.5rem",
          fontSize: "0.9rem",
          lineHeight: 1.5,
          textAlign: "center"
        }}
      >
        <strong>⚠️ 고지</strong> · 본 서비스는 법률 자문이 아니며 변호사의 대리
        서비스를 대체하지 않습니다. <strong>원클릭 소장 자동 완성 기능을
        제공하지 않으며</strong>, AI가 작성한 초안은 반드시 변호사 검토 후
        사용하시기 바랍니다.
      </div>

      <main style={{ padding: "2.5rem 1.5rem", maxWidth: 880, margin: "0 auto" }}>
        <h1 style={{ fontSize: "1.9rem", marginBottom: "0.25rem" }}>법령·판례 통합 검색</h1>
        <p style={{ color: "#666", marginTop: 0, fontSize: "0.95rem" }}>
          법제처 공개 API 기반 검색. 결과의 상세 링크는 법제처 원문으로 이동합니다.
        </p>

        <SearchClient
          initialQuery={initialQuery}
          initialLimit={Number.isFinite(initialLimit) && initialLimit > 0 ? initialLimit : 10}
        />

        <footer
          style={{
            marginTop: "3rem",
            paddingTop: "1.25rem",
            borderTop: "1px solid #e5e5e5",
            color: "#666",
            fontSize: "0.82rem",
            lineHeight: 1.6
          }}
        >
          <p style={{ margin: "0 0 0.75rem 0" }}>
            <strong>변호사법 제109조 안내</strong> · 본 서비스는 법률 정보 검색
            및 AI 초안 작성을 보조하는 도구이며, 변호사가 아닌 자가 금품을 받고
            법률사무를 취급·알선하는 행위를 금지하는 변호사법 제109조의 취지에
            따라 <strong>법률 자문·대리 행위를 수행하지 않습니다</strong>. 개별
            사안의 법률적 판단과 대응은 반드시 변호사와 상담하시기 바랍니다.
          </p>
          <p style={{ margin: 0 }}>
            본 검색 결과는 참고용이며 법률 자문이 아닙니다. MIT · BeginLaw
          </p>
        </footer>
      </main>
    </>
  );
}
