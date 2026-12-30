import { useState } from "react";
import playerSilhouette from "../assets/player-silhouette.svg";
import teamSilhouette from "../assets/team-silhouette.svg";
import { NBA_CDN_URL } from "../config";

// Player photos come from the NBA CDN, by the NBA ids that the data already uses.
// A photo is a transparent PNG (260x190). For an unknown player id the CDN answers with its own silhouette,
// so the local silhouette only shows when the CDN cannot be reached.
export const headshotUrl = (playerId: string) => `${NBA_CDN_URL}/headshots/nba/latest/260x190/${playerId}.png`;

// The logos of 2025-26, by team id. The CDN only serves the newest logo, which is wrong for the replay season.
// shortcut: older seasons show the 2025-26 logo too, add a folder for each season when the app must show old logos.
const LOGOS = import.meta.glob<string>("../assets/logos/*.svg", { eager: true, query: "?url", import: "default" });

// Returns the image source, or the fallback once that source failed to load. A new source tries again.
function useFallback(src: string, fallback: string) {
  const [failed, setFailed] = useState<string>();
  return { src: failed === src ? fallback : src, onError: () => setFailed(src) };
}

// The photo of a player, with the local silhouette when the CDN cannot be reached. For SVG <image> elements.
export const usePlayerImage = (id: string) => useFallback(headshotUrl(id), playerSilhouette);

// A round player photo. The name is shown next to it, so the image is decorative unless a label is given.
export function PlayerAvatar({ id, size = 32, label }: { id: string; size?: number; label?: string }) {
  const image = useFallback(headshotUrl(id), playerSilhouette);
  return (
    <span className="avatar" style={{ width: size, height: size }}>
      <img src={image.src} onError={image.onError} alt={label ?? ""} loading="lazy" decoding="async" />
    </span>
  );
}

// A team logo, or the local crest for a team with no logo. The team name is usually next to it, so the image is decorative unless a label is given.
export function TeamLogo({ id, size = 20, label }: { id: string; size?: number; label?: string }) {
  return (
    <img
      className="team-logo"
      src={LOGOS[`../assets/logos/${id}.svg`] ?? teamSilhouette}
      width={size}
      height={size}
      style={{ padding: size * 0.08 }}
      alt={label ?? ""}
      loading="lazy"
      decoding="async"
    />
  );
}
