// The Segments page, shown at /segments

// Always fetch fresh data when the page is opened
export const dynamic = "force-dynamic";

// Where the backend API runs
const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

// The fields of one group, as sent by GET /segments
type Group = {
  cluster_id: number;
  name: string;
  size: number;
  value_share: string;
  profile: string;
  email: number;
  push: number;
  confidence: number;
  hypothesis: string;
  caution: string;
};

// Ask the backend for the groups; return null if it cannot answer
async function getSegments(): Promise<{ cluster_run_id: string; customers: number; groups: Group[] } | null> {
  try {
    const response = await fetch(`${API_URL}/segments`, { cache: "no-store" });
    return response.ok ? await response.json() : null;
  } catch {
    // The backend is not running
    return null;
  }
}

export default async function Segments() {
  const data = await getSegments();

  // Say what to do instead of showing an empty page
  if (!data) {
    return <p>Customer groups are unavailable. Start the backend and check that the groups are saved.</p>;
  }

  return (
    <main style={{ fontFamily: "sans-serif", maxWidth: 1000, margin: "0 auto", padding: 16 }}>
      <h1>Customer segments</h1>
      <p>
        {data.customers} customers, data before 1 January 2026. Run {data.cluster_run_id}. Groups overlap, and
        the hypotheses are ideas to test, not findings.
      </p>

      {/* Overview table: one row per group */}
      <table border={1} cellPadding={6} style={{ borderCollapse: "collapse", width: "100%" }}>
        <thead>
          <tr>
            <th>Group</th>
            <th>Customers</th>
            <th>Share of kept value</th>
            <th>Eligible by email</th>
            <th>Eligible by push</th>
            <th>Confidence</th>
          </tr>
        </thead>
        <tbody>
          {data.groups.map((group) => (
            <tr key={group.cluster_id}>
              <td>{group.name}</td>
              <td>{group.size}</td>
              <td>{group.value_share}</td>
              <td>{group.email}</td>
              <td>{group.push}</td>
              <td>{group.confidence}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {/* Detail: behaviour, idea to test and caution for each group */}
      {data.groups.map((group) => (
        <section key={group.cluster_id}>
          <h2>{group.name}</h2>
          <p>{group.profile}</p>
          <p>
            <strong>Hypothesis:</strong> {group.hypothesis}
          </p>
          <p>
            <strong>Caution:</strong> {group.caution}
          </p>
        </section>
      ))}
    </main>
  );
}
