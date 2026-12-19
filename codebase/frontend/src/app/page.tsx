"use client";
// The overview page, shown at /: headline numbers (when signed in) and a card for each part of the application.

import Link from "next/link";
import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth";
import { Icon, PAGES } from "@/components/pages";
import { Badge, PageHead, Stat } from "@/components/ui";

type Overview = {
  customers: number; groups: number; campaigns: number; experiments: number; sends: number;
  decisions: { decision_id: string; campaign: string; status: string; rationale: string }[];
};

export default function Home() {
  const { token, call } = useAuth();
  const [data, setData] = useState<Overview | null>(null);

  // Read the headline numbers once someone is signed in; the page still works if a part is unavailable
  useEffect(() => {
    setData(null);
    if (!token) return;
    const read = (path: string, otherwise: unknown) => call(path).catch(() => otherwise);
    Promise.all([
      read("/segments", { customers: 0, groups: [] }),
      read("/campaigns", []),
      read("/experiments", []),
      read("/experiments/decisions", []),
      read("/delivery/status", { sends: [] }),
    ]).then(([segments, campaigns, experiments, decisions, delivery]) =>
      setData({
        customers: segments.customers, groups: segments.groups.length, campaigns: campaigns.length,
        experiments: experiments.length, sends: delivery.sends.length, decisions,
      })
    );
  }, [token, call]);

  return (
    <>
      <PageHead title="MarketLane Campaign Lab">
        Which message should go to which eligible customers, can the result be trusted, and is it safe to scale?
      </PageHead>

      {data && (
        <div className="stats">
          <Stat label="Customers" value={data.customers.toLocaleString()} hint={`${data.groups} groups`} />
          <Stat label="Campaigns" value={data.campaigns} />
          <Stat label="Experiments" value={data.experiments} />
          <Stat label="Live test emails" value={data.sends} />
        </div>
      )}

      {data && data.decisions.length > 0 && (
        <section className="card">
          <div className="card-head">
            <h2>Latest verdicts</h2>
            <span className="badge info">SIMULATED</span>
          </div>
          <div className="table-wrap">
            <table>
              <tbody>
                {data.decisions.map((d) => (
                  <tr key={d.decision_id}>
                    <td><strong>{d.campaign}</strong></td>
                    <td><Badge status={d.status} /></td>
                    <td className="muted">{d.rationale}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <div className="grid">
        {PAGES.slice(1).map((page) => (
          <Link key={page.href} href={page.href} className="card">
            <div className="actions" style={{ color: "var(--brand)", marginBottom: 8 }}>
              <span style={{ width: 22, height: 22 }}><Icon path={page.icon} /></span>
              <h2 style={{ color: "var(--text)" }}>{page.name}</h2>
            </div>
            <p className="muted">{page.about}</p>
          </Link>
        ))}
      </div>
      {!token && <p className="note">Sign in on the Campaigns, Experiments, Delivery or Marketing AI page to see the headline numbers here.</p>}
    </>
  );
}
