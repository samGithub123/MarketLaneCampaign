// Next.js link that changes page without a full reload
import Link from "next/link";

// The home page, shown at /
export default function Home() {
  // The title and a link to each page built so far
  return (
    <main>
      <h1>MarketLane Campaign Lab</h1>
      <p>
        <Link href="/segments">Customer segments</Link>
      </p>
      <p>
        <Link href="/campaigns">Campaigns</Link>
      </p>
      <p>
        <Link href="/experiments">Experiments</Link>
      </p>
      <p>
        <Link href="/marketing-ai">Marketing AI</Link>
      </p>
      <p>
        <Link href="/delivery">Delivery status</Link>
      </p>
    </main>
  );
}
