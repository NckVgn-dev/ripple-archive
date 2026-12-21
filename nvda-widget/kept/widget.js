// NVDA stock: price on tiles, change over the chosen range, a price line, range keys 1h 12h 1d 1w 1m.
const SYMBOL = "NVDA";
const RANGES = [
  { k: "1h", name: "1 uur", q: "range=1d&interval=1m", win: 3600 },
  { k: "12h", name: "12 uur", q: "range=5d&interval=5m", win: 43200 },
  { k: "1d", name: "1 dag", q: "range=1d&interval=5m", win: 0, prev: true },
  { k: "1w", name: "1 week", q: "range=5d&interval=30m", win: 0 },
  { k: "1m", name: "1 maand", q: "range=1mo&interval=1d", win: 0 },
];
const rangeOf = k => RANGES.find(r => r.k === k) ?? RANGES[2];
const M = Modifier, { Normal, Medium, SemiBold, Bold } = FontWeight, middle = Alignment.CenterVertically, gap = Arrangement.spacedBy;
const K = { ground: ColorProvider("#A5DDFE", "#012A3E"), ink: ColorProvider("#012333", "#E5F4FE"), soft: ColorProvider("#204E66", "#A5C0CF"), box: ColorProvider("#7DCFFE", "#003A54"), line: ColorProvider("#5E8DA7", "#587787"), accent: ColorProvider("#024E6E", "#85D2FE"), onAccent: ColorProvider("#FFFFFF", "#012A3E"), track: ColorProvider("#83B6D3", "#3A5D6E"), paper: ColorProvider("#FFFFFF", "#EDEDED"), onMate: ColorProvider("#012333", "#012A3E") };
// SYSTEM
const edge = ctx => (ctx.width < 150 || ctx.height < 130 ? 16 : 20);
const say = (text, size, weight, color, m = M, more) => Text(String(text), m, { fontSize: size, fontWeight: weight, color, letterSpacing: 0, maxLines: 1, overflow: TextOverflow.Ellipsis, ...(more?.maxLines > 1 && size < 20 ? { lineHeight: size * 1.3 } : {}), ...more });
const label = (K, text, icon, m = M) => Row(m, { verticalAlignment: Alignment.CenterVertically, horizontalArrangement: Arrangement.spacedBy(6) }, icon ? Icon(icon, M.size(20), { tint: K.ink }) : null, say(text, 15, FontWeight.Normal, K.soft));
const well = (K, m, ...kids) => Column(m.background(K.box, RoundedCornerShape(16)).padding({ horizontal: 14, vertical: 12 }), ...kids);
const disc = (icon, says, onClick, fill, ink, m = M, size = 40, enabled = true) => FilledIconButton(m.size(size), { onClick, enabled, colors: IconButtonDefaults.filledIconButtonColors({ containerColor: fill, contentColor: ink }) }, Icon(icon, M.size(20), { bold: true, contentDescription: says }));
const pill = (text, onClick, fill, ink, m = M, high = 40, icon, enabled = true) => Button(m.height(high), { onClick, enabled, shape: CircleShape, colors: ButtonDefaults.buttonColors({ containerColor: fill, contentColor: ink }), contentPadding: PaddingValues({ start: icon ? 12 : 14, end: icon ? 16 : 14 }) }, icon ? [Icon(icon, M.size(20), { bold: true }), Spacer(M.width(6))] : null, say(text, 15, FontWeight.SemiBold));
const pair = (K, title, meta, size = 15, m = M) => Column(m, { verticalArrangement: Arrangement.spacedBy(size > 13 ? 6 : 4) }, say(title, size, FontWeight.SemiBold, K.ink, M, { fontFeatureSettings: "tnum" }), meta ? say(meta, size, FontWeight.Normal, K.soft) : null);
const digits = (K, text, size = 34) => CompositionLocalProvider(LocalLayoutDirection.provides(LayoutDirection.Ltr), Row(M.semantics({ contentDescription: String(text) }), { horizontalArrangement: Arrangement.spacedBy(3), verticalAlignment: Alignment.CenterVertically }, [...String(text)].map(c => (/\p{Nd}/u.test(c) ? Box(M.sizeIn({ minWidth: size * 0.74, minHeight: size * 1.4 }).background(K.paper, RoundedCornerShape(8)), { contentAlignment: Alignment.Center }, say(c, size, FontWeight.Bold, K.onMate)) : say(c, size, FontWeight.Bold, K.ink)))));
const digitsWide = (text, s) => [...text].reduce((w, c) => w + (/\d/.test(c) ? 0.76 * s : /[.,]/.test(c) ? 0.32 * s : 0.62 * s), 0) + 3 * (text.length - 1);
const digitSize = (text, w, h) => [48, 34, 28, 20, 17, 15].find(s => digitsWide(text, s) <= w * 0.96 && s * 1.4 <= h) ?? 13;

const get = async (host, R) => {
  const res = await fetch("https://" + host + ".finance.yahoo.com/v8/finance/chart/" + SYMBOL + "?" + R.q);
  if (!res.ok) throw new Error("status " + res.status);
  const x = (await res.json())?.chart?.result?.[0];
  if (!(x?.meta?.regularMarketPrice > 0)) throw new Error("no quote");
  return x;
};

widget = {
  initialState: { range: "1d", q: null, failed: 0 },
  refreshMinutes: 15,
  leftOut: { small: ["refresh", "pick"], tall: ["pick"], wide: ["next"], large: ["next"] },
  async load(ctx) {
    const R = rangeOf(ctx.state.range);
    let x;
    try { x = await get("query1", R); } catch (e) { x = await get("query2", R); }
    const ts = x.timestamp || [], cl = x.indicators?.quote?.[0]?.close || [];
    let pts = ts.map((t, i) => [t, cl[i]]).filter(p => typeof p[1] === "number");
    if (R.win && pts.length) { const last = pts[pts.length - 1][0]; pts = pts.filter(p => p[0] >= last - R.win); }
    if (pts.length < 2) throw new Error("no points");
    const step = Math.ceil(pts.length / 120);
    pts = pts.filter((p, i) => i % step === 0 || i === pts.length - 1);
    const closes = pts.map(p => Math.round(p[1] * 100) / 100), price = x.meta.regularMarketPrice;
    const base = R.prev ? (x.meta.chartPreviousClose ?? x.meta.previousClose ?? closes[0]) : closes[0];
    ctx.state.q = { range: R.k, price, base, closes, lo: Math.min(...closes, price), hi: Math.max(...closes, price), at: ctx.now };
  },
  actions: {
    async pick(ctx, a) { ctx.state.range = rangeOf(a?.r).k; try { await widget.load(ctx); ctx.state.failed = 0; } catch (e) { ctx.state.failed = 1; } },
    async next(ctx) { const i = RANGES.findIndex(r => r.k === ctx.state.range); ctx.state.range = RANGES[(i + 1) % RANGES.length].k; try { await widget.load(ctx); ctx.state.failed = 0; } catch (e) { ctx.state.failed = 1; } },
    async refresh(ctx) { try { await widget.load(ctx); ctx.state.failed = 0; } catch (e) { ctx.state.failed = 1; } },
  },
  render(ctx) {
    const E = edge(ctx), W = ctx.width, H = ctx.height, f = ctx.size, small = f === "small", flat = H < 180 && W >= 250, large = f === "large";
    const R = rangeOf(ctx.state.range), all = ctx.state.q, q = all && all.range === R.k ? all : null;
    const money = new Intl.NumberFormat(ctx.locale, { minimumFractionDigits: 2, maximumFractionDigits: 2, useGrouping: false });
    const two = new Intl.NumberFormat(ctx.locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const side = f === "wide" && !flat, keys = !flat && !small && W - 2 * E >= 200;
    const headW = side ? Math.round((W - 2 * E - 16) / 2) : flat ? W - 2 * E - 12 - Math.round(96 * ctx.fontScale) : W - 2 * E;
    const priceText = all ? money.format(all.price) : "";
    const ds = digitSize(priceText, headW, small ? H - 2 * E - 96 : flat ? H - 72 : side ? H - 2 * E - 108 : large ? 56 : 48);
    const failedNow = ctx.loadError || ctx.state.failed;
    const note = say(failedNow ? "Geen koers nu" : "Koers laden", 20, Bold, K.ink, M, { maxLines: 2 });
    const hero = all ? digits(K, priceText, ds) : note;
    const diff = q ? q.price - q.base : 0, pct = q && q.base > 0 ? diff / q.base * 100 : 0, dir = Math.sign(+pct.toFixed(2)) + 1;
    const pctText = Math.abs(pct).toFixed(2) + "%", diffText = ["\u2212", "", "+"][dir] + two.format(Math.abs(diff));
    const roomy = headW >= 200;
    const change = q ? Row(M.semantics({ contentDescription: ["Omlaag", "Gelijk", "Omhoog"][dir] + " " + pctText + " in " + R.name }), { horizontalArrangement: gap(4), verticalAlignment: middle },
      say(pctText, 15, SemiBold, K.accent, M, { fontFeatureSettings: "tnum" }),
      headW >= 150 ? say(diffText, 15, Normal, K.soft, M, { fontFeatureSettings: "tnum" }) : null,
      roomy ? say(R.name, 15, Normal, K.soft) : null,
      Icon(["arrowDown", "minus", "arrowUp"][dir], M.size(20), { tint: K.accent, bold: true }))
      : say(failedNow ? "Probeer opnieuw" : R.name, 15, Normal, K.soft);
    const curve = m => q ? Chart(m, { type: "line", data: q.closes, color: K.accent, lineWidth: 2.5, xAxis: false, yAxis: false, smooth: false, fill: { from: 0.25, to: 0 }, mark: { at: -1, dot: 8 }, ...(R.prev ? { goal: q.base } : {}) })
      : Box(m, { contentAlignment: Alignment.Center }, say(failedNow ? "Geen grafiek" : R.name + " laden", 15, Normal, K.soft));
    const refresh = disc("arrowClockwise", "Vernieuwen", action("refresh"), K.track, K.ink, M, 36);
    const labelRoom = (side ? headW : W - 2 * E - (small ? 0 : 40)) / ctx.fontScale;
    const top = (withRefresh) => Row(M.fillMaxWidth(), { verticalAlignment: middle }, label(K, labelRoom >= 230 ? "NVIDIA \u00B7 NVDA \u00B7 USD" : labelRoom >= 140 ? "NVDA \u00B7 USD" : "NVDA", labelRoom >= 110 ? "chartLine" : null, M.weight(1)), withRefresh ? refresh : null);
    const key = r => { const on = r.k === R.k; return Box(M.weight(1).height(36).clip(RoundedCornerShape(12)).background(on ? K.accent : K.box).clickable(action("pick", { r: r.k })).semantics({ contentDescription: r.name + (on ? ", gekozen" : "") }), { contentAlignment: Alignment.Center }, say(r.k, 15, SemiBold, on ? K.onAccent : K.ink)); };
    const keyRow = Row(M.fillMaxWidth(), { horizontalArrangement: gap(6) }, RANGES.map(key));
    const cycleRoom = flat ? 96 * ctx.fontScale : W - 2 * E, longName = R.name.length * 8.6 * ctx.fontScale + 56 <= cycleRoom;
    const cycle = m => pill(longName ? R.name : R.k, action("next"), K.accent, K.onAccent, m, 40, longName ? "caretRight" : null);
    const root = x => MaterialTheme({ colorScheme: { primary: K.accent, onPrimary: K.onAccent } }, Surface({ color: K.ground, contentColor: K.ink }, x));

    if (flat) return root(Row(M.fillMaxSize().padding({ horizontal: E, vertical: H < 130 ? 8 : 12 }), { horizontalArrangement: gap(12), verticalAlignment: middle },
      Column(M.weight(1), { verticalArrangement: gap(4) }, label(K, "NVDA"), hero, change),
      cycle(M.widthIn({ min: 96 }))));
    if (side) return root(Column(M.fillMaxSize().padding(E),
      Row(M.weight(1).fillMaxWidth(), { horizontalArrangement: gap(16) },
        Column(M.weight(1).fillMaxHeight(), { verticalArrangement: gap(6) }, top(false), hero, change),
        Column(M.weight(1).fillMaxHeight(), Row(M.fillMaxWidth(), { horizontalArrangement: Arrangement.End }, refresh), curve(M.weight(1).fillMaxWidth().padding({ top: 4 })))),
      Spacer(M.height(12)), keyRow));
    const stats = q && large && H >= 380 ? well(K, M.fillMaxWidth().padding({ bottom: 12 }), Row(M.fillMaxWidth(), { horizontalArrangement: gap(12) },
      pair(K, money.format(q.lo), "Laag", 15, M.weight(1)), pair(K, money.format(q.hi), "Hoog", 15, M.weight(1)),
      W - 2 * E >= 300 ? pair(K, money.format(q.base), R.prev ? "Vorig slot" : "Begin", 15, M.weight(1)) : null)) : null;
    return root(Column(M.fillMaxSize().padding(E), top(!small), Spacer(M.height(small ? 4 : 8)), hero, Spacer(M.height(6)), change,
      small ? Spacer(M.weight(1)) : curve(M.weight(1).fillMaxWidth().padding({ vertical: 12 })),
      stats, keys ? keyRow : cycle(M.fillMaxWidth())));
  },
};
