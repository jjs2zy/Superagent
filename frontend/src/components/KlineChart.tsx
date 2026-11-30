import { useState, useEffect, useMemo } from "react";
import { X, BarChart2 } from "lucide-react";
import { useLocale } from "../i18n";

interface Candle {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

interface Props {
  symbol: string;
  name: string;
  onClose: () => void;
}

const PERIODS = [
  { label: "1W", value: "5d", interval: "15m" },
  { label: "1M", value: "1mo", interval: "1d" },
  { label: "3M", value: "3mo", interval: "1d" },
  { label: "6M", value: "6mo", interval: "1d" },
  { label: "1Y", value: "1y", interval: "1wk" },
];

function CandlestickSVG({ data }: { data: Candle[] }) {
  if (!data.length) return null;

  const W = 700;
  const H = 320;
  const padTop = 20;
  const padBottom = 40;
  const padLeft = 60;
  const padRight = 20;
  const chartW = W - padLeft - padRight;
  const chartH = H - padTop - padBottom;

  const allHighs = data.map((d) => d.high);
  const allLows = data.map((d) => d.low);
  const minPrice = Math.min(...allLows);
  const maxPrice = Math.max(...allHighs);
  const priceRange = maxPrice - minPrice || 1;

  const candleWidth = Math.max(2, Math.min(12, (chartW / data.length) * 0.7));
  const gap = chartW / data.length;

  const yScale = (price: number) => padTop + chartH - ((price - minPrice) / priceRange) * chartH;

  // Grid lines
  const gridLines = 5;
  const gridPrices = Array.from({ length: gridLines + 1 }, (_, i) =>
    minPrice + (priceRange / gridLines) * i
  );

  // Volume
  const maxVol = Math.max(...data.map((d) => d.volume)) || 1;
  const volH = 50;

  return (
    <svg width="100%" viewBox={`0 0 ${W} ${H + volH + 10}`} style={{ display: "block" }}>
      {/* Grid */}
      {gridPrices.map((price, i) => (
        <g key={i}>
          <line x1={padLeft} y1={yScale(price)} x2={W - padRight} y2={yScale(price)}
            stroke="var(--border)" strokeWidth={0.5} strokeDasharray="4,4" />
          <text x={padLeft - 8} y={yScale(price) + 4} textAnchor="end"
            fill="var(--text-muted)" fontSize={10}>
            {price >= 1000 ? price.toLocaleString(undefined, { maximumFractionDigits: 0 }) :
             price >= 1 ? price.toFixed(2) : price.toFixed(4)}
          </text>
        </g>
      ))}

      {/* Candles */}
      {data.map((d, i) => {
        const x = padLeft + i * gap + gap / 2;
        const isUp = d.close >= d.open;
        const color = isUp ? "var(--accent-green)" : "var(--accent-red)";
        const bodyTop = yScale(Math.max(d.open, d.close));
        const bodyBottom = yScale(Math.min(d.open, d.close));
        const bodyHeight = Math.max(1, bodyBottom - bodyTop);

        return (
          <g key={i}>
            {/* Wick */}
            <line x1={x} y1={yScale(d.high)} x2={x} y2={yScale(d.low)}
              stroke={color} strokeWidth={1} />
            {/* Body */}
            <rect x={x - candleWidth / 2} y={bodyTop} width={candleWidth} height={bodyHeight}
              fill={isUp ? "transparent" : color} stroke={color} strokeWidth={1} rx={0.5} />
          </g>
        );
      })}

      {/* Volume bars */}
      {data.map((d, i) => {
        const x = padLeft + i * gap + gap / 2;
        const isUp = d.close >= d.open;
        const volBarH = (d.volume / maxVol) * volH;
        return (
          <rect key={`v${i}`} x={x - candleWidth / 2} y={H + 10 + volH - volBarH}
            width={candleWidth} height={volBarH}
            fill={isUp ? "rgba(16,185,129,0.3)" : "rgba(239,68,68,0.3)"} />
        );
      })}

      {/* Date labels */}
      {data.filter((_, i) => i % Math.max(1, Math.floor(data.length / 6)) === 0).map((d, i, arr) => {
        const origIdx = data.indexOf(d);
        const x = padLeft + origIdx * gap + gap / 2;
        return (
          <text key={`dt${i}`} x={x} y={H - 4} textAnchor="middle" fill="var(--text-muted)" fontSize={9}>
            {d.date.length > 10 ? d.date.slice(5) : d.date.slice(5)}
          </text>
        );
      })}

      {/* Volume label */}
      <text x={padLeft} y={H + 18} fill="var(--text-muted)" fontSize={9}>Vol</text>
    </svg>
  );
}

export default function KlineChart({ symbol, name, onClose }: Props) {
  const [data, setData] = useState<Candle[]>([]);
  const [loading, setLoading] = useState(true);
  const [period, setPeriod] = useState(PERIODS[2]); // default 3M
  const [hovered, setHovered] = useState<Candle | null>(null);
  const { t } = useLocale();

  useEffect(() => {
    setLoading(true);
    fetch(`/api/kline/${encodeURIComponent(symbol)}?period=${period.value}&interval=${period.interval}`)
      .then((r) => r.json())
      .then((d) => { setData(d.data || []); setLoading(false); })
      .catch(() => setLoading(false));
  }, [symbol, period]);

  const latest = data.length ? data[data.length - 1] : null;
  const first = data.length ? data[0] : null;
  const totalChange = latest && first ? latest.close - first.open : 0;
  const totalChangePct = first && first.open ? (totalChange / first.open) * 100 : 0;

  return (
    <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal-content" style={{ width: 780, maxWidth: "95vw" }}>
        <div className="modal-header">
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <BarChart2 size={18} />
            <span style={{ fontSize: 16, fontWeight: 700 }}>{name}</span>
            <span style={{ fontSize: 12, color: "var(--text-muted)" }}>{symbol}</span>
            {latest && (
              <>
                <span style={{ fontSize: 18, fontWeight: 700, marginLeft: 8 }}>
                  {latest.close >= 1 ? latest.close.toLocaleString(undefined, { maximumFractionDigits: 2 }) : latest.close.toFixed(4)}
                </span>
                <span style={{
                  fontSize: 13, fontWeight: 600,
                  color: totalChange >= 0 ? "var(--accent-green)" : "var(--accent-red)",
                }}>
                  {totalChange >= 0 ? "+" : ""}{totalChange.toFixed(2)} ({totalChangePct >= 0 ? "+" : ""}{totalChangePct.toFixed(2)}%)
                </span>
              </>
            )}
          </div>
          <button className="btn-icon" onClick={onClose}><X size={18} /></button>
        </div>

        {/* Period selector */}
        <div style={{ display: "flex", gap: 4, padding: "8px 20px", borderBottom: "1px solid var(--border)" }}>
          {PERIODS.map((p) => (
            <button key={p.label}
              className={`category-tab ${period.label === p.label ? "active" : ""}`}
              onClick={() => setPeriod(p)}
              style={{ padding: "4px 12px" }}
            >
              {p.label}
            </button>
          ))}
        </div>

        <div style={{ padding: "12px 20px 20px" }}>
          {loading ? (
            <div className="loading-spinner" style={{ minHeight: 300 }}><div className="spinner" /></div>
          ) : data.length === 0 ? (
            <div className="empty-state" style={{ minHeight: 300 }}>
              <BarChart2 />
              <p>{t("market.no_kline")}</p>
            </div>
          ) : (
            <CandlestickSVG data={data} />
          )}

          {/* OHLCV summary */}
          {latest && !loading && (
            <div style={{ display: "flex", gap: 20, paddingTop: 12, borderTop: "1px solid var(--border)", fontSize: 12, color: "var(--text-secondary)" }}>
              <span>O: {latest.open.toFixed(2)}</span>
              <span>H: <span style={{ color: "var(--accent-green)" }}>{latest.high.toFixed(2)}</span></span>
              <span>L: <span style={{ color: "var(--accent-red)" }}>{latest.low.toFixed(2)}</span></span>
              <span>C: {latest.close.toFixed(2)}</span>
              <span>Vol: {latest.volume.toLocaleString()}</span>
              <span style={{ marginLeft: "auto", color: "var(--text-muted)" }}>{latest.date}</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
