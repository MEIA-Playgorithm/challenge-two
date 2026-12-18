import { useState } from "react";
import playerSilhouette from "../assets/player-silhouette.svg";
import teamSilhouette from "../assets/team-silhouette.svg";
import { NBA_CDN_URL } from "../config";

// Player photos and team logos come from the NBA CDN, by the NBA ids that the data already uses.
// A photo is a transparent PNG (260x190). For an unknown player id the CDN answers with its own silhouette,
// so the local silhouettes only show when the CDN cannot be reached. An unknown team id gives an error,
// so the local crest also shows for a team with no logo.
export const headshotUrl = (playerId: string) => `${NBA_CDN_URL}/headshots/nba/latest/260x190/${playerId}.png`;
export const teamLogoUrl = (teamId: string) => `${NBA_CDN_URL}/logos/nba/${teamId}/global/L/logo.svg`;

// Returns the image source, or the fallback once that source failed to load. A new source tries again.
export function useFallback(src: string, fallback: string) {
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

// A team logo. The team name is usually next to it, so the image is decorative unless a label is given.
export function TeamLogo({ id, size = 20, label }: { id: string; size?: number; label?: string }) {
  const image = useFallback(teamLogoUrl(id), teamSilhouette);
  return (
    <img
      className="team-logo"
      src={image.src}
      onError={image.onError}
      width={size}
      height={size}
      alt={label ?? ""}
      loading="lazy"
      decoding="async"
    />
  );
}
