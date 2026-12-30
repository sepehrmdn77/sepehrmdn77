// Runs inside headless Chrome. The film itself is questlog's own code (MIT, (c) 2026 Cevdet Baran Oral),
// taken from a pinned checkout; only the year it is given and one line of text are ours.
import { FPS, dayAt, plan, type Year } from "questlog/plan";
import { Film } from "questlog/film";
import { Letters } from "questlog/letters";
import { pick } from "questlog/songs";

let film: Film;
let letters: Letters;
let note = "";

const api = {
  open(year: Year, line: string, alphabet: string) {
    letters = new Letters(alphabet);
    note = line;
    const song = pick(year.languages);
    film = new Film(plan(year, song), year, song, "wide", letters);
    return { frames: film.frames, fps: FPS, song: song.title, by: song.by, total: film.plan.total, played: film.plan.played };
  },
  /** One frame as PNG, with the line that says which account this is. */
  async frame(n: number) {
    await film.exact(n);
    film.draw(n);
    const ctx = film.canvas.getContext("2d")!;
    const z = film.shape.zoom;
    if (note && dayAt(film.plan, n / FPS) >= 0) letters.draw(ctx, note, 5 * z, 52 * z, "line", "title", z);
    return film.canvas.toDataURL("image/png").split(",")[1];
  },
};
(window as unknown as { api: typeof api }).api = api;
