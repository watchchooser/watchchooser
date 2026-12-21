import { json } from "../../../lib/server.js";
// Daily page checks (verify_daily.py): GET ?days=30 -> { days: [{day, checked, mismatched, cost}], rows: [mismatches] }
export async function onRequestGet({ request, env }) {
  const days = Math.min(30, Math.max(1, parseInt(new URL(request.url).searchParams.get("days") || "30", 10) || 30));
  const [d, r] = await Promise.all([
    env.DB.prepare(`SELECT day, SUM(checked) checked, SUM(CASE WHEN mismatches != '{}' THEN 1 ELSE 0 END) mismatched, ROUND(SUM(cost_usd), 4) cost
                    FROM verify_results WHERE day >= date('now', ?) GROUP BY day ORDER BY day DESC`).bind(`-${days} day`).all(),
    env.DB.prepare(`SELECT day, pick, watch_id, brand, name, url, mismatches FROM verify_results
                    WHERE mismatches != '{}' AND day >= date('now', ?) ORDER BY day DESC, id DESC LIMIT 300`).bind(`-${days} day`).all()]);
  return json({ days: d.results, rows: r.results.map(x => { let m = {}; try { m = JSON.parse(x.mismatches) } catch (e) {} return { ...x, mismatches: m } }) });
}
