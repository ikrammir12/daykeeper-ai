import { formatTime } from '../lib/api';

export type Block = { id: string; title: string; start: string; end: string };
/** Today's commitments on a horizontal hour scale. */
export default function Timeline({ blocks }: { blocks: Block[] }) {
  if (!blocks.length) return <p className="empty">Nothing is scheduled today.</p>;
  const hour = (v: string) => new Date(v).getHours() + new Date(v).getMinutes() / 60;
  const from = Math.floor(Math.min(9, ...blocks.map(b => hour(b.start))));
  const to = Math.ceil(Math.max(19, ...blocks.map(b => hour(b.end))));
  const pos = (h: number) => ((h - from) / (to - from)) * 100;
  const now = new Date();
  const ends: number[] = [];
  const placed = blocks.map(b => {
    const left = pos(hour(b.start));
    const width = Math.max(10, pos(hour(b.end)) - left);
    let lane = ends.findIndex(end => end <= left);
    if (lane < 0) lane = ends.length;
    ends[lane] = left + width;
    return { ...b, left, width, lane };
  });
  return <div style={{ overflowX: 'auto' }}>
    <div className="tl" style={{ height: Math.max(1, ends.length) * 52 + 4 }}>
      <i className="now" style={{ left: `${Math.max(0, Math.min(100, pos(now.getHours() + now.getMinutes() / 60)))}%` }} />
      {placed.map(b => <div className="ev" key={b.id} title={`${b.title}, ${formatTime(b.start)}`} style={{ left: `${b.left}%`, width: `${b.width}%`, top: b.lane * 52 }}><small>{formatTime(b.start)}</small>{b.title}</div>)}
    </div>
    <div className="axis">{[0, 1, 2, 3, 4].map(i => <span key={i}>{Math.round(from + ((to - from) * i) / 5)}:00</span>)}</div>
  </div>;
}
