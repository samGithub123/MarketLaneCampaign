// The Segments page, shown at /segments

import { PageHead, Stat } from "@/components/ui";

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
    return (
      <>
        <PageHead title="Customer segments" />
        <p className="note warn">Customer groups are unavailable. Start the backend and check that the groups are saved.</p>
      </>
    );
  }

  const largest = Math.max(...data.groups.map((group) => group.size));

  return (
    <>
      <PageHead title="Customer segments">
        Data before 1 January 2026. Groups overlap, and the hypotheses are ideas to test, not findings.
      </PageHead>

      <div className="stats">
        <Stat label="Customers" value={data.customers.toLocaleString("en-US")} />
        <Stat label="Groups" value={data.groups.length} />
        <Stat label="Clustering run" value={<span style={{ fontSize: 15 }}>{data.cluster_run_id}</span>} />
      </div>

      {/* Overview table: one row per group */}
      <section className="card">
        <div className="card-head"><h2>Compare the groups</h2></div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Group</th>
                <th className="num">Customers</th>
                <th>Size</th>
                <th className="num">Share of kept value</th>
                <th className="num">Eligible by email</th>
                <th className="num">Eligible by push</th>
                <th className="num">Confidence</th>
              </tr>
            </thead>
            <tbody>
              {data.groups.map((group) => (
                <tr key={group.cluster_id}>
                  <td><strong>{group.name}</strong></td>
                  <td className="num">{group.size.toLocaleString("en-US")}</td>
                  <td style={{ width: "22%" }}><div className="bar"><i style={{ width: `${(group.size / largest) * 100}%` }} /></div></td>
                  <td className="num">{group.value_share}</td>
                  <td className="num">{group.email.toLocaleString("en-US")}</td>
                  <td className="num">{group.push.toLocaleString("en-US")}</td>
                  <td className="num">{group.confidence}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Detail: behaviour, idea to test and caution for each group */}
      <div className="grid">
        {data.groups.map((group) => (
          <section key={group.cluster_id} className="card">
            <div className="card-head">
              <h2>{group.name}</h2>
              <span className="badge info">{group.size.toLocaleString("en-US")} customers</span>
            </div>
            <p>{group.profile}</p>
            <p className="note"><strong>Hypothesis:</strong> {group.hypothesis}</p>
            <p className="note warn"><strong>Caution:</strong> {group.caution}</p>
          </section>
        ))}
      </div>
    </>
  );
}
