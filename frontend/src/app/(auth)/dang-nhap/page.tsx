import { Card, CardHeader, CardTitle } from "@/components/ui/card";

export default function LoginPage() {
  return (
    <main className="grid grow place-items-center px-5 py-12">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <p className="text-sm font-medium text-muted-foreground">
            Thiên Tiến
          </p>
          <CardTitle className="text-2xl">Đăng nhập</CardTitle>
        </CardHeader>
      </Card>
    </main>
  );
}
