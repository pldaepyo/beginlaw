export default function Home() {
  return (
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

      <footer style={{ marginTop: "3rem", color: "#888", fontSize: "0.85rem" }}>
        MIT · v0.1.0 ·{" "}
        <a href="https://github.com/pldaepyo/beginlaw">github.com/pldaepyo/beginlaw</a>
      </footer>
    </main>
  );
}
