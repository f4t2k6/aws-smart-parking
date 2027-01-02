import { chromium } from "playwright";
import { createServer } from "http";
import { readFileSync } from "fs";
// Checks the static page in web/ with Playwright: sample-data mode, then real-API mode with a fake API.
// Run from the repo root: npm install --no-save playwright && node tests/web/check_web.mjs
const W = new URL("../../web/", import.meta.url);
const ty = { html: "text/html", css: "text/css", js: "text/javascript" };
const srv = createServer((q, r) => {
  const p = q.url.split("?")[0] === "/" ? "index.html" : q.url.split("?")[0].slice(1);
  try {
    r.writeHead(200, { "content-type": ty[p.split(".").pop()] || "text/plain" });
    r.end(readFileSync(new URL(p, W)));
  } catch {
    r.end();
  }
}).listen(8099);
const b = await chromium.launch({ channel: "chrome", args: ["--no-proxy-server"] });
let bad = 0;
const ok = (c, m) => {
  console.log(c ? "PASS" : "FAIL", m);
  if (!c) bad++;
};
const jpg = {
  name: "xe.jpg",
  mimeType: "image/jpeg",
  buffer: await (async () => {
    const p = await b.newPage();
    await p.setContent(
      "<body style='background:#889;display:grid;place-items:center;height:100vh;margin:0'><div style='background:#fff;border:6px solid #111;padding:20px;font:700 60px sans-serif'>59-X1<br>123.45</div>",
    );
    await p.setViewportSize({ width: 640, height: 480 });
    const s = await p.screenshot({ type: "jpeg" });
    await p.close();
    return s;
  })(),
};
async function open(vp = { width: 1280, height: 900 }, init, login) {
  const c = await b.newContext({ viewport: vp, timezoneId: "Asia/Ho_Chi_Minh" });
  const p = await c.newPage();
  p.errs = [];
  p.on("console", (m) => m.type() === "error" && p.errs.push(m.text()));
  p.on("pageerror", (e) => p.errs.push(String(e)));
  if (init) await init(p);
  await p.goto("http://127.0.0.1:8099/");
  if (login) await login(p);
  await p.waitForFunction(
    () => document.querySelector("#kpi-inside").textContent !== "-" || document.querySelector("#stats-message.error"),
  );
  return p;
}
await Promise.all([
  (async () => {
    const p = await open();
    await p.waitForSelector("#session-rows tr");
    await p.click("#submit");
    ok(/chọn một ảnh/.test(await p.textContent("#photo-error")), "submit without photo -> inline error");
    await p.setInputFiles("#photo", { name: "a.txt", mimeType: "text/plain", buffer: Buffer.from("x") });
    ok(/JPG/.test(await p.textContent("#photo-error")), "wrong type rejected");
    await p.setInputFiles("#photo", { name: "a.jpg", mimeType: "image/jpeg", buffer: Buffer.alloc(11e6) });
    ok(/10 MB/.test(await p.textContent("#photo-error")), "too large rejected");
    await p.setInputFiles("#photo", jpg);
    await p.waitForFunction(() => document.querySelector("#preview").naturalWidth > 0);
    ok(await p.isVisible("#preview"), "preview shown");
    const n = await p.locator("#session-rows tr").count();
    await p.click("#submit");
    ok(await p.isDisabled("#submit"), "button locked while working");
    await p.waitForSelector(".result-title");
    ok(/vào bãi/.test(await p.textContent("#result")), "ENTRY result");
    await p.waitForFunction((n) => document.querySelectorAll("#session-rows tr").length === n + 1, n);
    ok(true, "new session in the table");

    await p.check("[name=direction][value=out]", { force: true });
    await p.click("#submit");
    await p.waitForSelector(".result-title");
    ok(/Phí/.test(await p.textContent("#result")), "EXIT shows fee");
    for (const [s, t] of [
      ["UNREADABLE", "Không đọc"],
      ["ALREADY_INSIDE", "đang ở trong"],
      ["NO_OPEN_SESSION", "Không tìm thấy"],
      ["FAILED", "bị lỗi"],
      ["network", "không thành công"],
    ]) {
      await p.selectOption("#scenario", s);
      await p.click("#submit");
      await p.waitForSelector(".result-title");
      ok((await p.textContent("#result")).includes(t), "scenario " + s);
    }

    await p.fill("#search", "59x1-123.45");
    ok((await p.locator("#session-rows tr").count()) >= 1, "search by full plate matches masked");
    await p.fill("#search", "ZZZ");
    ok(/Không có phiên/.test(await p.textContent("#sessions-message")), "empty search");
    await p.fill("#search", "");
    await p.selectOption("#status", "OPEN");
    ok(!(await p.textContent("#session-rows")).includes("Đã ra"), "status filter");
    ok(
      (await p.locator("#session-rows tr td:first-child").allTextContents()).every((t) => t.endsWith("***")),
      "list masks plates",
    );
    await p.hover(".hit >> nth=8");
    ok(await p.isVisible("#tooltip"), "tooltip on hover");
    ok(p.errs.length === 0, "no console errors " + p.errs.join("|"));
  })(),
  (async () => {
    for (const [w, h] of [
      [375, 800],
      [768, 1000],
      [1024, 800],
      [1440, 900],
    ]) {
      const p = await open({ width: w, height: h });
      await p.waitForSelector("#session-rows tr");
      const o = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      ok(o <= 0, "no horizontal scroll at " + w + " (" + o + ")");
      if (w === 375) {
        const small = await p.evaluate(() =>
          [
            ...document.querySelectorAll(
              "button,select,input:not([type=radio]):not([type=file]),.segmented label,nav a,summary",
            ),
          ]
            .filter((e) => e.offsetParent && e.getBoundingClientRect().height < 44)
            .map((e) => e.id || e.tagName),
        );
        ok(!small.length, "touch targets >=44px " + small);
      }
    }
  })(),
  (async () => {
    const p = await open();
    const seen = [];
    for (let i = 0; i < 14; i++) {
      await p.keyboard.press("Tab");
      seen.push(
        await p.evaluate(
          () =>
            document.activeElement.id ||
            document.activeElement.className ||
            document.activeElement.textContent.trim().slice(0, 12) ||
            document.activeElement.name,
        ),
      );
    }
    console.log("tab order:", seen.join(" > "));
    ok(seen.includes("photo") && seen.includes("submit"), "keyboard reaches upload");
  })(),
  (async () => {
    let polls = 0;
    const calls = [];
    const p = await open(undefined, async (p) => {
      await p.route("**/config.js", (r) =>
        r.fulfill({ contentType: "text/javascript", body: 'window.API_BASE="http://api.test"' }),
      );
      await p.route("http://s3.test/**", (r) => {
        calls.push(r.request().method() + " " + r.request().headers()["content-type"]);
        r.fulfill({
          status: 200,
          headers: {
            "access-control-allow-origin": "*",
            "access-control-allow-headers": "*",
            "access-control-allow-methods": "*",
          },
        });
      });
      await p.route("http://api.test/**", (r) => {
        const u = new URL(r.request().url());
        const h = { "access-control-allow-origin": "*", "access-control-allow-headers": "content-type,x-access-code" };
        const j = (o, s = 200) =>
          r.fulfill({ status: s, headers: h, contentType: "application/json", body: JSON.stringify(o) });
        if (r.request().method() === "OPTIONS") return r.fulfill({ status: 204, headers: h });
        if (r.request().headers()["x-access-code"] !== "right") return j({}, 401);
        if (u.pathname === "/upload-url") {
          calls.push(r.request().postData());
          return j({ uploadUrl: "http://s3.test/k", key: "raw-images/in/a b.jpg" });
        }
        if (u.pathname === "/result") {
          polls++;
          calls.push(u.searchParams.get("key"));
          return polls === 1
            ? j({}, 429)
            : polls === 2
              ? j({ action: "PENDING" })
              : j({
                  action: "EXIT",
                  plate: "<img src=x onerror=alert(1)>",
                  entryTime: "2027-01-01T08:00:00+07:00",
                  eventTime: "2027-01-01T11:30:00+07:00",
                  durationMinutes: 210,
                  fee: 9000,
                });
        }
        if (u.pathname === "/sessions") return j({ items: [] });
        return j({}, 500);
      });
    }, async (p) => {
      ok(!(await p.isVisible("#main")) && (await p.isVisible("#access-form")), "real mode asks for the access code first");
      await p.fill("#access-code", "wrong");
      await p.keyboard.press("Enter");
      await p.waitForFunction(() => /không đúng/.test(document.querySelector("#access-error").textContent));
      ok(!(await p.isVisible("#main")), "wrong code keeps the page hidden");
      await p.fill("#access-code", "right");
      await p.keyboard.press("Enter");
      await p.waitForSelector("#main", { state: "visible" });
    });
    ok(
      !(await p.isVisible("#mock-banner")) && !(await p.isVisible("#mock-options")),
      "real mode hides sample-data controls",
    );
    ok(/mã 500/.test(await p.textContent("#stats-message")), "stats error shown");
    ok(/Chưa có phiên/.test(await p.textContent("#sessions-message")), "empty list message");
    await p.setInputFiles("#photo", jpg);
    await p.click("#submit");
    await p.waitForSelector(".result-title", { timeout: 15000 });
    const t = await p.textContent("#result");
    ok(
      t.includes("3 giờ 30 phút") && t.includes("9.000đ") && t.includes("08:00") && t.includes("<img"),
      "real API flow, 429 retried, HTML not executed",
    );
    console.log(calls);
  })(),
]);
await b.close();
srv.close();
console.log(bad ? `${bad} FAILED` : "ALL PASS");
