// NVDA stock: price on tiles, change over the chosen range, a price line with prices and times, range keys 1h 12h 1d 1w 1m, and whether the market is open, with a countdown to the next opening or close.
const SYMBOL = "NVDA";
// The exchange is open 6.5 hours a day, so 12h also takes the pre- and after-market hours (pp): the last 12 hours on the clock.
const RANGES = [
  { k: "1h", name: "1 uur", q: "range=1d&interval=1m", win: 3600, at: { hour: "2-digit", minute: "2-digit" } },
  { k: "12h", name: "12 uur", q: "range=5d&interval=5m&includePrePost=true", win: 43200, pp: true, at: { hour: "2-digit", minute: "2-digit" } },
  { k: "1d", name: "1 dag", q: "range=1d&interval=5m", win: 0, prev: true, at: { hour: "2-digit", minute: "2-digit" } },
  { k: "1w", name: "1 week", q: "range=5d&interval=30m", win: 0, at: { weekday: "short", hour: "2-digit", minute: "2-digit" } },
  { k: "1m", name: "1 maand", q: "range=1mo&interval=1d", win: 0, at: { day: "numeric", month: "short" } },
];
// The price itself always comes from this one request, so each range shows the same price.
const QUOTE = { q: "range=1d&interval=1m" };
const rangeOf = k => RANGES.find(r => r.k === k) ?? RANGES[2];
const M = Modifier, { Normal, Medium, SemiBold, Bold } = FontWeight, middle = Alignment.CenterVertically, gap = Arrangement.spacedBy;
// Liquid glass on a deep red-black ground: frosted panes, soft red light behind them.
const K = { ink: Color("#FFFFFF"), soft: Color("#DADADF"), accent: Color("#EB0029"), onAccent: Color("#FFFFFF"), glass: Brush.linearGradient([Color(0x38FFFFFF), Color(0x1FFFFFFF)]), rim: Color(0x66FFFFFF), disc: Color(0x33FFFFFF), line: Color("#FFFFFF") };
const TILE = Brush.verticalGradient([Color(0x59FFFFFF), Color(0x29FFFFFF)]);
const GROUND = Brush.verticalGradient([Color("#2A070E"), Color("#0B0A0C")]);
const fade = (color, alpha) => (typeof color === "string" ? Color(color) : color).copy({ alpha });
const paint = (d, parts) => parts.flat(20).forEach(part => part && part(d));
const oval = (x, y, w, h, color, more) => d => d.drawOval({ color, topLeft: Offset(x, y), size: Size(w, h), ...more });
const blob = (x, y, r, color) => oval(x - r, y - r, r * 2, r * 2, Brush.radialGradient([color, fade(color, 0.7), fade(color, 0.28), fade(color, 0)], { center: Offset(x, y), radius: r }));
const glassBox = (r, m = M) => m.background(K.glass, RoundedCornerShape(r)).border(1.5, K.rim, RoundedCornerShape(r));
const FORMATS = new Map(), formatOf = (locale, options) => { const key = locale + JSON.stringify(options); if (!FORMATS.has(key)) FORMATS.set(key, new Intl.DateTimeFormat(locale, options)); return FORMATS.get(key); };

// The Nasdaq in New York: pre-market 4:00, open 9:30, close 16:00 (13:00 on short days), after-market till 20:00, New York time.
// Closed days of 2026 and 2027; later years go by the clock alone.
const HOLIDAYS = new Set(["2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25",
  "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24"]);
const SHORT_DAYS = new Set(["2026-11-27", "2026-12-24", "2027-11-26"]);
const NY = { timeZone: "America/New_York", hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", weekday: "short" };
const nyAt = t => { const p = {}; formatOf("en-US", NY).formatToParts(new Date(t)).forEach(x => { p[x.type] = x.value; }); return { day: p.year + "-" + p.month + "-" + p.day, wd: p.weekday, m: (+p.hour % 24) * 60 + +p.minute }; };
const phaseAt = t => { const n = nyAt(t); if (n.wd === "Sat" || n.wd === "Sun" || HOLIDAYS.has(n.day)) return "closed";
  return n.m < 240 ? "closed" : n.m < 570 ? "pre" : n.m < (SHORT_DAYS.has(n.day) ? 780 : 960) ? "open" : n.m < 1200 ? "post" : "closed"; };
// Each change falls on a whole half hour: walk them till the test holds.
const HALF = 1800000, nextWhere = (t, test) => { for (let x = Math.floor(t / HALF) * HALF + HALF, i = 0; i < 600; x += HALF, i++) if (test(phaseAt(x))) return x; return t + 86400000; };
const market = t => { const phase = phaseAt(t), open = phase === "open"; return { phase, open, next: nextWhere(t, p => (open ? p !== "open" : p === "open")) }; };
const PHASE = { open: "Beurs open", pre: "Voorbeurs", post: "Nabeurs", closed: "Beurs dicht" }, BRIEF = { open: "open", pre: "voorbeurs", post: "nabeurs", closed: "dicht" };

// SYSTEM
const edge = ctx => (ctx.width < 150 || ctx.height < 130 ? 16 : 20);
const say = (text, size, weight, color, m = M, more) => Text(String(text), m, { fontSize: size, fontWeight: weight, color, letterSpacing: 0, maxLines: 1, overflow: TextOverflow.Ellipsis, ...(more?.maxLines > 1 && size < 20 ? { lineHeight: size * 1.3 } : {}), ...more });
const label = (K, text, icon, m = M) => Row(m, { verticalAlignment: Alignment.CenterVertically, horizontalArrangement: Arrangement.spacedBy(6) }, icon ? Icon(icon, M.size(20), { tint: K.ink }) : null, say(text, 15, FontWeight.Normal, K.soft));
const well = (K, m, ...kids) => Column(glassBox(16, m).padding({ horizontal: 14, vertical: 12 }), ...kids);
const disc = (icon, says, onClick, fill, ink, m = M, size = 40, enabled = true) => FilledIconButton(m.size(size), { onClick, enabled, colors: IconButtonDefaults.filledIconButtonColors({ containerColor: fill, contentColor: ink }) }, Icon(icon, M.size(20), { bold: true, contentDescription: says }));
const pill = (text, onClick, fill, ink, m = M, high = 40, icon, enabled = true) => Button(m.height(high), { onClick, enabled, shape: CircleShape, colors: ButtonDefaults.buttonColors({ containerColor: fill, contentColor: ink }), contentPadding: PaddingValues({ start: icon ? 12 : 14, end: icon ? 16 : 14 }) }, icon ? [Icon(icon, M.size(20), { bold: true }), Spacer(M.width(6))] : null, say(text, 15, FontWeight.SemiBold));
const pair = (K, title, meta, size = 15, m = M) => Column(m, { verticalArrangement: Arrangement.spacedBy(size > 13 ? 6 : 4) }, say(title, size, FontWeight.SemiBold, K.ink, M, { fontFeatureSettings: "tnum" }), meta ? say(meta, size, FontWeight.Normal, K.soft) : null);
const digits = (K, text, size = 34) => CompositionLocalProvider(LocalLayoutDirection.provides(LayoutDirection.Ltr), Row(M.semantics({ contentDescription: String(text) }), { horizontalArrangement: Arrangement.spacedBy(3), verticalAlignment: Alignment.CenterVertically }, [...String(text)].map(c => (/\p{Nd}/u.test(c) ? Box(M.sizeIn({ minWidth: size * 0.74, minHeight: size * 1.4 }).background(TILE, RoundedCornerShape(Math.round(size * 0.3))), { contentAlignment: Alignment.Center }, say(c, size, FontWeight.Bold, K.ink)) : say(c, size, FontWeight.Bold, K.ink)))));
const digitsWide = (text, s) => [...text].reduce((w, c) => w + (/\d/.test(c) ? 0.76 * s : /[.,]/.test(c) ? 0.32 * s : 0.62 * s), 0) + 3 * (text.length - 1);
const digitSize = (text, w, h) => [48, 34, 28, 20, 17, 15].find(s => digitsWide(text, s) <= w * 0.96 && s * 1.4 <= h) ?? 13;

const get = async (host, R) => {
  const res = await fetch("https://" + host + ".finance.yahoo.com/v8/finance/chart/" + SYMBOL + "?" + R.q);
  if (!res.ok) throw new Error("status " + res.status);
  const x = (await res.json())?.chart?.result?.[0];
  if (!(x?.meta?.regularMarketPrice > 0)) throw new Error("no quote");
  return x;
};
const getAny = async R => { try { return await get("query1", R); } catch (e) { return await get("query2", R); } };

widget = {
  initialState: { range: "1d", q: null, failed: 0 },
  refreshMinutes: 15,
  leftOut: { small: ["refresh", "pick"], tall: ["pick"], wide: ["next"], large: ["next"] },
  async load(ctx, keep) {   // keep: a range switch reuses the price of the last 15 minutes, so all ranges show the same price
    const R = rangeOf(ctx.state.range), old = ctx.state.q;
    const x = await getAny(R);
    let price = x.meta.regularMarketPrice, pAt = ctx.now;
    if (keep && old?.price > 0 && ctx.now - (old.pAt ?? old.at) < 15 * 60000) { price = old.price; pAt = old.pAt ?? old.at; }
    else if (R.q !== QUOTE.q) { try { price = (await getAny(QUOTE)).meta.regularMarketPrice; } catch (e) { /* keep the series' own price */ } }
    const ts = x.timestamp || [], cl = x.indicators?.quote?.[0]?.close || [];
    let pts = ts.map((t, i) => [t, cl[i]]).filter(p => typeof p[1] === "number");
    if (R.win && pts.length) { const last = pts[pts.length - 1][0]; pts = pts.filter(p => p[0] >= last - R.win); }
    if (pts.length < 2) throw new Error("no points");
    const step = Math.ceil(pts.length / 120);
    pts = pts.filter((p, i) => i % step === 0 || i === pts.length - 1);
    const closes = pts.map(p => Math.round(p[1] * 100) / 100), times = pts.map(p => p[0]);
    if (!R.pp) closes[closes.length - 1] = Math.round(price * 100) / 100;   // the line ends at the price shown (12h may end in after-market trading)
    const base = R.prev ? (x.meta.chartPreviousClose ?? x.meta.previousClose ?? closes[0]) : closes[0];
    ctx.state.q = { range: R.k, price, base, closes, times, lo: Math.min(...closes), hi: Math.max(...closes), at: ctx.now, pAt };
  },
  // A new picture at each change of the market, so its status and countdown move on with no load.
  timeline(ctx) { const out = []; let t = ctx.now; for (let i = 0; i < 12; i++) { t = nextWhere(t, (p => q => q !== p)(phaseAt(t))); out.push({ at: t + 1000, state: {} }); } return out; },
  actions: {
    async pick(ctx, a) { ctx.state.range = rangeOf(a?.r).k; try { await widget.load(ctx, true); ctx.state.failed = 0; } catch (e) { ctx.state.failed = 1; } },
    async next(ctx) { const i = RANGES.findIndex(r => r.k === ctx.state.range); ctx.state.range = RANGES[(i + 1) % RANGES.length].k; try { await widget.load(ctx, true); ctx.state.failed = 0; } catch (e) { ctx.state.failed = 1; } },
    async refresh(ctx) { try { await widget.load(ctx); ctx.state.failed = 0; } catch (e) { ctx.state.failed = 1; } },
  },
  render(ctx) {
    const E = edge(ctx), W = ctx.width, H = ctx.height, f = ctx.size, small = f === "small", flat = H < 180 && W >= 250, large = f === "large", fs = ctx.fontScale;
    const R = rangeOf(ctx.state.range), all = ctx.state.q, q = all && all.range === R.k ? all : null;
    const money = new Intl.NumberFormat(ctx.locale, { minimumFractionDigits: 2, maximumFractionDigits: 2, useGrouping: false });
    const two = new Intl.NumberFormat(ctx.locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const side = f === "wide" && !flat, keys = !flat && !small && W - 2 * E >= 200;
    // Wide: the head takes 2 parts of the width and the line 3, so the line gets the most room.
    const rowRoom = W - 2 * E - 16, SPLIT = side ? Math.min(0.5, Math.max(0.4, 140 * fs / rowRoom)) : 0.4;
    const headW = side ? Math.round(rowRoom * SPLIT) : flat ? W - 2 * E - 12 - Math.round(96 * fs) : W - 2 * E;
    const chartW = side ? W - 2 * E - 16 - headW : W - 2 * E;

    // The market: open or not, when that changes (in the phone's time), and a countdown to it.
    const mk = market(ctx.now), verb = mk.open ? "sluit" : "opent";
    const dayKey = formatOf("en-CA", { dateStyle: "short", timeZone: ctx.timeZone }), sameDay = dayKey.format(new Date(mk.next)) === dayKey.format(new Date(ctx.now));
    const nextAt = formatOf(ctx.locale, { ...(sameDay ? {} : { weekday: "short" }), hour: "2-digit", minute: "2-digit", timeZone: ctx.timeZone }).format(new Date(mk.next)).replace(/\.(?= )/, "");
    // 2 rows (the status with the clock time, then the countdown), 1 row (the status and the countdown), or none (the status in the label).
    // In tall and large 2 rows only where the line keeps its height.
    const inner = H - 2 * E, statusRows = small ? (inner >= 200 ? 2 : inner >= 160 ? 1 : 0) : side ? (inner >= 170 ? 2 : 1) : inner >= 380 ? 2 : 1;
    const dot = Box(M.size(8).background(mk.open ? K.accent : K.soft, CircleShape));
    const tick = z => Chronometer({ base: mk.next, countDown: true, fontSize: z, fontWeight: SemiBold, color: K.ink, style: TextStyle({ fontFeatureSettings: "tnum" }) });
    const status = room => { const s = room / fs, says = M.semantics({ contentDescription: PHASE[mk.phase] + ", " + verb + " om " + nextAt });
      if (statusRows === 1 && s < 190) return Row(says, { verticalAlignment: middle, horizontalArrangement: gap(4) }, say("nog", 13, Normal, K.soft), tick(13));   // the label names the status
      if (statusRows === 1) { const z = s >= 230 ? 15 : 13, lead = s >= 230 ? verb + " over" : "over";
        return Row(says, { verticalAlignment: middle, horizontalArrangement: gap(6) }, dot, say(PHASE[mk.phase], z, mk.open ? SemiBold : Normal, mk.open ? K.ink : K.soft), say(lead, z, Normal, K.soft), tick(z)); }
      const z = s >= 165 ? 15 : 13, head = PHASE[mk.phase] + " \u00B7 " + verb + " " + nextAt;
      return Column({ verticalArrangement: gap(4) }, Row(says, { verticalAlignment: middle, horizontalArrangement: gap(6) }, dot, say(head.length * 8.4 + 14 <= s ? head : PHASE[mk.phase], 15, mk.open ? SemiBold : Normal, mk.open ? K.ink : K.soft)),
        Row({ verticalAlignment: middle, horizontalArrangement: gap(4) }, say(s >= 165 ? verb + " over" : "over", z, Normal, K.soft), tick(z))); };
    const statusH = [0, 22, 46][statusRows];
    // With no status row, the label says it: "NVDA · dicht", or the status alone where that does not fit.
    const tagged = room => { const t = "NVDA \u00B7 " + BRIEF[mk.phase], b = BRIEF[mk.phase]; return t.length * 8.4 * fs <= room ? t : PHASE[mk.phase].length * 8.4 * fs <= room ? PHASE[mk.phase] : b[0].toUpperCase() + b.slice(1); };
    const taggedRow = (room, withRefresh) => Row(M.fillMaxWidth(), { verticalAlignment: middle }, say(tagged(room - (withRefresh ? 40 : 0)), 15, Normal, K.soft, M.weight(1), { autoSize: TextAutoSize.StepBased({ minFontSize: 11, maxFontSize: 15 }) }), withRefresh ? refresh : null);

    const priceText = all ? money.format(all.price) : "";
    const ds = digitSize(priceText, headW, small ? H - 2 * E - 96 - statusH - 6 : flat ? H - 72 : side ? H - 2 * E - 108 - statusH - 6 : large ? 56 : 48);
    const failedNow = ctx.loadError || ctx.state.failed;
    const note = side ? say(failedNow ? "Geen koers" : "Laden", 17, Bold, K.ink) : say(failedNow ? "Geen koers nu" : "Koers laden", 20, Bold, K.ink, M, { maxLines: 2 });
    const hero = all ? digits(K, priceText, ds) : note;
    const diff = q ? q.price - q.base : 0, pct = q && q.base > 0 ? diff / q.base * 100 : 0, dir = Math.sign(+pct.toFixed(2)) + 1;
    const pctText = Math.abs(pct).toFixed(2) + "%", diffText = ["\u2212", "", "+"][dir] + two.format(Math.abs(diff));
    const roomy = headW >= 200;
    const change = q ? Row(M.semantics({ contentDescription: ["Omlaag", "Gelijk", "Omhoog"][dir] + " " + pctText + " in " + R.name }), { horizontalArrangement: gap(4), verticalAlignment: middle },
      say(pctText, 15, Bold, K.ink, M, { fontFeatureSettings: "tnum" }),
      headW >= 150 ? say(diffText, 15, Normal, K.soft, M, { fontFeatureSettings: "tnum" }) : null,
      roomy ? say(R.name, 15, Normal, K.soft) : null,
      Icon(["arrowDown", "minus", "arrowUp"][dir], M.size(20), { tint: K.accent, bold: true }))
      : say(failedNow ? "Geen grafiek" : R.name, 15, Normal, K.soft);
    // The line with small prices at the side and dates or times along the bottom, in the phone's own time zone.
    const when = formatOf(ctx.locale, { ...R.at, timeZone: ctx.timeZone });
    const axes = !small && chartW >= 140;
    const points = q ? (q.times?.length === q.closes.length && axes ? q.closes.map((y, i) => ({ x: when.format(new Date(q.times[i] * 1000)), y })) : q.closes) : [];
    const curve = m => Box(glassBox(16, m).padding(8), { contentAlignment: Alignment.Center }, q ? Chart(M.fillMaxSize(), { type: "line", data: points, color: K.line, lineWidth: 2.5, xAxis: axes, yAxis: axes, axisColor: K.soft, smooth: false, fill: { from: 0.3, to: 0 }, mark: { at: -1, dot: 8 }, ...(R.prev ? { goal: q.base } : {}) })
      : say(failedNow ? "Geen grafiek" : R.name + " laden", 15, SemiBold, K.ink));
    const refresh = disc("arrowClockwise", "Vernieuwen", action("refresh"), K.disc, K.ink, M, 36);
    const labelRoom = (side ? headW - 40 : W - 2 * E - (small ? 0 : 40)) / fs;
    const top = (withRefresh) => Row(M.fillMaxWidth(), { verticalAlignment: middle }, label(K, labelRoom >= 230 ? "NVIDIA \u00B7 NVDA \u00B7 USD" : labelRoom >= 140 ? "NVDA \u00B7 USD" : "NVDA", labelRoom >= 110 ? "chartLine" : null, M.weight(1)), withRefresh ? refresh : null);
    const key = r => { const on = r.k === R.k; return Box((on ? M.weight(1).height(36).clip(RoundedCornerShape(12)).background(K.accent).border(1.5, K.rim, RoundedCornerShape(12)) : glassBox(12, M.weight(1).height(36).clip(RoundedCornerShape(12)))).clickable(action("pick", { r: r.k })).semantics({ contentDescription: r.name + (on ? ", gekozen" : "") }), { contentAlignment: Alignment.Center }, say(r.k, 15, SemiBold, on ? K.onAccent : K.ink)); };
    const keyRow = Row(M.fillMaxWidth(), { horizontalArrangement: gap(6) }, RANGES.map(key));
    const cycleRoom = flat ? 96 * fs : W - 2 * E, longName = R.name.length * 8.6 * fs + 56 <= cycleRoom;
    const cycle = m => pill(longName ? R.name : R.k, action("next"), K.accent, K.onAccent, m, 40, longName ? "caretRight" : null);
    const light = Canvas(M.matchParentSize(), d => paint(d, [blob(W * 0.92, H * 0.88, Math.max(W, H) * 0.6, Color("#B8001E")), blob(W * 0.08, H * 0.1, Math.min(W, H) * 0.5, Color("#5C0716"))]));
    const root = x => MaterialTheme({ colorScheme: { primary: K.accent, onPrimary: K.onAccent } }, Surface({ color: GROUND, contentColor: K.ink }, Box(M.fillMaxSize(), light, x)));

    if (flat) return root(Row(M.fillMaxSize().padding({ horizontal: E, vertical: H < 130 ? 8 : 12 }), { horizontalArrangement: gap(12), verticalAlignment: middle },
      Column(M.weight(1), { verticalArrangement: gap(4) }, label(K, tagged(headW)), hero, change),
      cycle(M.widthIn({ min: 96 }))));
    // Wide: the head with Refresh in its top row, the line beside it at the full height.
    if (side) return root(Column(M.fillMaxSize().padding(E),
      Row(M.weight(1).fillMaxWidth(), { horizontalArrangement: gap(16) },
        Column(M.weight(SPLIT).fillMaxHeight(), { verticalArrangement: gap(6) },
          statusRows === 1 && headW / fs < 190 ? taggedRow(headW, true) : top(true), hero, change, status(headW)),
        curve(M.weight(1 - SPLIT).fillMaxHeight())),
      Spacer(M.height(12)), keyRow));
    const stats = q && large && H >= 380 ? well(K, M.fillMaxWidth().padding({ bottom: 12 }), Row(M.fillMaxWidth(), { horizontalArrangement: gap(12) },
      pair(K, money.format(q.lo), "Laag", 15, M.weight(1)), pair(K, money.format(q.hi), "Hoog", 15, M.weight(1)),
      W - 2 * E >= 300 ? pair(K, money.format(q.base), R.prev ? "Vorig slot" : "Begin", 15, M.weight(1)) : null)) : null;
    return root(Column(M.fillMaxSize().padding(E), statusRows === 2 || (statusRows === 1 && (W - 2 * E) / fs >= 190) ? top(!small) : taggedRow(W - 2 * E, !small), Spacer(M.height(small ? 4 : 8)), hero, Spacer(M.height(6)), change,
      statusRows ? Spacer(M.height(6)) : null, statusRows ? status(W - 2 * E) : null,
      small ? Spacer(M.weight(1)) : curve(M.weight(1).fillMaxWidth().padding({ vertical: 12 })),
      stats, keys ? keyRow : cycle(M.fillMaxWidth())));
  },
};
