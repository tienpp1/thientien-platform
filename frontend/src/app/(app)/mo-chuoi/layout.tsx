import "./library.css";
export default function Layout({ children }: { children: React.ReactNode }) {
  return <div className="docs">{children}</div>;
}
