export default function Home() {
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

      <main style={{ padding: "3rem 1.5rem", maxWidth: 720, margin: "0 auto" }}>
        <h1 style={{ fontSize: "2rem", marginBottom: "0.5rem" }}>BeginLaw</h1>
        <p style={{ color: "#555", marginTop: 0 }}>
          한국 법률 리서치 · 소장 작성 서비스 (Phase 1-A 부트스트랩)
        </p>

        <section style={{ marginTop: "2rem" }}>
          <h2 style={{ fontSize: "1.1rem" }}>3-tier 구조</h2>
          <ul>
            <li>
              <code>beginlaw-web</code> — Next.js 15 · <code>:3030</code>
            </li>
            <li>
              <code>beginlaw-api</code> — FastAPI · <code>:5040</code>
            </li>
            <li>
              <code>beginlaw-mcp</code> — korean-law-mcp · <code>:3040</code>
            </li>
          </ul>
        </section>

        <section style={{ marginTop: "2rem" }}>
          <h2 style={{ fontSize: "1.1rem" }}>상태</h2>
          <p>
            실제 기능은 <strong>Phase 1-B</strong> 이후에 구현됩니다. 본 페이지는
            리포 부트스트랩 검증용 placeholder입니다.
          </p>
        </section>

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
            MIT · v0.1.1 ·{" "}
            <a href="https://github.com/pldaepyo/beginlaw">github.com/pldaepyo/beginlaw</a>
          </p>
        </footer>
      </main>
    </>
  );
}
