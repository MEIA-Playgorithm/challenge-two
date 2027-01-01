import type { CSSProperties } from "react";

// The colours of each team, the best known one first. The first one is the light of the page when the team is chosen.
const COLORS: Record<string, [string, ...string[]]> = {
  "1610612737": ["#e03a3e", "#fdb927"], "1610612738": ["#007a33", "#ba9653"], "1610612739": ["#860038", "#fdbb30"], "1610612740": ["#0c2340", "#c8a45c", "#c8102e"],
  "1610612741": ["#ce1141"], "1610612742": ["#0064b1", "#b8c4ca"], "1610612743": ["#0e2240", "#fec524", "#8b2131"], "1610612744": ["#1d428a", "#ffc72c"],
  "1610612745": ["#ce1141", "#c4ced4"], "1610612746": ["#c8102e", "#4891ce"], "1610612747": ["#552583", "#fdb927"], "1610612748": ["#98002e", "#f9a01b"],
  "1610612749": ["#00471b", "#eee1c6"], "1610612750": ["#236192", "#78be20"], "1610612751": ["#777d84", "#e8eaec"], "1610612752": ["#006bb6", "#f58426"],
  "1610612753": ["#0077c0", "#c4ced4"], "1610612754": ["#fdbb30", "#4d72b0"], "1610612755": ["#006bb6", "#ed174c"], "1610612756": ["#e56020", "#f9ad1b"],
  "1610612757": ["#e03a3e"], "1610612758": ["#5a2d81", "#8a979e"], "1610612759": ["#c4ced4", "#8a8d8f"], "1610612760": ["#007ac1", "#ef3b24", "#fdbb30"],
  "1610612761": ["#ce1141", "#a1a1a4"], "1610612762": ["#753bbd", "#79bde8"], "1610612763": ["#5d76a9", "#f5b112"], "1610612764": ["#e31837", "#4d72b0"],
  "1610612765": ["#c8102e", "#4a6fd0"], "1610612766": ["#00788c", "#8d7fd6"],
};
const NONE = "#5b626b";
const NEUTRAL = "#e6e8ea"; // for an opponent whose colours are all too close to ours

/** The light of a team behind the glass and on its entrance. */
export const teamColor = (id?: string) => (id && COLORS[id]?.[0]) || NONE;

type Triple = [number, number, number];
const linear = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const gamma = (c: number) => (c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055);
const rgbOf = (hex: string): Triple => [1, 3, 5].map((i) => linear(parseInt(hex.slice(i, i + 2), 16) / 255)) as Triple;
const hexOf = (rgb: Triple) => `#${rgb.map((c) => Math.round(gamma(Math.min(1, Math.max(0, c))) * 255).toString(16).padStart(2, "0")).join("")}`;
const labOf = ([r, g, b]: Triple): Triple => {
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
};
const rgbFrom = ([L, a, b]: Triple): Triple => {
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s, -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s];
};
const light = ([r, g, b]: Triple) => 0.2126 * r + 0.7152 * g + 0.0722 * b;

export const contrast = (a: string, b: string) => {
  const [x, y] = [light(rgbOf(a)), light(rgbOf(b))];
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
};
/** The distance of 2 colours in OKLab, as an eye with deuteranopia sees them when deutan is true (Machado, 2009). */
export const distance = (a: string, b: string, deutan = false) => {
  const seen = (hex: string) => {
    const [r, g, bl] = rgbOf(hex);
    return labOf(deutan ? ([0.367322 * r + 0.860646 * g - 0.227968 * bl, 0.280085 * r + 0.672501 * g + 0.047413 * bl, -0.01182 * r + 0.04294 * g + 0.968881 * bl].map((c) => Math.min(1, Math.max(0, c))) as Triple) : [r, g, bl]);
  };
  const [x, y] = [seen(a), seen(b)];
  return Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]);
};

export const SURFACE = "#2d2f33"; // the lightest a glass card gets under a colour
const FAR = 0.13; // closer than this, 2 bars look like 1 team

/** The same colour, light enough for this contrast on a card. It loses chroma where the screen cannot show it. */
function lifted(hex: string, ratio: number): { hex: string; by: number } {
  const [L, a, b] = labOf(rgbOf(hex));
  for (let up = 0; L + up < 1; up += 0.01) {
    let c = 1;
    let rgb = rgbFrom([L + up, a, b]);
    while (c > 0 && rgb.some((v) => v < -0.002 || v > 1.002)) {
      c -= 0.04;
      rgb = rgbFrom([L + up, a * c, b * c]);
    }
    const out = up === 0 ? hex : hexOf(rgb);
    if (contrast(out, SURFACE) >= ratio) return { hex: out, by: up };
  }
  return { hex: NEUTRAL, by: 1 };
}

/** The colours of a team that work on a card. A near black needs so much light that nobody knows it any more, so it goes last. */
const usable = (id: string) => {
  const all = (COLORS[id] ?? [NONE]).map((c) => lifted(c, 3));
  return [...all.filter((c) => c.by <= 0.22), ...all.filter((c) => c.by > 0.22)].map((c) => c.hex);
};
const apart = (a: string, b: string) => Math.min(distance(a, b), distance(a, b, true));

/** A lighter version of a colour, for the eye that sees red and green as 1 colour but still sees light and dark. */
function lighter(hex: string, from: string): string | undefined {
  for (let ratio = 3.5; ratio <= 7.5; ratio += 0.5) {
    const c = lifted(hex, ratio).hex;
    if (apart(from, c) >= FAR) return c;
  }
}

/** 2 colours for a game: ours stays the same in every game, and theirs moves when the 2 are too close. */
export function pairOf(us: string, them?: string): { us: string; them: string } {
  const ours = usable(us)[0]!;
  const theirs = them ? usable(them) : [];
  const first = theirs[0];
  // Red against green: other hues for most people, so the opponent keeps his colour, only lighter.
  const shade = first && distance(ours, first) >= FAR && apart(ours, first) < FAR ? lighter(first, ours) : undefined;
  const options = [...(shade ? [shade] : theirs), NEUTRAL, "#8d949b"];
  return { us: ours, them: options.find((c) => apart(ours, c) >= FAR) ?? options.reduce((best, c) => (apart(ours, c) > apart(ours, best) ? c : best)) };
}

const inkOn = (hex: string) => (contrast(hex, "#000000") >= contrast(hex, "#ffffff") ? "#000000" : "#ffffff");

/** The colours of a game as CSS variables: a fill, a text and the ink on the fill for each side, and the light of each team. */
export function gameColors(us: string, them?: string): CSSProperties {
  const pair = pairOf(us, them);
  return {
    "--us": pair.us, "--us-text": lifted(pair.us, 4.6).hex, "--us-ink": inkOn(pair.us), "--us-light": teamColor(us),
    "--them": pair.them, "--them-text": lifted(pair.them, 4.6).hex, "--them-light": them ? teamColor(them) : NONE,
  } as CSSProperties;
}
