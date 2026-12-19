// The pages of the application, used by the menu and the overview page.

export const PAGES = [
  { href: "/", name: "Overview", icon: "M3 11l9-8 9 8v9a1 1 0 01-1 1h-5v-6H9v6H4a1 1 0 01-1-1z", about: "Where things stand." },
  { href: "/segments", name: "Segments", icon: "M11 3a9 9 0 109 10h-9zM15 3.5V9h5.5A9 9 0 0015 3.5z", about: "Five customer groups, what sets them apart and the idea to test for each." },
  { href: "/campaigns", name: "Campaigns", icon: "M3 10v4l11 5V5zM17 9a4 4 0 010 6M6 15l1 5h3l-1-4", about: "Draft messages, see who may be contacted, and approve or reject." },
  { href: "/experiments", name: "Experiments", icon: "M9 3h6M10 3v6l-5 9a2 2 0 002 3h10a2 2 0 002-3l-5-9V3M7.5 15h9", about: "Frozen plans, random assignment, health checks and verdicts." },
  { href: "/delivery", name: "Delivery", icon: "M3 6h18v12H3zM3 7l9 6 9-6", about: "The state of every live test email and what the recipient did." },
  { href: "/marketing-ai", name: "Marketing AI", icon: "M4 5h16v11H9l-5 4zM8 9h8M8 12h5", about: "Ask questions in plain words and see the records behind each answer." },
];

// A small line drawing
export function Icon({ path }: { path: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={path} />
    </svg>
  );
}
