import { expect, test } from "vitest";
import { loginDelay } from "./login";

test("M6, đăng xuất liên tab và sáu vai trò dùng chung hạn mức đăng nhập", () => {
  const completions: number[] = [];
  for (let attempt = 0; attempt < 30; attempt++) {
    const now = attempt * 1500;
    expect(loginDelay(completions, now)).toBe(0);
    completions.push(now + 100);
  }
  expect(loginDelay(completions, 51000)).toBe(9100);
  expect(loginDelay(completions, 60100)).toBe(0);
  completions.push(60200);
  expect(loginDelay(completions, 61000)).toBe(600);
  expect(loginDelay(completions, 122000)).toBe(0);
});
