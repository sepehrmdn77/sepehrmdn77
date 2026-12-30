// Turns one account's days (written by render.py) into year-<login>.webp, a silent film that plays by itself in the README.
//
//   node scripts/year/render.mjs --questlog <checkout> --data years/year-<login>.json --out dist
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { copyFileSync, existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";

const arg = (name) => process.argv[process.argv.indexOf(`--${name}`) + 1];
const [questlog, out] = [path.resolve(arg("questlog")), path.resolve(arg("out"))];
const data = JSON.parse(readFileSync(arg("data"), "utf8"));
const here = path.dirname(fileURLToPath(import.meta.url));
const tmp = mkdtempSync(path.join(tmpdir(), "year-"));

const bundle = await build({
  entryPoints: [path.join(here, "page.ts")], bundle: true, write: false, format: "iife", target: "chrome120",
  alias: { questlog: path.join(questlog, "site/components/year") },
});
const script = bundle.outputFiles[0].text;

// The film fetches its paintings from /art/<place>/<picture>.webp
const server = createServer((req, res) => {
  const art = req.url.match(/^\/art\/([a-z-]+)\/([a-z-]+\.webp)$/);
  const file = art && path.join(questlog, "art", art[1], art[2]);
  if (file && existsSync(file)) return res.writeHead(200, { "content-type": "image/webp" }).end(readFileSync(file));
  if (req.url === "/") return res.writeHead(200, { "content-type": "text/html" }).end("<!doctype html>");
  res.writeHead(404).end();
}).listen(0, "127.0.0.1");
await new Promise((ok) => server.once("listening", ok));

const browser = await chromium.launch({ channel: "chrome" });
try {
  const page = await browser.newPage();
  page.on("pageerror", (e) => console.error(e));
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  await page.addScriptTag({ content: script });
  const film = await page.evaluate(([y, n, a]) => window.api.open(y, n, a),
    [data.year, data.note, readFileSync(path.join(questlog, "src/alphabet.txt"), "utf8")]);
  if (film.total !== data.total) throw new Error(`the film counts ${film.total}, GitHub ${data.total}`);
  console.log(`${data.login}: ${film.total} contributions on ${film.played} days, ${film.song}, ${(film.frames / film.fps).toFixed(1)} s`);

  const ff = spawn("ffmpeg", ["-y", "-v", "error", "-f", "image2pipe", "-c:v", "png", "-framerate", String(film.fps), "-i", "-",
    "-vf", "fps=10", "-c:v", "libwebp_anim", "-lossless", "0", "-quality", "60", "-compression_level", "5", "-loop", "0", path.join(tmp, "year.webp"),
  ], { stdio: ["pipe", "inherit", "inherit"] });
  const done = new Promise((ok, no) => ff.on("close", (code) => (code ? no(new Error(`ffmpeg: ${code}`)) : ok())));
  for (let n = 0; n < film.frames; n++) {
    const png = Buffer.from(await page.evaluate((i) => window.api.frame(i), n), "base64");
    if (!ff.stdin.write(png)) await new Promise((ok) => ff.stdin.once("drain", ok));
  }
  ff.stdin.end();
  await done;
  // Only a finished film replaces the last one.
  copyFileSync(path.join(tmp, "year.webp"), path.join(out, `year-${data.login}.webp`));
} finally {
  await browser.close();
  server.close();
  rmSync(tmp, { recursive: true, force: true });
}
