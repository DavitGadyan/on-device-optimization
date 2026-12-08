#!/usr/bin/env node
// Scripted demo recording for the web apps.
//
//   node foundation/scripts/record_web_demo.mjs sentineledge/demo/steps.json
//
// steps.json:
//   { "url": "http://localhost:5102/", "name": "sentineledge-dashboard",
//     "viewport": [1440, 900], "seconds": 60,
//     "steps": [ {"wait": 3000}, {"click": "text=Run"}, {"scroll": 900},
//                {"screenshot": "01-live"}, {"eval": "window.scrollTo(0,0)"},
//                {"waitFor": "text=intrusion"}, {"type": ["#q", "hello"]} ] }
//
// Writes <steps dir>/<name>.mp4 (H.264, exactly `seconds` long, padded with the last frame if the
// steps finish early) and one PNG per screenshot step. The browser runs at the viewport size, so the
// video shows the page as a visitor sees it.
import { chromium } from "playwright";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, readdirSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";

const specPath = resolve(process.argv[2] ?? "");
const spec = JSON.parse(readFileSync(specPath, "utf8"));
const outDir = dirname(specPath);
const [width, height] = spec.viewport ?? [1440, 900];
const seconds = spec.seconds ?? 60;
const videoDir = mkdtempSync(join(tmpdir(), "demo-"));

const browser = await chromium.launch({ args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", ...(spec.chromeArgs ?? [])] });
const context = await browser.newContext({
  viewport: { width, height },
  deviceScaleFactor: 1,
  recordVideo: { dir: videoDir, size: { width, height } },
  permissions: spec.permissions ?? [],
});
const page = await context.newPage();
const errors = [];
page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
page.on("pageerror", (e) => errors.push(String(e)));

const opened = Date.now();
let started = opened; // video time zero: moved to the end of step `trimAfterStep` so loading is cut out
await page.goto(spec.url, { waitUntil: "domcontentloaded" }); // live pages poll, so "networkidle" never comes
for (const [index, step] of (spec.steps ?? []).entries()) {
  if (step.wait) await page.waitForTimeout(step.wait);
  else if (step.waitFor) await page.locator(step.waitFor).first().waitFor({ timeout: step.timeout ?? 30000 });
  else if (step.click) await page.locator(step.click).first().click({ timeout: step.timeout ?? 15000 });
  else if (step.type) await page.locator(step.type[0]).first().fill(step.type[1]);
  else if (step.press) await page.keyboard.press(step.press);
  else if (step.scroll !== undefined) {
    // Smooth scroll so the video reads as a person scrolling.
    await page.evaluate(async (dy) => {
      const steps = 30;
      for (let i = 0; i < steps; i++) { window.scrollBy(0, dy / steps); await new Promise((r) => setTimeout(r, 16)); }
    }, step.scroll);
    await page.waitForTimeout(step.pause ?? 400);
  } else if (step.scrollTo) {
    // Smooth scroll so the element's top sits `offset` px below the viewport top.
    await page.evaluate(async ([sel, offset]) => {
      const el = document.querySelector(sel);
      if (!el) return;
      const target = el.getBoundingClientRect().top + window.scrollY - offset;
      const start = window.scrollY, steps = 36;
      for (let i = 1; i <= steps; i++) {
        const t = i / steps, ease = t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2;
        window.scrollTo(0, start + (target - start) * ease);
        await new Promise((r) => setTimeout(r, 16));
      }
    }, [step.scrollTo, step.offset ?? 24]);
    await page.waitForTimeout(step.pause ?? 400);
  } else if (step.clickAt) {
    // Click at a fraction of an element's box: {"clickAt": [selector, fx, fy]}.
    const box = await page.locator(step.clickAt[0]).first().boundingBox();
    if (box) await page.mouse.click(box.x + box.width * step.clickAt[1], box.y + box.height * step.clickAt[2]);
    await page.waitForTimeout(step.pause ?? 250);
  } else if (step.eval) await page.evaluate(step.eval);
  else if (step.screenshot) await page.screenshot({ path: join(outDir, `${step.screenshot}.png`), fullPage: !!step.fullPage });
  else if (step.mouse) await page.mouse.click(step.mouse[0], step.mouse[1]);
  if (index === spec.trimAfterStep) started = Date.now();
}
const used = (Date.now() - started) / 1000;
if (used < seconds) await page.waitForTimeout((seconds - used) * 1000 + 500);
await context.close();
await browser.close();

const webm = readdirSync(videoDir).find((f) => f.endsWith(".webm"));
const mp4 = join(outDir, `${spec.name}.mp4`);
const trim = ((started - opened) / 1000).toFixed(2);
execFileSync("ffmpeg", ["-v", "error", "-y", "-ss", trim, "-i", join(videoDir, webm), "-t", String(seconds), "-vf", "fps=30",
  "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4]);
rmSync(videoDir, { recursive: true, force: true });
console.log(JSON.stringify({ video: mp4, trimmed_s: Number(trim), steps_seconds: Math.round(used), console_errors: errors }, null, 2));
if (errors.length) process.exitCode = 2;
