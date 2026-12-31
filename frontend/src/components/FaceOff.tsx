import type { FaceOff as Sides, Worth } from "../lib/faceoff";
import { shortNames } from "../lib/format";
import { PlayerAvatar, TeamLogo } from "./Media";
import { Src } from "./ui";

const SHOWN = 5; // the best players of each team; the others share 1 row

function Side({ worth, name, top, them }: { worth: Worth; name: string; top: number; them?: boolean }) {
  return (
    <div className={them ? "fo-side them" : "fo-side"}>
      <PlayerAvatar id={worth.player.player_id} size={38} />
      <span className="fo-name">{name}</span>
      <b className="num">{worth.points.toFixed(1)}</b>
      <span className="fo-bar" aria-hidden="true">
        <i style={{ width: `${(worth.points / top) * 100}%` }} />
      </span>
    </div>
  );
}

// The players of both teams, face to face: the points that each one adds to the predicted margin. The best ones are
// first, so a row is not a match-up on court.
export function FaceOff({ sides, us, them, usId, themId }: { sides: Sides; us: string; them: string; usId: string; themId: string }) {
  const names = shortNames([...sides.us, ...sides.them].map((w) => w.player));
  const name = (w: Worth) => names.get(w.player.player_id) ?? w.player.name;
  const top = Math.max(sides.us[0]!.points, sides.them[0]!.points, 0.1);
  const rest = (side: Worth[]) => side.slice(SHOWN).reduce((sum, w) => sum + w.points, 0);
  const others = (side: Worth[]) => side.length - SHOWN;
  return (
    <div className="fo">
      <ol>
        {sides.us.slice(0, SHOWN).map((mine, i) => (
          <li key={mine.player.player_id}>
            <Side worth={mine} name={name(mine)} top={top} />
            <Side worth={sides.them[i]!} name={name(sides.them[i]!)} top={top} them />
          </li>
        ))}
      </ol>
      <div className="fo-rest">
        <span>{others(sides.us) > 0 ? `${others(sides.us)} more` : "No others"}</span>
        <b className="num">{rest(sides.us).toFixed(1)}</b>
        <b className="num">{rest(sides.them).toFixed(1)}</b>
        <span>{others(sides.them) > 0 ? `${others(sides.them)} more` : "No others"}</span>
      </div>
      <div className="fo-total">
        <TeamLogo id={usId} size={30} label={us} />
        <Src k="faceoff">
          <b className="num">{sides.usTotal.toFixed(1)}</b>
        </Src>
        <span>All players</span>
        <Src k="faceoff">
          <b className="num">{sides.themTotal.toFixed(1)}</b>
        </Src>
        <TeamLogo id={themId} size={30} label={them} />
      </div>
    </div>
  );
}
