const paths = {
  chat: "M5 3h14a2 2 0 012 2v11a2 2 0 01-2 2h-9l-6 4v-4a2 2 0 01-1-2V5a2 2 0 012-2z M8 9h8M8 13h5",
  home: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  report: "M3 3v18h18 M8 16v-4m5 4V5m5 11V9",
  users:
    "M3 21v-2a5 5 0 015-5h4a5 5 0 015 5v2 M14 7a4 4 0 11-8 0 4 4 0 018 0 M17 4q5 3 0 6m1 4q4 1 4 6",
  history: "M3 11a9 9 0 119 10q-5 0-7-4M3 5v6h6 M12 7v5l3 2",
  logout: "M10 4H4v16h6m-1-8h12m-5-5 5 5-5 5",
  calendar: "M4 5h16v16H4zM4 10h16M8 3v4m8-4v4",
  print: "M6 9V3h12v6M6 17H3V9h18v8h-3M6 14h12v7H6zM17 12h1",
  file: "M5 3h9l5 5v13H5zM14 3v6h5M9 13h6m-6 4h4",
  sheet: "M3 4h18v16H3zM3 9h18M3 14h18M10 9v11",
  chart: "M3 17l6-6 4 4 8-10m-7 0h7v7",
  bag: "M4 7h16l1 14H3zM9 10V6a3 3 0 016 0v4",
  wallet: "M19 8V4L4 7v13h17V8H4m17 5h-5v3h5",
  reload: "M20 10a8 8 0 10-1 7M20 4v6h-6",
  check: "M22 12a10 10 0 11-20 0 10 10 0 0120 0M8 12l3 3 5-6",
  info: "M22 12a10 10 0 11-20 0 10 10 0 0120 0M12 11v5m0-9v.2",
  menu: "M3 5h18M3 12h18M3 19h18",
};
export type IconName = keyof typeof paths;
export function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="none"
      aria-hidden="true"
    >
      <path d={paths[name]} />
    </svg>
  );
}
