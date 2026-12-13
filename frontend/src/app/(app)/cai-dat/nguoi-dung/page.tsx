"use client";
import { useState, useEffect, type FormEvent } from "react";
import { api, flags, message, modules, roles, type Schema } from "@/lib/api";
import { useUser } from "@/components/session";
import { Card } from "@/components/ui/card";

type Account = Schema["Account"];
type Directory = Schema["Directory"];
type Scope = Schema["AssignedScope"];
type Labels = Record<string, string>;

function Checkboxes({
  title,
  name,
  labels,
  values,
  all = false,
}: {
  title: string;
  name: string;
  labels: Labels;
  values?: string[] | null;
  all?: boolean;
}) {
  const [unlimited, setUnlimited] = useState(values === null);
  return (
    <fieldset className="border-t border-border pt-4">
      <legend className="pr-3 font-semibold">{title}</legend>
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {all && (
          <label>
            <input
              type="checkbox"
              checked={unlimited}
              name={name + "All"}
              onChange={(e) => setUnlimited(e.target.checked)}
            />{" "}
            Tất cả
          </label>
        )}
        {Object.entries(labels).map(([k, v]) => (
          <label key={k} className="has-disabled:text-slate-400">
            <input
              type="checkbox"
              name={name}
              value={k}
              disabled={unlimited}
              defaultChecked={values?.includes(k)}
            />{" "}
            {v}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
function People({
  title,
  name,
  values,
  aliases,
  locations,
}: {
  title: string;
  name: string;
  values?: Schema["People"];
  aliases?: Record<string, string[]>;
  locations: Labels;
}) {
  const [mode, setMode] = useState(
    typeof values === "string" ? values : "list",
  );
  return (
    <div>
      <label>
        {title}
        <select
          className="field"
          name={name}
          value={mode}
          onChange={(e) => setMode(e.target.value)}
        >
          <option value="list">Danh sách chỉ định</option>
          <option value="SELF">Bản thân</option>
          <option value="ALL">Tất cả</option>
        </select>
      </label>
      {mode === "list" && (
        <label className="mt-3 block">
          Tên được xem, cách nhau bằng dấu phẩy
          <input
            className="field"
            name={name + "List"}
            defaultValue={Array.isArray(values) ? values.join(", ") : ""}
            placeholder="Để trống để từ chối"
          />
        </label>
      )}
      {mode === "SELF" && (
        <fieldset className="mt-3 grid gap-2">
          <legend className="mb-2">
            Tên của nhân viên tại từng đơn vị, không kèm số điện thoại
          </legend>
          {Object.entries(locations).map(([code, label]) => (
            <label key={code}>
              {label}
              <input
                className="field"
                name={name + code}
                defaultValue={aliases?.[code]?.join(", ")}
              />
            </label>
          ))}
        </fieldset>
      )}
    </div>
  );
}
function scopeFrom(form: FormData, directory: Directory): Scope {
  const names = (key: string) =>
    String(form.get(key) ?? "")
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
  function people(key: string) {
    const mode = form.get(key);
    return mode === "ALL" || mode === "SELF" ? mode : names(key + "List");
  }
  function aliases(key: string, labels: Labels) {
    return Object.fromEntries(
      Object.keys(labels).map((k) => [k, names(key + k)]),
    );
  }
  const locations = (key: string) =>
    form.has(key + "All") ? null : form.getAll(key).map(String);
  return {
    branch_codes: locations("branch"),
    kiot_codes: locations("kiot"),
    modules: (Object.keys(modules) as Schema["Module"][]).filter((m) =>
      form.getAll("modules").includes(m),
    ),
    flags: Object.fromEntries(
      form.getAll("flags").map((f) => [String(f), true]),
    ),
    seller_scope: people("seller"),
    buyer_scope: people("buyer"),
    buyers: aliases("buyer", directory.branches),
    sellers: aliases("seller", directory.kiots),
  };
}

function Editor({
  user,
  directory,
  close,
  saved,
}: {
  user: Account | null;
  directory: Directory;
  close: () => void;
  saved: () => void;
}) {
  const [role, setRole] = useState<Schema["Role"]>(user?.role ?? "staff");
  const scope: Scope = user?.scope ?? directory.templates[role];
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setSaving(true);
    const form = new FormData(e.currentTarget);
    const scope = scopeFrom(form, directory);
    try {
      const result = user
        ? await api.PUT("/api/admin/users/{user_id}/scope", {
            params: { path: { user_id: user.id } },
            body: scope,
          })
        : await api.POST("/api/admin/users", {
            body: {
              role,
              scope,
              username: String(form.get("username")),
              full_name: String(form.get("name")),
              password: String(form.get("password")),
            },
          });
      if (result.response.ok) saved();
      else setError(message(result.error));
    } catch (e) {
      setError(message(e));
    } finally {
      setSaving(false);
    }
  }
  return (
    <Card className="mt-5 p-6">
      <h2 className="text-lg font-semibold">
        {user ? "Phân quyền cho " + user.username : "Tạo tài khoản"}
      </h2>
      <form
        className="mt-4 grid gap-6 text-sm accent-teal-700"
        onSubmit={submit}
      >
        {!user && (
          <div className="grid gap-4 md:grid-cols-2">
            <label>
              Tên đăng nhập
              <input
                className="field"
                name="username"
                required
                pattern="[a-z0-9][a-z0-9._\-]{2,79}"
                autoComplete="off"
              />
            </label>
            <label>
              Họ và tên
              <input className="field" name="name" required />
            </label>
            <label>
              Mật khẩu ban đầu
              <input
                className="field"
                type="password"
                name="password"
                autoComplete="new-password"
                required
                minLength={10}
                maxLength={256}
              />
            </label>
            <label>
              Mẫu quyền
              <select
                className="field"
                value={role}
                onChange={(e) => setRole(e.target.value as Schema["Role"])}
              >
                {Object.entries(roles).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
          </div>
        )}
        <div key={role} className="grid gap-6">
          <Checkboxes
            title="Mô-đun"
            name="modules"
            labels={modules}
            values={scope.modules}
          />
          <Checkboxes
            title="Chi nhánh"
            name="branch"
            labels={directory.branches}
            values={scope.branch_codes}
            all
          />
          <Checkboxes
            title="Kiot"
            name="kiot"
            labels={directory.kiots}
            values={scope.kiot_codes}
            all
          />
          <div className="grid gap-5 md:grid-cols-2">
            <People
              title="Người thu mua"
              name="buyer"
              locations={directory.branches}
              values={scope.buyer_scope}
              aliases={scope.buyers}
            />
            <People
              title="Nhân viên bán hàng"
              name="seller"
              locations={directory.kiots}
              values={scope.seller_scope}
              aliases={scope.sellers}
            />
          </div>
          <Checkboxes
            title="Quyền bổ sung"
            name="flags"
            labels={flags}
            values={Object.keys(scope.flags ?? {}).filter(
              (k) => scope.flags?.[k],
            )}
          />
        </div>
        {error && (
          <p role="alert" className="text-rose-700">
            {error}
          </p>
        )}
        <div className="flex gap-2">
          <button disabled={saving} className="button">
            {user ? "Lưu quyền" : "Tạo tài khoản"}
          </button>
          <button type="button" className="secondary" onClick={close}>
            Hủy
          </button>
        </div>
      </form>
    </Card>
  );
}

export default function Users() {
  const current = useUser();
  const [directory, setDirectory] = useState<Directory>();
  const [editing, setEditing] = useState<Account | null>();
  const [notice, setNotice] = useState("");
  function load() {
    return api
      .GET("/api/admin/users")
      .then(({ data, error }) => {
        setDirectory(data);
        if (!data) setNotice(message(error));
      })
      .catch((e) => setNotice(message(e)));
  }
  useEffect(() => {
    void load();
  }, []);
  async function toggle(user: Account) {
    const status = user.status === "locked" ? "active" : "locked";
    if (
      status === "locked" &&
      !window.confirm(
        "Khóa tài khoản " +
          user.username +
          " và kết thúc tất cả phiên đăng nhập?",
      )
    )
      return;
    try {
      const { response, error } = await api.PUT(
        "/api/admin/users/{user_id}/status",
        { params: { path: { user_id: user.id } }, body: { status } },
      );
      if (response.ok) {
        setNotice("Đã cập nhật trạng thái tài khoản.");
        await load();
      } else setNotice(message(error));
    } catch (e) {
      setNotice(message(e));
    }
  }
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Người dùng và quyền</h1>
        {editing === undefined && directory && (
          <button
            className="button"
            onClick={() => {
              setEditing(null);
              setNotice("");
            }}
          >
            Thêm người dùng
          </button>
        )}
      </div>
      {notice && (
        <p role="status" className="mt-4">
          {notice}
        </p>
      )}
      {directory &&
        (editing !== undefined ? (
          <Editor
            user={editing}
            directory={directory}
            close={() => setEditing(undefined)}
            saved={() => {
              setEditing(undefined);
              setNotice("Đã lưu tài khoản và quyền.");
              void load();
            }}
          />
        ) : (
          <Card className="mt-6 overflow-auto">
            <table className="grid-table whitespace-nowrap">
              <thead>
                <tr>
                  <th>Mã</th>
                  <th>Người dùng</th>
                  <th>Mẫu quyền</th>
                  <th>Trạng thái</th>
                  <th>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {directory.users.map((u) => (
                  <tr key={u.id}>
                    <td>{u.id}</td>
                    <td className="font-semibold">
                      {u.full_name}
                      <p className="font-normal text-muted-foreground">
                        {u.username}
                      </p>
                    </td>
                    <td>{roles[u.role]}</td>
                    <td
                      className={
                        u.status === "locked"
                          ? "text-rose-700"
                          : "text-teal-800"
                      }
                    >
                      {u.status === "active" ? "Hoạt động" : "Đã khóa"}
                    </td>
                    <td>
                      {u.id !== current.user_id ? (
                        <div className="flex gap-2">
                          <button
                            className="secondary"
                            onClick={() => {
                              setNotice("");
                              setEditing(u);
                            }}
                          >
                            Phân quyền
                          </button>
                          <button
                            className="secondary"
                            onClick={() => toggle(u)}
                          >
                            {u.status === "locked" ? "Mở khóa" : "Khóa"}
                          </button>
                        </div>
                      ) : (
                        "Bạn"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        ))}
    </>
  );
}
