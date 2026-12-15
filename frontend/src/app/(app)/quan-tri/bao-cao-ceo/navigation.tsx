import { useEffect, useRef, useState } from "react";

const links = [
  ["detail", "I. Mua bán"],
  ["purchase", "II. Thu mua"],
  ["sales", "III. Bán hàng"],
  ["year", "IV. Tồn kho"],
  ["buyer", "Theo người thu mua"],
  ["group", "Theo nhóm sản phẩm"],
];

export function Navigation() {
  const strip = useRef<HTMLDivElement>(null);
  const [active, select] = useState("");
  const [edge, setEdge] = useState("both");
  useEffect(() => {
    const list = strip.current!;
    const sections = links.map(([id]) => document.getElementById(id)!);
    const anchors = Array.from(list.querySelectorAll("a"));
    // Làm tròn lên vì scrollY làm tròn theo pixel, vị trí tiêu đề có thể lẻ.
    let boundary = 0;
    let frame = 0;
    let current = -1;
    const edges = () => {
      const box = list.getBoundingClientRect();
      for (const anchor of anchors) {
        const rect = anchor.getBoundingClientRect();
        anchor.toggleAttribute(
          "data-partial",
          rect.left < box.left - 1 || rect.right > box.right + 1,
        );
      }
      const left = list.scrollLeft > 1;
      const right = list.scrollWidth - list.clientWidth - list.scrollLeft > 1;
      setEdge(left ? (right ? "middle" : "end") : right ? "start" : "both");
    };
    function update() {
      frame = 0;
      const bottom =
        window.scrollY + innerHeight >=
        document.documentElement.scrollHeight - 1;

      let index = bottom ? sections.length - 1 : -1;
      if (!bottom)
        sections.forEach((section, i) => {
          if (section.getBoundingClientRect().top <= boundary) index = i;
        });
      if (index === current) return;
      current = index;
      select(sections[index]?.id ?? "");
      const link = anchors[index];
      if (link) {
        const rect = link.getBoundingClientRect(),
          box = list.getBoundingClientRect();
        if (rect.left < box.left || rect.right > box.right)
          list.scrollLeft +=
            rect.left - box.left - (box.width - rect.width) / 2;
      }
    }
    function schedule() {
      if (!frame) frame = requestAnimationFrame(update);
    }
    const observer = new ResizeObserver(() => {
      boundary =
        Math.ceil(parseFloat(getComputedStyle(sections[0]).scrollMarginTop)) +
        2;
      edges();
      current = -2;
      schedule();
    });
    observer.observe(list);
    observer.observe(list.closest("article")!);
    list.addEventListener("scroll", edges, { passive: true });
    window.addEventListener("scroll", schedule, { passive: true });
    update();
    return () => {
      observer.disconnect();
      list.removeEventListener("scroll", edges);
      window.removeEventListener("scroll", schedule);
      cancelAnimationFrame(frame);
    };
  }, []);
  return (
    <nav className="jump" aria-label="Mục báo cáo" data-edge={edge}>
      <button
        aria-label="Các mục bên trái"
        disabled={edge === "start" || edge === "both"}
        onClick={() => strip.current!.scrollBy(-175, 0)}
      >
        ‹
      </button>
      <div ref={strip}>
        {links.map(([id, label], index) => (
          <a
            key={id}
            href={"#" + id}
            aria-current={id === active ? "location" : undefined}
            onKeyDown={(event) => {
              const to: Record<string, number> = {
                Home: 0,
                End: links.length - 1,
                ArrowRight: index + 1,
                ArrowLeft: index - 1,
              };
              if (Object.hasOwn(to, event.key)) {
                event.preventDefault();
                strip.current?.querySelectorAll("a")[to[event.key]]?.focus();
              }
            }}
            onClick={(event) => {
              if (
                event.metaKey ||
                event.ctrlKey ||
                event.shiftKey ||
                event.altKey
              )
                return;
              event.preventDefault();
              const target = document.getElementById(id)!;
              target.focus({ preventScroll: true });
              target.scrollIntoView({ block: "start", behavior: "instant" });
              event.currentTarget.scrollIntoView({
                block: "nearest",
                inline: "nearest",
                behavior: "instant",
              });
            }}
          >
            {label}
          </a>
        ))}
      </div>
      <button
        aria-label="Các mục bên phải"
        disabled={edge === "end" || edge === "both"}
        onClick={() => strip.current!.scrollBy(175, 0)}
      >
        ›
      </button>
    </nav>
  );
}
