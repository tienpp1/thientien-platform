"use client";
import { Card } from "@/components/ui/card";
import { useUser } from "@/components/session";
import { roles, modules, flags, type Schema } from "@/lib/api";

export default function Overview() {
  const { full_name, role, scope, username } = useUser();
  const list = (items?: string[] | null) =>
    items === null ? "Tất cả" : items?.join(", ") || "Chưa được cấp";
  const grants = Object.entries(flags)
    .filter(([code]) => scope.flags?.[code])
    .map(([, label]) => label);
  const people = (names?: Schema["People"]) =>
    names === "SELF" ? "Bản thân" : names === "ALL" ? "Tất cả" : list(names);
  return (
    <>
      <h1 className="text-2xl font-bold">Tổng quan</h1>
      <Card className="mt-6 overflow-hidden">
        <div className="bg-teal-900 px-6 py-7 text-white">
          <p className="text-sm text-teal-100">{roles[role]}</p>
          <h2 className="mt-1 text-2xl font-semibold">{full_name}</h2>
          <p className="mt-1 text-sm">{username}</p>
        </div>
        <dl className="grid gap-6 p-6 md:grid-cols-2">
          {[
            ["Mô-đun", list(scope.modules?.map((key) => modules[key]))],
            ["Chi nhánh", list(scope.branch_codes)],
            ...(scope.modules?.includes("quan_tri")
              ? [
                  ["Kiot", list(scope.kiot_codes)],
                  ["Người thu mua", people(scope.buyer_scope)],
                  ["Nhân viên bán hàng", people(scope.seller_scope)],
                ]
              : []),
            ["Quyền bổ sung", grants.join(", ") || "Không có"],
          ].map(([title, value]) => (
            <div key={title}>
              <dt className="text-sm text-muted-foreground">{title}</dt>
              <dd className="mt-1 font-medium">{value}</dd>
            </div>
          ))}
        </dl>
      </Card>
    </>
  );
}
