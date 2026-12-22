"use client";
import { useState, useEffect } from "react";
import Link from "next/link";
import { reportsAllowed } from "@/lib/report";
import { formatDate } from "@/lib/format";
import { api, can } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { useUser } from "@/components/session";
import { roles, modules, flags, type Schema } from "@/lib/api";

import Summary from "./summary";
export default function Overview() {
  const user = useUser();
  return user.role === "ceo" && reportsAllowed(user) ? (
    <Summary />
  ) : (
    <Account />
  );
}
function Account() {
  const user = useUser();
  const { full_name, role, scope, username } = user;
  const [info, setInfo] = useState<Schema["Notice"]>();
  const show = reportsAllowed(user) || can(user, "view_status");
  useEffect(() => {
    if (!show) return;
    const controller = new AbortController();
    api
      .GET("/api/reports/notice", { signal: controller.signal })
      .then(({ data }) => setInfo(data))
      .catch(() => setInfo(undefined));
    return () => controller.abort();
  }, [show]);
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
      <p className="mt-2 text-slate-600">
        {
          {
            admin:
              "Mở Trạng thái hệ thống để kiểm tra phát hành hoặc vào Quản lý tài liệu để giao hướng dẫn.",
            ceo: "Chọn Báo cáo CEO để xem lũy kế và lọc theo chi nhánh.",
            sales: "Vào Hàng hóa để tra mã, giá bán và tồn kho.",
            buyer:
              "Vào Hàng hóa để kiểm tra hàng thu mua trong phạm vi được giao.",
            branch_manager:
              "Chọn Báo cáo CEO để xem số liệu chi nhánh của bạn.",
            tech_admin: "Kiểm tra dịch vụ trong Trạng thái hệ thống.",
            staff: "Vào Mở chuỗi để xem việc cần đọc.",
          }[role]
        }
      </p>
      {show && info && (
        <Card className="mt-4 p-4">
          {info.failures.map((msg) => (
            <p className="notice blocked" role="alert" key={msg}>
              BLOCK · {msg}
            </p>
          ))}
          {reportsAllowed(user) && (
            <Link
              href="/quan-tri/bao-cao-ceo"
              className="font-semibold text-blue-800"
            >
              Báo cáo CEO ·{" "}
              {info.date
                ? "Đã phát hành ngày dữ liệu " + formatDate(info.date)
                : "Chưa có bản phát hành"}
            </Link>
          )}
        </Card>
      )}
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
