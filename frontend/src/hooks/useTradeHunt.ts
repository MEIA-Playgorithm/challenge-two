import { useEffect, useState } from "react";
import { postTradeSearch, type FoundTrade } from "../api";

export type HuntedTrade = { partnerId: string; trade: FoundTrade };
export type TradeHunt = { found: HuntedTrade[]; searched: number; seen: string[]; failed: string[]; swaps: number; done: boolean };

const AT_ONCE = 2; // more searches at the same time only make each one slower

// Searches a trade with each partner team, a few at a time, and gives the trades as soon as they come.
export function useTradeHunt(teamId: string, gameId: string, partners: string[], untouchable: string[]): TradeHunt {
  const [hunt, setHunt] = useState<Omit<TradeHunt, "done">>({ found: [], searched: 0, seen: [], failed: [], swaps: 0 });
  const key = JSON.stringify([teamId, gameId, partners, untouchable]);
  useEffect(() => {
    let live = true;
    const queue = [...partners];
    setHunt({ found: [], searched: 0, seen: [], failed: [], swaps: 0 });
    const work = async () => {
      for (let partnerId = queue.shift(); live && partnerId; partnerId = queue.shift()) {
        const id = partnerId;
        const answer = await postTradeSearch(teamId, gameId, { partner_id: id, untouchable, wanted: [] }).then((r) => r, () => null);
        if (!live) return;
        setHunt((h) => ({
          found: [...h.found, ...(answer?.trades ?? []).map((trade) => ({ partnerId: id, trade }))].sort((a, b) => gain(b) - gain(a)),
          searched: h.searched + 1,
          seen: [...h.seen, id],
          swaps: h.swaps + (answer?.swaps ?? 0), // the swaps that the app tried
          failed: answer ? h.failed : [...h.failed, id],
        }));
      }
    };
    for (let i = 0; i < AT_ONCE; i++) void work();
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return { ...hunt, done: hunt.searched === partners.length };
}

const gain = (t: HuntedTrade) => t.trade.result.ours.margin_change ?? 0;
