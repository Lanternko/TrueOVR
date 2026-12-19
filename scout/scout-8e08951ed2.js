"use strict";
const $ = (id) => document.getElementById(id),
  S = (id) => d3.select("#" + id),
  C = ["#3ddc97", "#f2c230", "#adbac9"],
  fmt = (n) => n.toFixed(1),
  signed = (n) => (Math.abs(n) < 0.05 ? "0.0" : d3.format("+.1f")(n)),
  money = (n) => "$" + (n / 1e6).toFixed(2) + "M",
  delta = (n) => (n < 0 ? "−" : "+") + money(Math.abs(n)),
  date = (s) => new Date(s + "T00:00:00Z"),
  pretty = (s) => d3.utcFormat("%b %d")(date(s));
const dims = {
    outside: "Shooting",
    inside: "Finishing",
    play: "Playmaking",
    perim: "Perimeter D",
    rim: "Rim defense",
    reb: "Rebounding",
  },
  keys = Object.keys(dims),
  descriptions = [
    "Threes, midrange and free throws",
    "Inside scoring and drawing fouls",
    "Passing and ball security",
    "On-ball defense and pressure",
    "Help defense and rim protection",
    "Share of available rebounds",
  ];
const everyone = Object.values(teams).flatMap((t) => t.players),
  data = everyone.filter((p) => p.scores),
  player = new Map(everyone.map((p) => [p.id, p]));
for (const p of data)
  p.pr = p.scores.map(
    (v, i) =>
      100 *
      d3.mean(data, (q) => (q.scores[i] < v ? 1 : q.scores[i] === v ? 0.5 : 0)),
  );
const gamesFor = (k) =>
    matches.filter((m) => [m.home, m.away].includes(k)).reverse(),
  option = (v, t, selected = false) => new Option(t, v, false, selected),
  face = (p) => '<img class="face" alt="" decoding="async" loading="lazy" width="156" height="114" src="' + images[p.id] + '" srcset="' + images[p.id] + ' 156w, ' + fullSize[p.id] + ' 650w" sizes="auto, 78px">',
  logo = (k) => '<img alt="" src="' + images[k] + '">',
  person = (p) =>
    '<div class="person">' +
    face(p) +
    "<span>" +
    p.name +
    "<small>" +
    p.team +
    " · " +
    p.pos +
    "</small></span></div>";
let page = "team",
  team = "DAL",
  game,
  focus,
  skill = "outside",
  A,
  B,
  own,
  box,
  pool = [],
  shown = [],
  includeOwn = false,
  sort = "fit",
  direction = -1,
  tour = -1;
const fit = (p) => p.offR + ((p.defR - p.offR) * +$("mix").value) / 100,
  horizontal = (p) =>
    $("xaxis").value === "salary" ? p.sal / 1e6 : p[$("xaxis").value],
  metric = (p) => {
    const key = $("axis").value;
    return key === "fit"
      ? fit(p)
      : key === "shooting"
        ? p.scores[0]
        : key === "creation"
          ? p.scores[2]
          : p[key];
  },
  pair = () => [A, B].filter(Boolean);
function tip(e, t) {
  let el = $("tip");
  el.innerHTML = t;
  el.hidden = false;
  el.style.left =
    Math.max(5, Math.min(innerWidth - el.offsetWidth - 9, e.clientX + 14)) +
    "px";
  el.style.top =
    Math.max(5, Math.min(innerHeight - el.offsetHeight - 9, e.clientY + 14)) +
    "px";
}
function hide() {
  $("tip").hidden = true;
  document.querySelectorAll(".hot").forEach((n) => n.classList.remove("hot"));
}
function hint(sel, fn) {
  return sel
    .on("pointermove", function (e, d) {
      tip(e, fn(d, e));
    })
    .on("pointerleave", hide);
}
function modal(title, body) {
  hide();
  $("dialogTitle").textContent = title;
  $("content").innerHTML = body;
  if (!$("modal").open) $("modal").showModal();
  $("modal").scrollTop = 0;
}
function axes(svg, x, y, w, h, label, xf, n = 5) {
  svg
    .append("g")
    .attr("transform", "translate(0," + h + ")")
    .call(
      d3
        .axisBottom(x)
        .ticks(n)
        .tickFormat(xf)
        .tickPadding(9)
        .tickSize(-h + 23),
    );
  svg
    .append("g")
    .attr("transform", "translate(43,0)")
    .call(
      d3
        .axisLeft(y)
        .ticks(5)
        .tickPadding(8)
        .tickSize(43 - w),
    );
  txt(svg, 6, 13, label);
}
function txt(s, x, y, label, anchor = "start", color) {
  return s
    .append("text")
    .attr("x", x)
    .attr("y", y)
    .attr("text-anchor", anchor)
    .style("fill", color || null)
    .text(label);
}
function chart(id, height) {
  let svg = S(id),
    w = Math.max(244, Math.floor($(id).getBoundingClientRect().width));
  svg.selectAll("*").remove();
  svg.attr("viewBox", [0, 0, w, height].join(" "));
  return [svg, w];
}
function line(s, x, y, x2, y2, c, dash) {
  return s
    .append("line")
    .attr("x1", x)
    .attr("y1", y)
    .attr("x2", x2)
    .attr("y2", y2)
    .attr("stroke", c)
    .attr("stroke-dasharray", dash || null);
}
function chips(ps) {
  return (
    '<div class="chips">' +
    ps
      .map(
        (p, i) =>
          '<span><i class="' +
          (i ? "secondary" : "") +
          '"></i>' +
          p.name +
          "</span>",
      )
      .join("") +
    "</div>"
  );
}
function historyChart(ps, id, note, compact = false) {
  const [s, w] = chart(id, compact ? 140 : 215),
    h = compact ? 110 : 182,
    pts = ps.flatMap((p) => p.hist || []),
    x = d3.scaleUtc().range([43, w - 24]),
    y = d3.scaleLinear().range([h, 23]);
  $(note).textContent = "";
  if (!pts.length) {
    txt(s, 10, 55, "No game history available");
    return;
  }
  let domain = d3.extent(pts, (d) => date(d[0]));
  if (+domain[0] === +domain[1])
    domain = [d3.utcDay.offset(domain[0], -1), d3.utcDay.offset(domain[1], 1)];
  x.domain(domain);
  y.domain([d3.min(pts, (d) => d[1]) - 1, d3.max(pts, (d) => d[1]) + 1]).nice();
  axes(
    s,
    x,
    y,
    w - 24,
    h,
    "OVR",
    d3.utcFormat("%b %d"),
    Math.max(2, Math.floor(w / 110)),
  );
  ps.forEach((p, j) => {
    if (!p.hist?.length) return;
    s.append("path")
      .attr(
        "d",
        d3
          .line()
          .x((d) => x(date(d[0])))
          .y((d) => y(d[1]))(p.hist),
      )
      .attr("fill", "none")
      .attr("stroke", C[j])
      .attr("stroke-width", 2)
      .attr("stroke-dasharray", j ? "5 3" : null);
    s.append("g")
      .selectAll("circle")
      .data(p.hist)
      .join("circle")
      .attr("cx", (d) => x(date(d[0])))
      .attr("cy", (d) => y(d[1]))
      .attr("r", (d) => (compact && d[0] === game.day ? 5 : 3))
      .attr("fill", C[j])
      .attr("data-day", (d) => d[0])
      .attr("class", (d) =>
        compact && d[0] === game.day ? "selectedDay" : "",
      );
  });
  let missing = ps.filter((p) => !p.hist?.length).map((p) => p.name);
  $(note).textContent = missing.length
    ? "No history for " + missing.join(", ")
    : compact
      ? "Select a point to open that game."
      : "Each point is a recorded OVR. Hover to compare the same date. Fit weights do not change OVR.";
  const guide = line(s, 0, 20, 0, h, "#b5bfca", "4 3").attr("opacity", 0);
  function nearest(e) {
    let a = d3.pointer(e, s.node())[0];
    return d3.least(pts, (d) => Math.abs(a - x(date(d[0]))))[0];
  }
  s.append("rect")
    .attr("x", 37)
    .attr("width", w - 40)
    .attr("height", h + 5)
    .attr("fill", "transparent")
    .style("cursor", compact ? "pointer" : "crosshair")
    .on("pointermove", (e) => {
      let day = nearest(e),
        cx = x(date(day));
      guide.attr("x1", cx).attr("x2", cx).attr("opacity", 1);
      if (compact)
        for (let el of $("gamebar").children)
          el.classList.toggle(
            "hot",
            matches.find((m) => m.id === el.dataset.game)?.day === day,
          );
      let msg = ps
        .map((p) => {
          let value = p.hist?.find((d) => d[0] === day),
            m = matches.find(
              (m) =>
                m.day === day &&
                m.box &&
                ["home", "away"].some((k) =>
                  m.box[k].some((r) => String(r.pid) === p.id),
                ),
            ),
            r =
              m &&
              [...m.box.home, ...m.box.away].find(
                (r) => String(r.pid) === p.id,
              );
          return (
            p.name +
            " · " +
            (value ? fmt(value[1]) + " OVR" : "No rating") +
            (r
              ? "<br>" + r.pts + " PTS · " + r.reb + " REB · " + r.ast + " AST"
              : "")
          );
        })
        .join("<br>");
      tip(e, "<b>" + pretty(day) + "</b>" + msg);
    })
    .on("pointerleave", () => {
      guide.attr("opacity", 0);
      hide();
    })
    .on("click", (e) => {
      if (compact) {
        let d = nearest(e),
          m = gamesFor(team).find((m) => m.day === d);
        if (m) {
          game = m;
          renderTeam();
          $("score").scrollIntoView({ block: "center" });
        } else tip(e, "No game for this team on " + pretty(d));
      }
    });
}

function gameRows(id) {
  return matches
    .flatMap((m) =>
      ["away", "home"].flatMap((side) => {
        const r = m.box[side].find((r) => String(r.pid) === String(id));
        return r
          ? [{ m, r, club: m[side], opp: m[side === "home" ? "away" : "home"] }]
          : [];
      }),
    )
    .reverse();
}
function playerCard(id, fromBox = false, context = game) {
  const p = player.get(String(id)),
    rows = gameRows(id),
    name = p?.name || rows[0]?.r.n;
  if (!name) return;
  const club = p?.team || rows[0].club;
  const leader = rows.find((entry) => entry.m === context);
  const metrics = p
    ? keys.map((k, i) => [dims[k], p.scores?.[i] ?? p.attrs[k]])
    : [];
  modal(
    name,
    (fromBox ? '<button class="link" id="backBox">← Box score</button>' : "") +
      '<div class="profile">' +
      (p ? face(p) : "") +
      '<div><button class="link" data-club="' +
      club +
      '">' +
      teams[club].name +
      " ↗</button><p>" +
      (p
        ? p.pos +
          " · Age " +
          Math.floor(p.age) +
          " · " +
          (p.salEst ? "Salary unavailable" : money(p.sal))
        : "Game log only") +
      "</p></div>" +
      (p
        ? '<div class="badge"><span class="big mint">' +
          fmt(p.ovr) +
          "</span><small>OVR</small></div>"
        : "") +
      "</div>" +
      (p && !p.salEst
        ? tradeButton(p)
        : '<p class="sub">Trade unavailable · no verified salary</p>') +
      (p?.scores
        ? ' <button id="compareFromCard">Compare with…</button>'
        : "") +
      (p?.prior && p.g
        ? `<div id="seasons"><div><small>2025–26 · ${p.prior[1]} games</small><strong>${fmt(p.prior[0])}</strong> OVR</div><div><small>2026–27 · ${p.g} games</small><strong>${fmt(p.ovr)}</strong> OVR</div><div><small>Change</small><strong class="${p.ovr >= p.prior[0] ? "mint" : "gold"}">${signed(p.ovr - p.prior[0])}</strong></div></div>`
        : "") +
      (leader
        ? '<div class="gameContext"><b>' +
          pretty(context.day) +
          " · " +
          leader.club +
          " vs " +
          leader.opp +
          "</b><span>" +
          leader.r.pts +
          " PTS &nbsp; " +
          leader.r.reb +
          " REB &nbsp; " +
          leader.r.ast +
          " AST &nbsp; " +
          leader.r.tov +
          ' TO</span><button class="link" data-log="' +
          context.id +
          '" data-club="' +
          leader.club +
          '">View matchup ↗</button></div>'
        : "") +
      (rows.length
        ? '<div class="row cardNumbers">' +
          ["pts", "reb", "ast", "min"]
            .map(
              (k) =>
                "<div><small>" +
                k +
                " / game</small><h2>" +
                fmt(d3.mean(rows, (d) => d.r[k])) +
                "</h2></div>",
            )
            .join("") +
          "</div>"
        : "") +
      (p
        ? '<div class="row"><h3>Skill ratings</h3><small>Model scale · 0–120</small></div><div id="cardSkills"></div>'
        : "<p>No skill ratings in this roster snapshot.</p>") +
      '<div class="row"><h3>Game log · ' +
      rows.length +
      '</h3><small>Select a date for the matchup</small></div><div class="logs"><table class="boxTable"><thead><tr><th>Game</th><th>MIN</th><th>PTS</th><th>REB</th><th>AST</th><th>FG</th><th>3PT</th><th>TO</th><th>+/−</th></tr></thead><tbody>' +
      rows
        .map(
          ({ m, r, club, opp }) =>
            '<tr class="' +
            (m === leader?.m ? "picked" : "") +
            '"><td><button class="link" data-log="' +
            m.id +
            '" data-club="' +
            club +
            '">' +
            pretty(m.day) +
            " · " +
            opp +
            "</button></td>" +
            ["min", "pts", "reb", "ast", "fg", "tp", "tov", "pm"]
              .map((k) => "<td>" + r[k] + "</td>")
              .join("") +
            "</tr>",
        )
        .join("") +
      "</tbody></table></div>" +
      (rows.length ? "" : "<p>No recorded appearances.</p>"),
  );
  if (p)
    S("cardSkills")
      .selectAll("div")
      .data(metrics)
      .join("div")
      .html(
        ([k, v]) =>
          "<span>" +
          k +
          '</span><span class="track"><em style="width:' +
          v / 1.2 +
          '%"></em></span><b>' +
          fmt(v) +
          "</b>",
      );
  if (fromBox) $("backBox").onclick = boxScore;
  if (p?.scores)
    $("compareFromCard").onclick = () => {
      guide(-1);
      $("modal").close();
      filters(false);
      includeOwn = true;
      A = p;
      B = null;
      manualPair = true;
      go("scout");
      picker("two");
    };
}
function linkMatch() {
  const el = $("score").querySelector(".match");
  for (const [n, k] of [
    [el.firstElementChild, team],
    [el.lastElementChild, game[otherOf(game)]],
  ]) {
    const link = document.createElement("button");
    link.className = "badgeLink";
    link.dataset.club = k;
    link.title = "View " + teams[k].name;
    link.setAttribute("aria-label", link.title);
    n.replaceWith(link);
    link.append(n);
  }
  for (const b of el.querySelectorAll("b")) {
    let k = b.textContent;
    b.innerHTML =
      '<button class="textClub" data-club="' + k + '">' + k + "</button>";
  }
}
function leaders(m) {
  if (!m.box) return "";
  return (
    '<div class="leaders"><small>Scoring leaders</small>' +
    ["away", "home"]
      .map((side) => {
        let r = d3.greatest(m.box[side], (r) => r.pts),
          p = player.get(String(r.pid));
        return (
          '<button data-context="' +
          m.id +
          '" data-card="' +
          r.pid +
          '">' +
          (p ? face(p) : "") +
          "<span>" +
          r.n +
          "</span><b>" +
          r.pts +
          " PTS</b></button>"
        );
      })
      .join("") +
    "</div>"
  );
}
document.addEventListener("click", (e) => {
  const btn = e.target.closest("button");
  if (!btn) return;
  const d = btn.dataset;
  if (d.card)
    playerCard(
      d.card,
      !!btn.closest("#content .boxTable"),
      d.context ? matches.find((m) => m.id === d.context) : game,
    );
  if (d.club) {
    $("modal").close();
    const m = d.log
      ? seasonGames.find((m) => m.id === d.log)
      : btn.closest("#content") &&
          $("content").querySelector(".gameContext button")
        ? matches.find(
            (m) =>
              m.id ===
              $("content").querySelector(".gameContext button").dataset.log,
          )
        : game;
    if ([m.home, m.away].includes(d.club)) openGame(m, d.club);
    else {
      setTeam(d.club);
      go("team");
    }
    if (d.log) boxScore();
  }
});

const normalizeName = (s) =>
  s
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .replace(/[^a-z0-9]/g, "");
function matchPlayer(p, q) {
  const code = q.trim().toUpperCase();
  if (Object.hasOwn(teams, code)) return p.team === code;
  return q
    .trim()
    .split(/\s+/)
    .every((token) =>
      normalizeName(p.name + " " + p.team + " " + teams[p.team].name).includes(
        normalizeName(token),
      ),
    );
}
function selectPlayer(p, items, id, cls, caption) {
  const role =
    id === "out" ? "Outgoing player" : "Candidate " + cls.toUpperCase();
  return (
    '<div class="pickGroup"><button class="choice ' +
    cls +
    '" data-pick="' +
    id +
    '" aria-label="Search ' +
    role +
    " · " +
    p.name +
    '" aria-haspopup="dialog">' +
    face(p) +
    "<div><b>" +
    p.name +
    "</b><small>" +
    caption +
    '</small></div></button><button class="editSwap" data-edit-player="' +
    id +
    '">Change player</button><button class="bioLink" data-card="' +
    p.id +
    '" aria-label="View ' +
    p.name +
    ' profile">Profile ↗</button>' +
    (page === "scout"
      ? '<button class="editSwap quickLink" data-swap="' +
        p.id +
        '" data-slot="one">View trade →</button>'
      : "") +
    "</div>"
  );
}
function picker(id) {
  const outgoing = id === "out",
    trade = page === "trade",
    items = outgoing
      ? teams[team].players.filter((p) => !p.salEst)
      : trade
        ? tradePool.filter((p) => p.team !== team)
        : shown;
  const selected = outgoing ? own : id === "one" ? A : B;
  modal(
    outgoing
      ? "Outgoing player"
      : !trade && id === "two" && A
        ? "Compare " + A.name + " with…"
        : "Candidate " + (id === "one" ? "A" : "B"),
    '<input type="search" id="query" placeholder="Search name, team or abbreviation" aria-label="Search players" autocomplete="off"><p id="found"></p><div id="picks"></div>',
  );
  const input = $("query"),
    panel = $("picks");
  let active = 0,
    options = [];
  function update() {
    let q = input.value,
      matched = items.filter((p) => matchPlayer(p, q)),
      other =
        q && !outgoing && !trade
          ? data.filter(
              (p) =>
                !items.includes(p) &&
                (!trade || p.team !== team) &&
                matchPlayer(p, q),
            )
          : [];
    options = [...matched, ...other];
    active = 0;
    $("found").textContent =
      matched.length +
      " matching " +
      (outgoing
        ? "roster players"
        : trade
          ? "players across 29 teams"
          : "current filters") +
      (other.length ? " · " + other.length + " outside filters" : "");
    panel.replaceChildren();
    panel.scrollTop = 0;
    for (let [i, p] of options.entries()) {
      let excluded = i >= matched.length;
      let button = document.createElement("button");
      button.className = "pickRow";
      button.innerHTML =
        person(p).replace("<img ", '<img loading="lazy" ') +
        "<span>" +
        money(p.sal) +
        " · " +
        fmt(p.ovr) +
        " OVR<small>" +
        (excluded
          ? "Clear filters & select"
          : p === selected
            ? "Selected"
            : p.g + " games") +
        "</small></span>";
      button.onclick = () => {
        $("modal").close();
        if (excluded) {
          let saved = [A, B],
            mix = $("mix").value;
          filters(false);
          includeOwn = !trade && [...saved, p].some((q) => q?.team === team);
          $("mix").value = mix;
          [A, B] = saved;
          calculate();
        }
        if (trade) return openSwap(p, id);
        choose(p, id === "two");
      };
      panel.append(button);
    }
    if (!options.length)
      panel.textContent = "No matching players. Try a surname or team code.";
    panel.firstElementChild?.classList.add("keyactive");
  }
  input.oninput = update;
  input.onkeydown = (e) => {
    if (!options.length) return;
    if (e.key === "Enter") {
      e.preventDefault();
      panel.children[active].click();
      return;
    }
    if (!["ArrowUp", "ArrowDown"].includes(e.key)) return;
    e.preventDefault();
    panel.children[active].classList.remove("keyactive");
    active =
      (active + (e.key === "ArrowUp" ? -1 : 1) + options.length) %
      options.length;
    let b = panel.children[active];
    b.classList.add("keyactive");
    b.scrollIntoView({ block: "nearest" });
  };
  update();
  input.focus();
}
document.addEventListener("click", (e) => {
  let b = e.target.closest("[data-pick]");
  if (b) picker(b.dataset.pick);
});

let savedSwap = null;
const tradePool = everyone
  .filter((p) => !p.salEst)
  .sort((a, b) => b.ovr - a.ovr);
for (const [code, t] of Object.entries(teams).sort((a, b) =>
  a[1].name.localeCompare(b[1].name),
))
  $("tradeTeam").add(option(code, t.name));
$("tradeTeam").onchange = () => {
  const mode = packageMode;
  setTeam($("tradeTeam").value);
  packageMode = mode;
  renderTrade();
};
function tradeButton(p) {
  return `<button class="primary cardTrade" data-swap="${p.id}" data-slot="${p.team === team ? "out" : "one"}">View trade · ${p.team === team ? "Send from" : "Receive on"} ${team} →</button>`;
}
function openSwap(p, slot) {
  if (!p || p.salEst) return;
  guide(-1);
  if ($("modal").open) $("modal").close();
  packageMode = false;
  shortlist = null;
  const keep = page === "trade" ? $("judge")?.value : null;
  if (page !== "trade" && page !== "scout" && savedSwap) [A, B] = savedSwap;
  const external = pair().filter((q) => q.team !== team && !q.salEst);
  [A, B] = external;
  if (p.team === team) own = p;
  else if (slot === "two" && A) {
    if (A === p) {
      if (B) [A, B] = [B, A];
    } else B = p;
  } else {
    if (B === p) B = A;
    A = p;
  }
  manualPair = true;
  go("trade");
  if (keep) {
    $("judge").value = keep;
    $("judge").onchange();
  }
}
const tradeInput = $("tradeSearch"),
  hits = $("tradeHits");
function closeHits() {
  hits.hidden = true;
  tradeInput.setAttribute("aria-expanded", "false");
  hits.replaceChildren();
}
function searchTrades() {
  const q = tradeInput.value.trim();
  const rows = tradePool.filter((p) => matchPlayer(p, q));
  hits.hidden = false;
  tradeInput.setAttribute("aria-expanded", "true");
  hits.innerHTML =
    '<div class="hitSummary">' +
    (rows.length
      ? (q
          ? rows.length + " matches"
          : "Top rated · " + rows.length + " players") +
        (packageMode
          ? " · Choose a target or test a swap"
          : " · 1-for-1 trades")
      : "No matches with a known salary. Try another name or team.") +
    "</div>";
  let count = 0;
  function more() {
    hits.querySelector(".moreHits")?.remove();
    for (const p of rows.slice(count, count + 18)) {
      const row = document.createElement("div");
      const action = (slot, label) =>
        `<button data-swap="${p.id}" data-slot="${slot}" aria-label="${label} · ${p.name}">${label}</button>`;
      row.className = "tradeHit";
      row.innerHTML =
        person(p).replace("<img ", '<img loading="lazy" ') +
        "<span>" +
        money(p.sal) +
        "</span>" +
        (p.team === team
          ? action("out", "Send")
          : packageMode
            ? action("one", "1-for-1") + action("package", "Packages")
            : action("one", "Receive A") + action("two", "Receive B"));
      hits.append(row);
    }
    count += 18;
    if (rows.length > count) {
      const next = document.createElement("button");
      next.className = "moreHits link";
      next.textContent = "Show more players";
      next.onclick = more;
      hits.append(next);
    }
  }
  more();
  hits.scrollTop = 0;
}
tradeInput.onfocus = tradeInput.oninput = searchTrades;
tradeInput.onclick = () => {
  if (hits.hidden) searchTrades();
};
$("instant").addEventListener("keydown", (e) => {
  const buttons = [...hits.querySelectorAll("[data-swap]")];
  if (e.key === "Escape") {
    e.preventDefault();
    tradeInput.focus();
    closeHits();
    return;
  }
  if (e.key === "Enter" && e.target === tradeInput) {
    e.preventDefault();
    buttons[0]?.click();
    return;
  }
  if (["ArrowDown", "ArrowUp"].includes(e.key)) {
    e.preventDefault();
    if (hits.hidden) {
      searchTrades();
      return;
    }
    const row = e.target.closest(".tradeHit");
    const next = row
      ? e.key === "ArrowDown"
        ? row.nextElementSibling
        : row.previousElementSibling
      : hits.querySelector(".tradeHit");
    if (next?.classList.contains("moreHits")) {
      next.click();
      row.nextElementSibling.querySelector("button").focus();
    } else (next?.querySelector("button") || tradeInput).focus();
  }
});
document.addEventListener("click", (e) => {
  const action = e.target.closest("[data-swap]");
  if (action?.dataset.slot === "package") {
    shortlist = [player.get(action.dataset.swap)];
    closeHits();
    tradeInput.value = "";
    packages();
    $("packages").scrollIntoView({ block: "start" });
    return;
  }
  if (action)
    return openSwap(player.get(action.dataset.swap), action.dataset.slot);
  const edit = e.target.closest("[data-edit-player]");
  if (edit) picker(edit.dataset.editPlayer);
});
document.addEventListener(
  "click",
  (e) => {
    if (!hits.hidden && !e.target.closest("#instant")) closeHits();
  },
  true,
);
$("instant").addEventListener("focusout", (e) => {
  if (e.relatedTarget && !$("instant").contains(e.relatedTarget)) closeHits();
});

const seasonGames = [...matches, ...future].sort(
  (a, b) =>
    a.day.localeCompare(b.day) || String(a.tip).localeCompare(String(b.tip)),
);
const allFor = (k) => seasonGames.filter((m) => m.home === k || m.away === k);
const iso = (d) => d.toISOString().slice(0, 10),
  shift = (day, n) => iso(d3.utcDay.offset(date(day), n));
const localToday = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "America/New_York",
}).format(new Date());
const firstDay = seasonGames[0].day,
  lastDay = seasonGames.at(-1).day;
const today =
  localToday >= firstDay && localToday <= lastDay ? localToday : future[0].day;
let selectedDate = today;
const timeET = (m) =>
  new Intl.DateTimeFormat("en-US", {
    hour: "numeric",
    minute: "2-digit",
    timeZone: "America/New_York",
  }).format(new Date(m.tip)) + " ET";
function forecast(m) {
  const odds = (k) => (teams[k].w + 1) / (teams[k].l + 1);
  let home = Math.round(
    100 * (m.pred?.ph ?? odds(m.home) / (odds(m.home) + odds(m.away))),
  );
  return {
    home,
    away: 100 - home,
    label: m.pred ? "TrueOVR" : "Record estimate",
  };
}
function rail(id, items, index, html, zoom) {
  const el = $(id);
  el.style.scrollSnapType = "none";
  el.innerHTML = items.map(html).join("");
  const center = () => {
    let b = el.children[index];
    if (!b) return;
    el.scrollLeft = b.offsetLeft - (el.clientWidth - b.offsetWidth) / 2;
  };
  center();
  requestAnimationFrame(() => {
    if (el.children[index] && el.clientWidth) {
      center();
      el.style.scrollSnapType = "";
    }
  });
  el.onkeydown = (e) => {
    if (["ArrowLeft", "ArrowRight"].includes(e.key)) {
      e.preventDefault();
      let i = Array.from(el.children).indexOf(e.target);
      el.children[i + (e.key === "ArrowLeft" ? -1 : 1)]?.focus();
    }
  };
  el.onwheel = (e) => {
    if (Math.abs(e.deltaX) > Math.abs(e.deltaY) || !e.shiftKey) return;
    e.preventDefault();
    el.scrollLeft += e.deltaY;
  };
  el.parentElement.querySelectorAll("[data-step]").forEach((b) => {
    let n = +b.dataset.step;
    b.onclick = () => zoom(n);
  });
}
function openGame(m, k = team) {
  if (team !== k) setTeam(k);
  game = m;
  selectedDate = m.day;
  go("team");
}
function teamRail(gs) {
  const arr = gs.slice().reverse(),
    i = arr.indexOf(game);
  rail("gamebar", arr, i, gameButton, (n) =>
    openGame(arr[Math.max(0, Math.min(arr.length - 1, i + n * 5))]),
  );
  $("gprev").disabled = i === 0;
  $("gnext").disabled = i === arr.length - 1;
}
function preview(m, a, b) {
  const f = forecast(m);
  $("score").innerHTML =
    '<div class="match">' +
    logo(m[a]) +
    '<b class="mint">' +
    m[a] +
    "</b><strong>" +
    f[a] +
    "%</strong><span>WIN<br>PROB.</span><strong>" +
    f[b] +
    "%</strong><b>" +
    m[b] +
    "</b>" +
    logo(m[b]) +
    "</div>";
  $("stats").innerHTML =
    '<div class="forecast"><div class="prob"><em style="width:' +
    f[a] +
    '%"></em></div><div class="row"><b>' +
    f.label +
    "</b><span>" +
    pretty(m.day) +
    " · " +
    timeET(m) +
    "</span></div>" +
    (m.pred
      ? '<h3>Projected score</h3><div class="row"><b>' +
        m[a] +
        " " +
        m.pred[a[0]] +
        "</b><b>" +
        m[b] +
        " " +
        m.pred[b[0]] +
        "</b></div>"
      : "<p>Based on team records at the snapshot date. No lineup or home-court adjustment.</p>") +
    [a, b]
      .map(
        (side) =>
          '<div class="row"><b>' +
          teams[m[side]].name +
          "</b><span>" +
          teams[m[side]].w +
          "–" +
          teams[m[side]].l +
          " · " +
          fmt(teams[m[side]].ovr) +
          " OVR</span></div>",
      )
      .join("") +
    "</div>";
  $("gameNote").textContent =
    "Scheduled at the Dec 17 cutoff · " +
    (m.home === team ? "Home" : "Away") +
    " game";
}
function renderSchedule() {
  const previous = document.querySelector(".gameSheet")?.dataset;
  recentGames();
  const k = $("calendarTeam").value,
    days = d3.utcDay.range(date(firstDay), date(shift(lastDay, 1))).map(iso);
  const entries = k ? allFor(k) : seasonGames;
  const counts = d3.rollup(
    entries,
    (v) => v.length,
    (m) => m.day,
  );
  const i = days.indexOf(selectedDate);
  $("pickDate").value = selectedDate;
  $("weekBack").disabled = i === 0;
  $("weekNext").disabled = i === days.length - 1;
  rail(
    "dates",
    days,
    i,
    (d) =>
      '<button data-date="' +
      d +
      '" aria-pressed="' +
      (d === selectedDate) +
      '" class="day ' +
      (d === selectedDate ? "current" : "") +
      '"><small>' +
      (d === localToday ? "Today" : d3.utcFormat("%a")(date(d))) +
      "</small><b>" +
      pretty(d) +
      "</b><span>" +
      (counts.get(d) || 0) +
      (counts.get(d) === 1 ? " game" : " games") +
      "</span></button>",
    (n) => {
      selectedDate = days[Math.max(0, Math.min(days.length - 1, i + n * 7))];
      renderSchedule();
    },
  );
  const rows = entries.filter((m) => m.day === selectedDate);
  $("dateTitle").textContent = d3.utcFormat("%A, %B %d, %Y")(
    date(selectedDate),
  );
  $("slate").innerHTML =
    rows
      .map((m) => {
        let f = m.box ? null : forecast(m);
        return (
          '<article class="fixture"><div class="row"><small>' +
          (f ? timeET(m) : "Final") +
          '</small><span class="sub">' +
          (f ? f.label + " · win %" : "Box score ⌄") +
          "</span></div>" +
          ["away", "home"]
            .map(
              (s) =>
                '<button class="teamLink" data-open="' +
                m.id +
                '" data-team="' +
                m[s] +
                '">' +
                logo(m[s]) +
                "<span>" +
                teams[m[s]].name +
                "<small>" +
                (s === "away" ? "Away" : "Home") +
                (m.pred ? " · Projected " + m.pred[s[0]] + " pts" : "") +
                '</small></span><b class="' +
                ((f ? f[s] > 50 : m.winner === m[s]) ? "mint" : "") +
                '">' +
                (f ? f[s] + "%" : m.score[s]) +
                "</b></button>",
            )
            .join("") +
          (f
            ? '<div class="prob"><em style="width:' +
              f.away +
              '%"></em></div><div class="row sub"><span class="mint">' +
              m.away +
              "</span><span>" +
              m.home +
              "</span></div>"
            : leaders(m)) +
          "</article>"
        );
      })
      .join("") ||
    '<article class="wide">No games on this date. Use the arrows to jump to the next game.</article>';
  if (
    previous &&
    previous.day === selectedDate &&
    previous.filter === $("calendarTeam").value
  ) {
    const card = [...$(previous.root).querySelectorAll("[data-open]")].find(
      (b) => b.dataset.open === previous.match,
    );
    if (card) expandGame(card, false);
  }
  for (let id of ["prevDate", "nextDate"]) {
    const m =
      id === "prevDate"
        ? entries.findLast((m) => m.day < selectedDate)
        : entries.find((m) => m.day > selectedDate);
    $(id).disabled = !m;
    $(id).onclick = () => {
      if (m) {
        selectedDate = m.day;
        renderSchedule();
      }
    };
  }
}
$("calendarTeam").add(option("", "All teams"));
for (let [k, t] of Object.entries(teams))
  $("calendarTeam").add(option(k, t.name));
$("pickDate").min = firstDay;
$("pickDate").max = lastDay;
$("pickDate").onchange = () => {
  if ($("pickDate").value && $("pickDate").validity.valid)
    selectedDate = $("pickDate").value;
  renderSchedule();
};
$("calendarTeam").onchange = () => {
  const k = $("calendarTeam").value;
  if (k) {
    const games = allFor(k);
    selectedDate = (games.find((m) => m.day >= selectedDate) || games.at(-1))
      .day;
  }
  renderSchedule();
};
$("today").onclick = () => {
  selectedDate = today;
  renderSchedule();
};
$("today").textContent = today === localToday ? "Today" : "Snapshot";
$("calendar").onclick = (e) => {
  let d = e.target.closest("button")?.dataset;
  if (d?.date) {
    selectedDate = d.date;
    renderSchedule();
  }
  const card = e.target.closest(".fixture,.finish");
  if (card && !e.target.closest("[data-card]"))
    expandGame(card.querySelector("[data-open]"));
  if (d?.report)
    openGame(
      seasonGames.find((m) => m.id === d.match),
      d.report,
    );
  if (d?.fold) closeGameSheet(true);
};
function closeGameSheet(restore = false) {
  const el = document.querySelector(".gameSheet");
  if (!el) return;
  const current = $("calendar").querySelector(".expanded");
  current?.classList.remove("expanded");
  current
    ?.querySelectorAll("[data-open]")
    .forEach((b) => b.setAttribute("aria-expanded", "false"));
  el.remove();
  if (restore) current?.querySelector("[data-open]").focus();
}
function expandGame(btn, scroll = true) {
  const card = btn.closest(".fixture,.finish"),
    wasOpen = card.classList.contains("expanded");
  closeGameSheet();
  if (wasOpen) return;
  const m = seasonGames.find((g) => g.id === btn.dataset.open),
    sheet = document.createElement("article"),
    parent = card.parentElement;
  sheet.className = "gameSheet";
  sheet.id = "gameSheet";
  Object.assign(sheet.dataset, {
    match: m.id,
    root: card.closest("#recent") ? "recent" : "slate",
    day: selectedDate,
    filter: $("calendarTeam").value,
  });
  card.classList.add("expanded");
  card.querySelectorAll("[data-open]").forEach((b) => {
    b.setAttribute("aria-expanded", "true");
    b.setAttribute("aria-controls", sheet.id);
  });
  const f = m.box ? null : forecast(m);
  sheet.innerHTML = `<div class="row"><h2>${pretty(m.day)} · ${f ? "Game preview" : "Box score"}</h2><button data-fold="1" aria-label="Close details">Close ×</button></div>
 <div class="sheetTeams">${["away", "home"]
   .map((side) => {
     const k = m[side],
       t = teams[k];
     return `<div><button data-report="${k}" data-match="${m.id}">${logo(k)}<span>${t.name} ↗<small>${side} · ${t.w}–${t.l}</small></span><b>${f ? f[side] + "%" : m.score[side]}</b></button>
 ${
   f
     ? `<p>${f.label} · win probability${m.pred ? " · " + m.pred[side[0]] + " projected points" : ""}</p>`
     : `<div class="sheetScroll"><table class="boxTable"><thead><tr><th>Player</th><th>MIN</th><th>PTS</th><th>REB</th><th>AST</th><th>3PT</th><th>TO</th><th>+/−</th></tr></thead><tbody>${[
         ...m.box[side],
       ]
         .sort((a, b) => b.pts - a.pts)
         .map((r) => {
           const p = player.get(String(r.pid));
           return `<tr><td><button class="link" data-context="${m.id}" data-card="${r.pid}">${p ? face(p) : ""}${r.n}</button></td>${["min", "pts", "reb", "ast", "tp", "tov", "pm"].map((k) => "<td>" + r[k] + "</td>").join("")}</tr>`;
         })
         .join("")}</tbody></table></div>`
 }</div>`;
   })
   .join("")}</div>`;
  if (m.box) {
    const box = m.box.team;
    const glance = document.createElement("div");
    glance.className = "glance";
    const clubLink = (s) =>
      `<button data-report="${m[s]}" data-match="${m.id}">${logo(m[s])}<span>${m[s]} ↗</span><strong>${m.score[s]}</strong></button>`;
    glance.innerHTML =
      clubLink("away") +
      [
        ["reb", "REB"],
        ["ast", "AST"],
        ["tov", "TO"],
      ]
        .map(
          ([k, label]) =>
            `<div><small>${label}</small><b>${box.away[k]} – ${box.home[k]}</b></div>`,
        )
        .join("") +
      clubLink("home");
    sheet.querySelector(".sheetTeams").before(glance);
    const jump = document.createElement("div");
    jump.className = "boxJumps";
    ["away", "home"].forEach((s, i) => {
      let btn = document.createElement("button");
      btn.textContent = m[s] + " players ↓";
      btn.onclick = () =>
        sheet
          .querySelector(".sheetTeams")
          .children[i].scrollIntoView({ block: "start" });
      jump.append(btn);
    });
    glance.after(jump);
  }
  const last = [...parent.children]
    .filter((c) => c.offsetTop === card.offsetTop)
    .at(-1);
  (last || card).after(sheet);
  if (scroll) sheet.scrollIntoView({ block: "start", behavior: "instant" });
}

const sideOf = (m) => (m.home === team ? "home" : "away"),
  otherOf = (m) => (m.home === team ? "away" : "home");
function rank(k) {
  let v = teams[team].attrs[k];
  return 1 + Object.values(teams).filter((t) => t.attrs[k] > v).length;
}
function setTeam(k) {
  team = k;
  $("leadStat").value = "pts";
  packageMode = false;
  shortlist = null;
  game = gamesFor(k)[0];
  focus = teams[k].players[0];
  skill = d3.greatest(keys, rank);
  savedSwap = null;
  own = null;
  $("club").value = k;
  $("rosterSort").value = "ovr";
  filters(false);
}
function gameButton(m) {
  let a = sideOf(m),
    b = otherOf(m);
  return (
    '<button class="game ' +
    (game === m ? "active" : "") +
    '" data-game="' +
    m.id +
    '"><span>' +
    pretty(m.day) +
    " · " +
    (a === "home" ? "vs " : "@ ") +
    m[b] +
    "</span><b>" +
    (m.box
      ? (m.winner === team ? "W" : "L") +
        " &nbsp;" +
        m.score[a] +
        "–" +
        m.score[b]
      : forecast(m)[a] + "% win") +
    "</b></button>"
  );
}
function renderTeam() {
  hide();
  let t = teams[team],
    gs = allFor(team).reverse();
  $("heading").textContent = t.name;
  $("logo").innerHTML = logo(team);
  $("record").innerHTML =
    "<span><b>" +
    t.w +
    "–" +
    t.l +
    "</b> record</span><span><b>" +
    fmt(t.ovr) +
    "</b> OVR</span><span><b>" +
    money(t.payroll) +
    "</b> payroll</span>";
  overview();
  teamRail(gs);
  $("game").replaceChildren(
    ...gs.map((m) =>
      option(
        m.id,
        pretty(m.day) +
          " · " +
          (sideOf(m) === "home" ? "vs " : "@ ") +
          m[otherOf(m)],
        m === game,
      ),
    ),
  );
  const m = game,
    a = sideOf(m),
    b = otherOf(m),
    o = m[b];
  $("box").hidden = !m.box;
  $("gameTitle").textContent = m.box ? "Game breakdown" : "Matchup forecast";
  if (!m.box) preview(m, a, b);
  else {
    $("score").innerHTML =
      '<div class="match">' +
      logo(team) +
      '<b class="mint">' +
      team +
      "</b><strong>" +
      m.score[a] +
      "</strong><span>FINAL<br>" +
      pretty(m.day) +
      "</span><strong>" +
      m.score[b] +
      "</strong><b>" +
      o +
      "</b>" +
      logo(o) +
      "</div>";
    const stats = m.box.team;
    $("stats").innerHTML = Object.entries({
      fg: "Field goals",
      tp: "3-pointers",
      ft: "Free throws",
      reb: "Rebounds",
      ast: "Assists",
      tov: "Turnovers",
    })
      .map(([key, label]) => {
        let [l, r] = [a, b].map((k) => stats[k][key]),
          get = (v) => (typeof v === "number" ? v : +v.split("-")[0]),
          max = Math.max(1, get(l), get(r));
        return (
          '<div class="statline"><strong>' +
          l +
          '</strong><div class="track"><em style="width:' +
          (100 * get(l)) / max +
          '%"></em></div>' +
          label +
          '<div class="track"><em style="width:' +
          (100 * get(r)) / max +
          '%"></em></div><strong>' +
          r +
          "</strong></div>"
        );
      })
      .join("");
    $("gameNote").textContent =
      "Shooting shows makes–attempts. Bars compare counts within each row.";
  }
  linkMatch();
  for (let btn of $("gamebar").children) {
    let entry = gs.find((g) => g.id === btn.dataset.game);
    btn.onpointerenter = () => {
      let point = $("spark")?.querySelector('[data-day="' + entry.day + '"]');
      if (point) point.classList.add("hot");
    };
    btn.onpointermove = (e) => {
      if (!entry.box) {
        const f = forecast(entry);
        tip(
          e,
          "<b>" +
            pretty(entry.day) +
            " · " +
            timeET(entry) +
            "</b>" +
            f.label +
            " · " +
            team +
            " " +
            f[sideOf(entry)] +
            "% win",
        );
        return;
      }
      let side = sideOf(entry),
        playerRow = entry.box[side].find((r) => String(r.pid) === focus.id);
      tip(
        e,
        "<b>" +
          pretty(entry.day) +
          " · " +
          focus.name +
          "</b>" +
          (playerRow
            ? playerRow.pts +
              " PTS · " +
              playerRow.reb +
              " REB · " +
              playerRow.ast +
              " AST · " +
              playerRow.tov +
              " TO"
            : "No box score entry"),
      );
    };
    btn.onpointerleave = hide;
  }
  $("abbr").textContent = team;
  $("strength").innerHTML = keys
    .map(
      (k) =>
        '<button class="dim ' +
        (skill === k ? "activeTile" : "") +
        '" data-skill="' +
        k +
        '" aria-pressed="' +
        (skill === k) +
        '">' +
        dims[k] +
        "<svg></svg><b>" +
        (rank(k) === 30
          ? "Last"
          : rank(k) === 1
            ? "First"
            : rank(k) <= 10
              ? "Top 10"
              : rank(k) > 20
                ? "Bottom 10"
                : "Middle") +
        "</b><strong>#" +
        rank(k) +
        "</strong></button>",
    )
    .join("");
  for (let el of $("strength").children) {
    const k = el.dataset.skill,
      s = d3.select(el.querySelector("svg")),
      w = el.querySelector("svg").getBoundingClientRect().width,
      all = Object.values(teams),
      pos = d3.scaleLinear([30, 1], [8, w - 8]),
      x = (v) => pos(1 + all.filter((q) => q.attrs[k] > v).length),
      avg = d3.mean(all, (q) => q.attrs[k]),
      r = rank(k),
      tone = r <= 10 ? C[0] : r > 20 ? C[1] : "#d2dae4";
    el.dataset.tier = r <= 10 ? "high" : r > 20 ? "low" : "mid";
    el.style.setProperty("--tone", tone);
    line(s, 8, 16, w - 8, 16, "#38434f");
    line(s, w / 2, 4, w / 2, 28, "#bdc9d5", "3 2");
    line(s, w / 2, 16, x(t.attrs[k]), 16, tone)
      .attr("stroke-width", 4)
      .attr("opacity", 0.55);
    s.selectAll("circle")
      .data(all.filter((q) => q !== t))
      .join("circle")
      .attr("cx", (q) => x(q.attrs[k]))
      .attr("cy", 16)
      .attr("r", Math.max(1, Math.min(2.5, (w - 16) / 90)))
      .attr("fill", "#8697ac")
      .attr("opacity", 0.7);
    s.append("circle")
      .attr("cx", x(t.attrs[k]))
      .attr("cy", 16)
      .attr("class", "rankSpot")
      .attr("r", 7)
      .attr("stroke", "#10231c")
      .attr("stroke-width", 2)
      .attr("fill", tone);
    // Draw above the dense dots, without changing their hit targets or positions.
    const marker = s
      .append("g")
      .attr("class", "strength-marker")
      .attr("pointer-events", "none");
    marker
      .append("circle")
      .attr("r", 8)
      .attr("fill", "#10161d")
      .attr("stroke", "#fff")
      .attr("stroke-width", 2);
    const center = marker.append("circle").attr("r", 5);
    el.onpointermove = (e) => {
      const a = d3.pointer(e, s.node())[0];
      const inside = a >= 0 && a <= w;
      marker.classed("hot", inside);
      let detail = "";
      if (inside) {
        const q = d3.least(all, (q) => Math.abs(x(q.attrs[k]) - a));
        const value = q.attrs[k];
        const names = all
          .filter((p) => p.attrs[k] === value)
          .map((p) => p.abbr)
          .join(" / ");
        marker.attr("transform", "translate(" + x(value) + ",16)");
        center.attr("fill", value === t.attrs[k] ? tone : "#e9eff7");
        detail =
          "<b>◎ " +
          names +
          " · " +
          fmt(value) +
          " · #" +
          (1 + all.filter((p) => p.attrs[k] > value).length) +
          "/30</b>";
      }
      tip(
        e,
        detail +
          "<b>" +
          dims[k] +
          " · " +
          team +
          " " +
          fmt(t.attrs[k]) +
          " · League " +
          fmt(avg) +
          "</b>" +
          descriptions[keys.indexOf(k)],
      );
      const row = s.node().getBoundingClientRect(),
        popup = $("tip");
      popup.style.top =
        (row.bottom + popup.offsetHeight + 10 < innerHeight
          ? row.bottom + 6
          : Math.max(5, row.top - popup.offsetHeight - 6)) + "px";
    };
    el.onpointerleave = hide;
    el.onclick = () => {
      skill = k;
      renderTeam();
    };
  }
  $("find").textContent = "Find players →";
  $("find").title = "Top 25% in " + dims[skill];
  $("weak").innerHTML =
    "<b>" +
    dims[skill] +
    "</b> · " +
    signed(
      t.attrs[skill] - d3.mean(Object.values(teams), (q) => q.attrs[skill]),
    ) +
    " vs. league mean";
  roster();
  profile();
  seasonCheck();
}
function roster() {
  let key = $("rosterSort").value,
    arr = [...teams[team].players].sort(
      (a, b) =>
        (key === "sal" && b.salEst ? -1 : b[key]) -
        (key === "sal" && a.salEst ? -1 : a[key]),
    );
  const [s, w] = chart("dist", 65),
    extent = d3.extent(everyone, (p) => p.ovr),
    x = d3.scaleLinear(extent, [14, w - 17]),
    mean = d3.mean(everyone, (p) => p.ovr);
  line(s, 14, 28, w - 17, 28, "#53616e");
  line(s, x(mean), 2, x(mean), 45, "#c1c9d2", "3 3");
  for (let v of [45, 60, 75, 90, 105, 119]) txt(s, x(v), 61, v, "middle");
  const placed = [];
  for (let p of [...arr].sort((a, b) => a.ovr - b.ovr)) {
    let a = x(p.ovr),
      b =
        [28, 17, 39, 6, 50].find((y) =>
          placed.every((pt) => Math.hypot(pt[0] - a, pt[1] - y) > 10),
        ) ?? 28;
    placed.push([a, b]);
    let dot = s
      .append("circle")
      .attr("cx", a)
      .attr("cy", b)
      .attr("r", p === focus ? 6 : 4.7)
      .attr("class", "point")
      .attr("data-pid", p.id)
      .attr("fill", p === focus ? C[0] : "#96a8bc")
      .on("click", () => {
        focus = p;
        roster();
        profile();
      });
    hint(
      dot,
      () =>
        "<b>" +
        p.name +
        "</b>" +
        fmt(p.ovr) +
        " OVR · " +
        signed(p.ovr - mean) +
        " vs. league mean",
    );
  }
  $("scaleNote").textContent =
    arr.filter((p) => p.ovr > mean).length +
    " of " +
    arr.length +
    " above the league mean (" +
    fmt(mean) +
    " OVR). Select a dot to inspect.";
  let scroll = $("rotation").querySelector(".scroll")?.scrollTop || 0;
  $("rotation").innerHTML =
    '<div class="tableHead"><span>Player</span><span>GP</span><span>MPG</span><span>Salary</span><span>OVR</span></div><div class="scroll">' +
    arr
      .map(
        (p) =>
          '<button class="playerRow ' +
          (p === focus ? "active" : "") +
          '" data-focus="' +
          p.id +
          '">' +
          person(p) +
          "<span>" +
          p.g +
          "</span><span>" +
          (p.g ? fmt(p.actual) : "—") +
          "</span><span>" +
          (p.salEst ? "—" : money(p.sal)) +
          "</span><b>" +
          fmt(p.ovr) +
          "</b></button>",
      )
      .join("") +
    "</div>";
  const pane = $("rotation").querySelector(".scroll");
  pane.scrollTop = scroll;
  for (let row of pane.children) {
    row.onpointerenter = () => {
      $("dist")
        .querySelector('[data-pid="' + row.dataset.focus + '"]')
        .classList.add("hot");
    };
    row.onpointerleave = hide;
  }
  const current = pane.querySelector(".active");
  if (current) {
    let delta =
      current.getBoundingClientRect().top - pane.getBoundingClientRect().top;
    if (delta < 0 || delta + current.offsetHeight > pane.clientHeight)
      pane.scrollTop += delta - 70;
  }
}
function profile() {
  let p = focus,
    m = game,
    r = m.box?.[sideOf(m)].find((x) => String(x.pid) === p.id);
  $("focus").innerHTML =
    '<div class="profile">' +
    face(p) +
    "<div><small>" +
    p.pos +
    " · " +
    team +
    " · AGE " +
    Math.floor(p.age) +
    '</small><h2><button class="playerName" data-card="' +
    p.id +
    '">' +
    p.name +
    " ↗</button></h2><p>" +
    (p.salEst ? "Salary unavailable" : money(p.sal) + " salary") +
    " · " +
    p.g +
    ' games</p></div><div class="badge"><span class="big mint">' +
    fmt(p.ovr) +
    '</span><small>OVR</small></div></div><div class="row"><h3>' +
    pretty(m.day) +
    " vs " +
    m[otherOf(m)] +
    '</h3><span class="sub">' +
    (r ? r.min + " MIN" : m.box ? "No box score entry" : "Scheduled") +
    '</span></div><div class="chips">' +
    (r
      ? ["pts", "reb", "ast", "tov", "tp"]
          .map(
            (k) =>
              "<span><b>" +
              r[k] +
              "</b> <small>" +
              (k === "tp" ? "3PT" : k) +
              "</small></span>",
          )
          .join("")
      : m.box
        ? "No recorded minutes for this game."
        : "Game stats are available after the final.") +
    '</div><svg id="spark"></svg><div id="sparkNote" class="sub"></div>';
  historyChart([p], "spark", "sparkNote", true);
}
function boxScore() {
  let m = game;
  modal(
    pretty(m.day) +
      " · " +
      m.away +
      " " +
      m.score.away +
      " – " +
      m.score.home +
      " " +
      m.home,
    [sideOf(m), otherOf(m)]
      .map(
        (k) =>
          '<h3><button class="link" data-club="' +
          m[k] +
          '">' +
          teams[m[k]].name +
          " ↗</button>" +
          '</h3><div style="overflow:auto"><table class="boxTable"><tr><th>Player</th><th>MIN</th><th>PTS</th><th>REB</th><th>AST</th><th>3PT</th><th>TO</th><th>+/−</th></tr>' +
          m.box[k]
            .map(
              (r) =>
                "<tr><td>" +
                ('<button class="link" data-card="' +
                  r.pid +
                  '">' +
                  r.n +
                  " ↗</button>") +
                "</td>" +
                ["min", "pts", "reb", "ast", "tp", "tov", "pm"]
                  .map((n) => "<td>" + r[n] + "</td>")
                  .join("") +
                "</tr>",
            )
            .join("") +
          "</table></div>",
      )
      .join(""),
  );
}

function filters(dallas, need = "") {
  includeOwn = false;
  manualPair = false;
  box = A = B = null;
  sort = "fit";
  direction = -1;
  $("search").value = "";
  $("cap").value = dallas ? 15 : 63;
  $("mix").value = 50;
  $("pos").value = dallas ? "PG" : "";
  $("gp").value = dallas ? 10 : 0;
  $("need").value = need;
  $("axis").value = "fit";
  $("xaxis").value = "salary";
  $("mode").value = "Bars";
  calculate();
}
function calculate() {
  const i = keys.indexOf($("need").value);
  pool = data
    .filter(
      (p) =>
        (includeOwn || p.team !== team) &&
        (i < 0 || p.pr[i] >= 75) &&
        p.sal <= +$("cap").value * 1e6 &&
        p.g >= +$("gp").value &&
        (!$("pos").value || p.pos === $("pos").value),
    )
    .sort((a, b) => fit(b) - fit(a));
  shown = pool.filter(
    (p) =>
      !box ||
      (horizontal(p) >= box[0] &&
        horizontal(p) <= box[1] &&
        metric(p) >= box[2] &&
        metric(p) <= box[3]),
  );
  if (manualPair && !shown.includes(A) && !shown.includes(B))
    manualPair = false;
  if (!shown.includes(A)) A = shown.find((p) => p !== B) || shown[0];
  if (!shown.includes(B) || B === A) B = shown.find((p) => p !== A);
}
function choose(p, b) {
  if (!p) return;
  manualPair = true;
  if (b && A && (p !== A || B)) {
    if (p === A) A = B;
    B = p;
  } else {
    if (p === B) B = A;
    A = p;
  }
  hide();
  if (page === "trade") renderTrade();
  else renderScout(true);
}
function renderScout(keep = false, animate = false) {
  hide();
  calculate();
  $("scope").textContent =
    (includeOwn
      ? "League overview"
      : teams[team].name + " · External candidates") + " / 2026–27";
  $("n").textContent = shown.length + " / " + data.length;
  $("money").textContent = "$" + $("cap").value + "M";
  $("weight").textContent = $("mix").value + "%";
  $("clear").hidden = !box;
  $("unfilter").hidden =
    !!box ||
    ($("cap").value === "63" &&
      !$("pos").value &&
      !$("need").value &&
      $("gp").value === "0");
  $("compareNames").textContent = pair()
    .map((p, i) => (i ? "B · " : "A · ") + p.name)
    .join("    /    ");
  $("empty").hidden = !!A;
  $("results").hidden = !A;
  $("linked").hidden = !A || pair().some((p) => p.team === team);
  $("linked").textContent = B
    ? "Find deals for A or B →"
    : "Find deals for A →";
  $("toTrade").disabled = !A;
  $("recover").textContent = box ? "Undo zoom" : "Clear filters";
  if (!A) return;
  $("how").textContent = matchMedia("(pointer: coarse)").matches
    ? "Drag to zoom. Tap a dot for A or use the menus for A and B."
    : "Drag to filter. Click for A · Shift-click for B.";
  const ps = pair(),
    opts = [...shown].sort((a, b) => a.name.localeCompare(b.name));
  $("pair").innerHTML = ps
    .map((p, i) =>
      selectPlayer(
        p,
        opts,
        i ? "two" : "one",
        i ? "b" : "a",
        (i ? "● B" : "● A") +
          " · " +
          p.team +
          " · " +
          money(p.sal) +
          " · " +
          fit(p).toFixed(2) +
          " fit",
      ),
    )
    .join("");
  $("ranks").textContent =
    ps
      .map((p, i) => (i ? "B" : "A") + " · #" + (shown.indexOf(p) + 1))
      .join("   /   ") + " by fit";
  $("topPair").hidden = A === shown[0] && B === shown[1];
  scatter(animate);
  skills(ps);
  list(keep);
  sensitivity(ps);
  $("histLegend").innerHTML = chips(ps);
  historyChart(ps, "trend", "histNote");
}
function hover(e, p) {
  hide();
  document
    .querySelectorAll('[data-pid="' + p.id + '"]')
    .forEach((el) => el.classList.add("hot"));
  tip(
    e,
    face(p) +
      "<b>" +
      p.name +
      " · " +
      p.team +
      " " +
      p.pos +
      "</b>" +
      money(p.sal) +
      " · " +
      p.g +
      " GP · " +
      fmt(p.ovr) +
      " OVR<br>OFF " +
      fmt(p.offR) +
      " / DEF " +
      fmt(p.defR) +
      " · Shooting " +
      fmt(p.scores[0]) +
      " · Playmaking " +
      fmt(p.scores[2]) +
      "<br>Fit " +
      fit(p).toFixed(2) +
      "<br>Trade value " +
      fmt(p.tv) +
      " · Rank #" +
      (shown.indexOf(p) + 1) +
      " by fit",
  );
}
function scatter(animate = false) {
  const before = new Map();
  if (
    animate &&
    !$("faces").checked &&
    !matchMedia("(prefers-reduced-motion: reduce)").matches
  ) {
    for (let el of $("plot").querySelectorAll("circle.point"))
      before.set(el.dataset.pid, [
        +el.getAttribute("cx"),
        +el.getAttribute("cy"),
      ]);
  }
  const [s, w] = chart("plot", 300),
    salary = $("xaxis").value === "salary",
    x = d3.scaleLinear(
      box
        ? box.slice(0, 2)
        : salary
          ? [0, +$("cap").value]
          : [d3.min(pool, horizontal) - 1, d3.max(pool, horizontal) + 1],
      [43, w - 24],
    ),
    y = d3.scaleLinear(
      box ? box.slice(2) : [d3.min(pool, metric) - 2, d3.max(pool, metric) + 2],
      [256, 23],
    );
  const title = $("axis").selectedOptions[0].text;
  axes(
    s,
    x,
    y,
    w - 24,
    256,
    title,
    (v) => (salary ? "$" + +v.toFixed(3) + "M" : +v.toFixed(2)),
    w < 440 ? 3 : 6,
  );
  txt(
    s,
    w / 2,
    298,
    salary ? "Annual salary · USD" : $("xaxis").selectedOptions[0].text,
    "middle",
  );
  const median = d3.median(shown, metric);
  line(s, 43, y(median), w - 24, y(median), "#8d9bad", "4 5");
  const brushLayer = s.append("g");
  brushLayer.call(
    d3
      .brush()
      .extent([
        [43, 23],
        [w - 24, 256],
      ])
      .on("brush", (e) => {
        if (!e.selection) return;
        const [[l, t], [r, b]] = e.selection;
        teamCounts(
          shown.filter(
            (p) =>
              x(horizontal(p)) >= l &&
              x(horizontal(p)) <= r &&
              y(metric(p)) >= t &&
              y(metric(p)) <= b,
          ),
          true,
        );
      })
      .on("end", (e) => {
        teamCounts(shown);
        if (!e.selection) {
          let ev = e.sourceEvent;
          if (ev) {
            const p = target(ev.changedTouches?.[0] || ev);
            if (p) choose(p, ev.shiftKey);
          }
          return;
        }
        let [[l, t], [r, b]] = e.selection;
        if (r - l > 4 && b - t > 4) {
          guide(-1);
          box = [x.invert(l), x.invert(r), y.invert(b), y.invert(t)];
          renderScout();
        } else scatter();
      }),
  );
  function bind(sel) {
    return sel
      .attr("class", "point")
      .attr("data-pid", (p) => p.id)
      .on("pointermove", hover)
      .on("pointerleave", hide)
      .on("click", (e, p) => choose(p, e.shiftKey));
  }
  bind(
    s
      .append("g")
      .selectAll("circle")
      .data(shown.filter((p) => p !== A && p !== B))
      .join("circle"),
  )
    .attr("cx", (p) => x(horizontal(p)))
    .attr("cy", (p) => y(metric(p)))
    .attr("r", shown.length > 120 ? 3.7 : 5)
    .attr("fill", "#aabdd2")
    .attr("opacity", shown.length > 120 ? 0.55 : 0.83);
  if (before.size) {
    s.selectAll("circle.point")
      .filter((p) => before.has(p.id))
      .attr("cx", (p) => before.get(p.id)[0])
      .attr("cy", (p) => before.get(p.id)[1])
      .transition()
      .duration(160)
      .ease(d3.easeCubicOut)
      .attr("cx", (p) => x(horizontal(p)))
      .attr("cy", (p) => y(metric(p)));
  }
  pair().forEach((p, i) =>
    bind(s.append("path").datum(p))
      .attr(
        "transform",
        "translate(" + x(horizontal(p)) + "," + y(metric(p)) + ")",
      )
      .attr("d", d3.symbol(d3.symbolCircle, 160)())
      .attr("fill", C[i])
      .attr("stroke", "#0d1014")
      .attr("stroke-width", 1.8),
  );
  drawFaces(s, w, x, y);
  teamCounts(shown);
  function target(e) {
    let [u, v] = d3.pointer(e, s.node()),
      dist = (p) => Math.hypot(x(horizontal(p)) - u, y(metric(p)) - v),
      nearest = d3.least(shown, dist);
    return (
      portraits.find((p) => dist(p) <= (p === A || p === B ? 16 : 13)) ||
      pair().find((p) => dist(p) < 7) ||
      (nearest && dist(nearest) < 9 ? nearest : null)
    );
  }
  brushLayer
    .raise()
    .on("pointermove", (e) => {
      if (e.buttons) {
        hide();
        return;
      }
      let p = target(e);
      if (p) hover(e, p);
      else hide();
    })
    .on("pointerleave", hide);
  $("plotNote").innerHTML =
    "Dashed line · median " +
    title.toLowerCase() +
    " <b>" +
    fmt(median) +
    "</b> across " +
    shown.length +
    " players." +
    (box ? " Zoom active." : "");
}
function skills(ps) {
  const [s, w] = chart("skills", 231),
    rad = $("mode").value === "Radar",
    cx = w / 2,
    pt = (i, v) => [
      cx + v * Math.sin((i * Math.PI) / 3),
      116 - v * Math.cos((i * Math.PI) / 3),
    ],
    start = w < 390 ? 107 : 122,
    end = w - 42;
  if (rad) {
    for (let r of [20, 40, 60, 80])
      s.append("polygon")
        .attr("points", keys.map((k, i) => pt(i, r)).join(" "))
        .attr("stroke", "#44505e")
        .attr("fill", "none");
    keys.forEach((k, i) => line(s, cx, 116, ...pt(i, 80), "#39444e"));
    for (let v of [50, 100])
      txt(s, cx + 4, 116 - v * 0.8, v).style("font-size", 11);
  } else {
    for (let v of [0, 50, 100]) {
      let x = start + (v * (end - start)) / 100;
      line(s, x, 20, x, 230, "#35404e", "3 3");
      txt(s, x, 13, v, "middle");
    }
  }
  keys.forEach((k, i) => {
    let [x, y] = rad
      ? pt(i, Math.min(104, (w - 105) / 1.74))
      : [0, 39 + i * 35];
    txt(s, x, y + 4, dims[k], rad ? "middle" : "start").style(
      "font-size",
      w < 390 ? 12 : 14,
    );
  });
  ps.forEach((p, j) => {
    if (rad)
      s.append("polygon")
        .attr("points", p.pr.map((v, i) => pt(i, v * 0.8)).join(" "))
        .attr("stroke", C[j])
        .attr("stroke-width", 2)
        .attr("fill", C[j])
        .attr("fill-opacity", 0.08)
        .style("pointer-events", "none");
    p.pr.forEach((v, i) => {
      let y = 27 + i * 35 + j * 14,
        [x1, y1] = pt(i, v * 0.8);
      let mark = rad
        ? s.append("circle").attr("cx", x1).attr("cy", y1).attr("r", 4)
        : s
            .append("rect")
            .attr("x", start)
            .attr("y", y)
            .attr("height", 10)
            .attr("width", (v * (end - start)) / 100)
            .attr("rx", 1.5);
      hint(
        mark
          .attr("fill", C[j])
          .attr("opacity", B && v < ps[1 - j].pr[i] ? 0.42 : 1)
          .attr("data-skill-key", keys[i]),
        () =>
          "<b>" +
          p.name +
          " · " +
          dims[keys[i]] +
          "</b>" +
          descriptions[i] +
          "<br>Rating " +
          fmt(p.scores[i]) +
          " · Percentile " +
          fmt(v),
      );
      if (!rad) {
        const leads = B && v > ps[1 - j].pr[i];
        txt(
          s,
          w - 1,
          y + 10,
          fmt(v),
          "end",
          leads || !B ? C[j] : "#a9b4c1",
        ).style("font-weight", leads ? 700 : 500);
        if (leads)
          txt(s, start - 5, y + 10, j ? "B" : "A", "end", C[j]).style(
            "font-weight",
            700,
          );
      }
    });
  });
  let i = d3.maxIndex(keys.map((_, i) => Math.abs(A.pr[i] - (B?.pr[i] || 0))));
  $("gap").innerHTML =
    "Brighter marks lead each skill · percentiles among 427 players." +
    (B
      ? " Largest gap · <b>" +
        dims[keys[i]] +
        " " +
        fmt(Math.abs(A.pr[i] - B.pr[i])) +
        " pts</b>."
      : " Only one match.");
}
function list(keep) {
  const scroll = keep ? $("list").scrollTop : 0,
    q = $("search").value.trim().toLowerCase(),
    arr = shown.filter((p) => matchPlayer(p, q));
  const val = (p) => (sort === "fit" ? fit(p) : p[sort]);
  arr.sort((p, r) => direction * (val(p) - val(r)));
  $("listHead").innerHTML =
    '<div class="tableHead"><span>Player · ' +
    arr.length +
    "</span>" +
    Object.entries({ sal: "Salary", g: "GP", ovr: "OVR", fit: "Fit" })
      .map(
        ([k, label]) =>
          '<button data-sort="' +
          k +
          '">' +
          label +
          (k === sort ? (direction === 1 ? " ↑" : " ↓") : "") +
          "</button>",
      )
      .join("") +
    "</div>";
  $("list").replaceChildren();
  if (!arr.length) {
    $("list").textContent = "No matches in this shortlist. ";
    const find = document.createElement("button");
    find.className = "link";
    find.textContent = "Search all teams in Trade Lab →";
    find.onclick = () => {
      packageMode = false;
      go("trade");
      tradeInput.value = q;
      tradeInput.focus();
    };
    $("list").append(find);
    return;
  }
  S("list")
    .selectAll("button")
    .data(arr)
    .join("button")
    .attr("class", (p) => "playerRow " + (p === A ? "a" : p === B ? "b" : ""))
    .attr("data-pid", (p) => p.id)
    .html(
      (p) =>
        person(p) +
        "<span>" +
        money(p.sal) +
        "</span><span>" +
        p.g +
        "</span><span>" +
        fmt(p.ovr) +
        "</span><b>" +
        fit(p).toFixed(2) +
        "</b>",
    )
    .on("pointermove", hover)
    .on("pointerleave", hide)
    .on("click", (e, p) =>
      e.target.closest(".person") && !e.shiftKey
        ? playerCard(p.id)
        : choose(p, e.shiftKey),
    );
  $("list").scrollTop = scroll;
}
function sensitivity(ps) {
  const [s, w] = chart("sensitivity", 253),
    el = s.node(),
    x = d3.scaleLinear([0, 100], [43, w - 24]).clamp(true),
    values = ps.flatMap((p) => [p.offR, p.defR]),
    y = d3
      .scaleLinear([d3.min(values) - 1, d3.max(values) + 1], [195, 26])
      .nice();
  const cross = B
    ? (100 * (A.offR - B.offR)) / (A.offR - B.offR - A.defR + B.defR)
    : NaN;
  axes(s, x, y, w - 24, 195, "Fit", (v) => v + "%", w < 390 ? 3 : 5);
  txt(s, w / 2, 247, "Defense weight · drag to adjust", "middle");
  if (cross > 0 && cross < 100)
    line(s, x(cross), 23, x(cross), 195, "#a6b4c4", "4 3");
  ps.forEach((p, i) =>
    line(s, 43, y(p.offR), w - 24, y(p.defR), C[i], i ? "6 3" : null).attr(
      "stroke-width",
      2.5,
    ),
  );
  const cursor = line(s, 0, 19, 0, 195, "#fff").attr("stroke-width", 2);
  const knob = s.append("g").attr("class", "grip");
  knob
    .append("rect")
    .attr("x", -14)
    .attr("y", -10)
    .attr("width", 28)
    .attr("height", 20)
    .attr("rx", 9)
    .attr("fill", "#fff");
  for (let i of [-4, 0, 4])
    line(knob, i, -5, i, 5, "#131517").attr("stroke-width", 2);
  const marks = ps.map((p, i) => {
    const stem = line(s, 0, 0, 0, 0, C[i]);
    const dot = s
      .append("circle")
      .attr("r", 4)
      .attr("fill", C[i])
      .attr("stroke", "#070809");
    const badge = s.append("g").attr("class", "fitFace");
    badge
      .append("circle")
      .attr("r", 17)
      .attr("fill", "#212527")
      .attr("stroke", C[i])
      .attr("stroke-width", 2);
    badge
      .append("image")
      .attr("href", images[p.id])
      .attr("x", -16)
      .attr("y", -16)
      .attr("width", 32)
      .attr("height", 32)
      .attr("preserveAspectRatio", "xMidYMid slice")
      .style("clip-path", "circle(50%)");
    return { dot, stem, badge };
  });
  function update(v) {
    $("mix").value = v;
    $("weight").textContent = v + "%";
    el.setAttribute("aria-valuenow", v);
    el.setAttribute(
      "aria-valuetext",
      v + "% defense, " + (100 - v) + "% offense",
    );
    $("mixReadout").textContent = 100 - v + "% offense  /  " + v + "% defense";
    $("fitLegend").innerHTML = ps
      .map(
        (p, i) =>
          `<span class="${i ? "gold" : "mint"}">${p.name} <b>${fit(p).toFixed(2)}</b></span>`,
      )
      .join("");
    const margin = B ? fit(A) - fit(B) : 0;
    $("mixWinner").textContent = B
      ? Math.abs(margin) < 0.005
        ? "Tied on fit"
        : (margin > 0 ? A : B).name +
          " leads by " +
          Math.abs(margin).toFixed(2) +
          " fit points"
      : "";
    let u = x(v),
      ys = ps.map((p) => y(fit(p))),
      dy = [...ys];
    if (B && Math.abs(dy[0] - dy[1]) < 40) {
      const mid = Math.min(170, Math.max(51, (dy[0] + dy[1]) / 2));
      dy = [mid - 20, mid + 20];
    }
    cursor.attr("x1", u).attr("x2", u);
    knob.attr("transform", "translate(" + u + ",195)");
    marks.forEach(({ stem, dot, badge }, i) => {
      const bx = u + (u > w - 54 ? -26 : 26),
        by = dy[i];
      stem.attr("x1", u).attr("x2", bx).attr("y1", ys[i]).attr("y2", by);
      dot.attr("cx", u).attr("cy", ys[i]);
      badge.attr("transform", "translate(" + bx + "," + by + ")");
    });
  }
  update(+$("mix").value);
  const weight = (e) => Math.round(x.invert(d3.pointer(e, el)[0]));
  let drag = null;
  function commit() {
    drag = null;
    hide();
    $("mix").oninput();
  }
  let syncFrame = 0;
  function syncList() {
    if (syncFrame) return;
    syncFrame = requestAnimationFrame(() => {
      syncFrame = 0;
      if (page !== "scout" || drag === null) return;
      const rows = S("list").selectAll("button.playerRow");
      rows.select("b").text((p) => fit(p).toFixed(2));
      if (sort === "fit") rows.sort((a, b) => direction * (fit(a) - fit(b)));
    });
  }
  s.on("pointerdown", (e) => {
    if (!e.isPrimary || e.button !== 0) return;
    guide(-1);
    hide();
    el.setPointerCapture(e.pointerId);
    drag = e.pointerId;
    update(weight(e));
    syncList();
  })
    .on("pointermove", (e) => {
      if (drag === e.pointerId) {
        update(weight(e));
        syncList();
        return;
      }
      if (drag !== null || e.pointerType === "touch") return;
      let v = weight(e);
      tip(
        e,
        "<b>" +
          v +
          "% defense</b>" +
          ps
            .map(
              (p) =>
                p.name +
                " " +
                (p.offR + ((p.defR - p.offR) * v) / 100).toFixed(2),
            )
            .join("<br>"),
      );
    })
    .on("pointerleave", hide)
    .on("pointerup", (e) => {
      if (drag === e.pointerId) {
        update(weight(e));
        commit();
      }
    })
    .on("pointercancel lostpointercapture", (e) => {
      if (drag === e.pointerId) commit();
    })
    .on("keydown", (e) => {
      const v = +$("mix").value,
        d = e.shiftKey ? 5 : 1;
      const n = {
        ArrowLeft: v - d,
        ArrowDown: v - d,
        ArrowRight: v + d,
        ArrowUp: v + d,
        Home: 0,
        End: 100,
      }[e.key];
      if (n !== undefined) {
        e.preventDefault();
        guide(-1);
        update(Math.max(0, Math.min(100, n)));
        commit();
      }
    });
  $("decision").innerHTML = B
    ? (cross > 0 && cross < 100
        ? "At <b>" +
          fmt(cross) +
          "%</b> defense the scores cross. Above it, <b>" +
          (A.defR > B.defR ? A : B).name +
          "</b> leads."
        : "No ranking reversal between these two players.") +
      " " +
      (A.sal === B.sal
        ? "Same salary."
        : (A.sal < B.sal ? A : B).name +
          " costs " +
          money(Math.abs(A.sal - B.sal)) +
          " less.")
    : "Add a second player by broadening the filters.";
}
let portraits = [];
function drawFaces(s, w, x, y) {
  portraits = [];
  if (!$("faces").checked) return;
  const selected = pair(),
    sorted = [
      ...selected,
      ...shown
        .filter((p) => !selected.includes(p))
        .sort((a, b) => b.actual * b.g - a.actual * a.g),
    ];
  for (let p of sorted) {
    let u = x(horizontal(p)),
      v = y(metric(p)),
      sel = selected.includes(p),
      r = sel ? 16 : 13;
    if (
      (!sel && (u < 42 + r || u > w - 22 - r || v < 19 + r || v > 262 - r)) ||
      portraits.some(
        (q) => Math.hypot(u - x(horizontal(q)), v - y(metric(q))) < 32,
      )
    )
      continue;
    if (
      sel &&
      selected.some(
        (q) =>
          q !== p && Math.hypot(u - x(horizontal(q)), v - y(metric(q))) < 25,
      )
    )
      continue;
    if (
      !sel &&
      selected.some(
        (q) => Math.hypot(u - x(horizontal(q)), v - y(metric(q))) < 25,
      )
    )
      continue;
    if (
      !sel &&
      shown.some(
        (q) =>
          q !== p && Math.hypot(u - x(horizontal(q)), v - y(metric(q))) < 16,
      )
    )
      continue;
    portraits.push(p);
    let group = s
      .append("g")
      .attr("transform", "translate(" + u + "," + v + ")")
      .attr("pointer-events", "none");
    group
      .append("circle")
      .attr("r", r)
      .attr("fill", "#202a34")
      .attr("stroke", sel ? C[selected.indexOf(p)] : "#8392a5")
      .attr("stroke-width", sel ? 2.5 : 1)
      .attr("data-pid", p.id)
      .attr("class", "portrait");
    group
      .append("image")
      .attr("href", images[p.id])
      .attr("x", -r + 1)
      .attr("y", -r + 1)
      .attr("width", r * 2 - 2)
      .attr("height", r * 2 - 2)
      .attr("preserveAspectRatio", "xMidYMid slice")
      .style("clip-path", "circle(50%)");
  }
}

function rotation(players) {
  let arr = [...players]
    .sort((a, b) => b.ovr - a.ovr || b.mpg - a.mpg)
    .filter((p) => p.mpg >= 4)
    .slice(0, 10);
  const average = (fn) =>
    d3.sum(arr, (p, i) => fn(p) * weights[i]) /
    d3.sum(weights.slice(0, arr.length));
  return {
    ovr: average((p) => p.ovr),
    ...Object.fromEntries(keys.map((k) => [k, average((p) => p.attrs[k])])),
  };
}
function scenario(p) {
  const roster = teams[team].players,
    base = rotation(roster),
    after = rotation([...roster.filter((q) => q !== own), p]);
  return Object.fromEntries(
    Object.keys(base).map((k) => [k, after[k] - base[k]]),
  );
}
function tradeChart(id, labels, ps, values, units) {
  let [s, w] = chart(id, labels.length * 42 + 36),
    a = w < 400 ? 88 : 112,
    b = w - 10,
    mid = (a + b) / 2,
    max = Math.max(
      0.1,
      d3.max(values.flat(), (v) => Math.abs(v)),
    ),
    scale = d3.scaleLinear([-max, max], [a + 31, b - 31]);
  line(s, mid, 19, mid, labels.length * 42 + 27, "#8996a5");
  txt(s, a, 12, "−" + fmt(max));
  txt(s, mid, 12, "0", "middle");
  txt(s, b, 12, "+" + fmt(max), "end");
  labels.forEach((label, i) => {
    let y = 43 + 42 * i;
    txt(s, 0, y + 3, label).style("font-size", w < 400 ? 12 : 14);
    ps.forEach((p, j) => {
      let v = Math.abs(values[i][j]) < 0.05 ? 0 : values[i][j],
        x = scale(v),
        yy = y + (j - (ps.length - 1) / 2) * 12;
      let rect = s
        .append("rect")
        .attr("x", Math.min(mid, x))
        .attr("y", yy - 4.5)
        .attr("width", Math.abs(x - mid))
        .attr("height", 9)
        .attr("fill", C[j]);
      hint(
        rect,
        () => "<b>" + p.name + " · " + label + "</b>" + signed(v) + " " + units,
      );
      txt(
        s,
        x + (v < 0 ? -4 : 4),
        yy + 4,
        signed(v),
        v < 0 ? "end" : "start",
        C[j],
      ).style("font-size", 12);
    });
  });
}
function renderTrade() {
  $("tradeTeam").value = team;
  closeHits();
  $("tradeSearch").value = "";
  if (packageMode) return showPackages(true);
  tradeInput.placeholder = "Search by player, team or abbreviation";
  $("single").hidden = false;
  $("packages").hidden = true;
  $("switchDeals").textContent = "Find packages";
  const local = pair().find((p) => p.team === team && !p.salEst);
  if (local) own = local;
  [A, B] = pair().filter((p) => p.team !== team && !p.salEst);
  if (!A) A = tradePool.find((p) => p.team !== team);
  savedSwap = [A, B];
  const ps = pair(),
    t = teams[team];
  $("scenario").textContent = t.name + " / One-for-one scenarios";
  const options = t.players.filter((p) => !p.salEst),
    targets = tradePool
      .filter((p) => p.team !== team)
      .sort((a, b) => a.name.localeCompare(b.name));
  if (!options.includes(own))
    own =
      options.slice(2).find((p) => p.pos === "C") || options[2] || options[0];
  const changes = ps.map(scenario),
    group = [...ps, own];
  $("options").innerHTML =
    [own, ...ps]
      .map((p, i) => {
        let detail = i
            ? ["Salary Δ", "Team OVR Δ", "Value Δ"]
            : ["Salary", "Team OVR", "Value"],
          numbers = i
            ? [
                delta(p.sal - own.sal),
                signed(changes[i - 1].ovr),
                signed(p.tv - own.tv),
              ]
            : [money(p.sal), fmt(t.ovr), fmt(p.tv)];
        return (
          "<div><small>" +
          (i
            ? "Receive " + (i === 1 ? "A" : "B") + " · " + p.team
            : "Send · " + team) +
          "</small>" +
          selectPlayer(
            p,
            i ? targets : options,
            ["out", "one", "two"][i],
            ["", "a", "b"][i],
            p.team +
              " · " +
              p.pos +
              " · " +
              money(p.sal) +
              " · " +
              fmt(p.ovr) +
              " OVR",
          ) +
          '<div class="kpis">' +
          detail
            .map(
              (k, j) =>
                "<div><small>" + k + "</small><b>" + numbers[j] + "</b></div>",
            )
            .join("") +
          "</div>" +
          (i
            ? '<div class="checkline">' +
              checksText(evaluateDeal([own], [p])) +
              "</div>"
            : "") +
          "</div>"
        );
      })
      .join("") +
    (B
      ? ""
      : '<div><button class="primary" data-pick="two">+ Compare another player</button></div>');
  $("impact").innerHTML =
    chips(ps) +
    '<svg id="impactSvg"></svg><p class="foot">Each option replaces ' +
    own.name +
    " in a separate simulation. Changes use the same ten rotation slots before and after.</p>";
  tradeChart(
    "impactSvg",
    keys.map((k) => dims[k]),
    ps,
    keys.map((k) => changes.map((d) => d[k])),
    "team rating points",
  );
  $("value").innerHTML =
    chips(ps) +
    '<div class="sub">■ &nbsp; ' +
    own.name +
    ' · outgoing</div><svg id="valueSvg"></svg><div class="foot">' +
    group
      .map(
        (p, i) =>
          '<div class="row" style="padding:4px 0"><span>' +
          p.name +
          '</span><strong style="color:' +
          C[i] +
          '">' +
          fmt(p.tv) +
          " pts</strong></div>",
      )
      .join("") +
    '</div><p class="foot">Estimated asset value combines talent, age and contract. Higher value may make a player harder to acquire. Components are rounded.</p>';
  tradeChart(
    "valueSvg",
    ["Talent", "Age", "Contract"],
    group,
    ["talent", "age", "contract"].map((k) => group.map((p) => p.tvBreak[k])),
    "value points",
  );
  let k = $("need").value || skill;
  $("verdict").innerHTML =
    '<div class="row"><h2>Does the trade address the need?</h2><select aria-label="Evaluate team skill" id="judge">' +
    keys
      .map((key) => '<option value="' + key + '">' + dims[key] + "</option>")
      .join("") +
    '</select></div><div id="benchmark"></div><p id="answer"></p><div class="foot">TrueOVR screens salary and roster size and estimates team interest. No picks or full NBA eligibility checks. A value gain is not a win forecast.</div>';
  $("judge").value = k;
  $("judge").onchange = () => {
    let q = $("judge").value;
    referenceRanks(ps, changes, q);
    $("answer").innerHTML = ps
      .map(
        (p, i) =>
          "<b>" +
          p.name +
          "</b> " +
          (Math.abs(changes[i][q]) < 0.05
            ? "leaves " + dims[q].toLowerCase() + " roughly unchanged"
            : (changes[i][q] > 0 ? "improves " : "reduces ") +
              dims[q].toLowerCase() +
              " by " +
              fmt(Math.abs(changes[i][q])) +
              " points") +
          " (" +
          delta(p.sal - own.sal) +
          " payroll).",
      )
      .join(" ");
    if (ps.length === 2) {
      let diff = changes[0][q] - changes[1][q],
        ov = changes[0].ovr - changes[1].ovr;
      if (diff * ov < 0 && Math.abs(diff) >= 0.1 && Math.abs(ov) >= 0.1)
        $("answer").innerHTML +=
          " <b>" +
          ps[diff > 0 ? 0 : 1].name +
          "</b> gives the stronger " +
          dims[q].toLowerCase() +
          " result, but the other lineup rates " +
          fmt(Math.abs(ov)) +
          " OVR points higher.";
    }
  };
  $("judge").onchange();
}

const lastFinal = matches.at(-1).day;
const lenses = {
  reb: "Rebounds",
  tov: "Turnovers",
  tp: "3-pointers made",
  ast: "Assists",
  fg: "Field goals made",
  ft: "Free throws made",
};
let lens = "reb",
  manualPair = false;
function recentGames() {
  const club = $("calendarTeam").value;
  const finals = club ? gamesFor(club) : matches;
  const last = finals.reduce((day, m) => (m.day > day ? m.day : day), "");
  const close = finals
    .filter((m) => m.day >= shift(last, -6))
    .sort(
      (a, b) =>
        Math.abs(a.score.home - a.score.away) -
          Math.abs(b.score.home - b.score.away) || b.day.localeCompare(a.day),
    )
    .slice(0, 3);
  $("recent").innerHTML =
    '<div class="row"><h3>Close finishes</h3><span class="sub">' +
    pretty(shift(last, -6)) +
    " – " +
    pretty(last) +
    ' · select a game</span></div><div class="finishList">' +
    close
      .map(
        (m) =>
          '<div class="finish"><small>' +
          pretty(m.day) +
          "</small>" +
          ["away", "home"]
            .map(
              (s) =>
                '<button data-open="' +
                m.id +
                '" data-team="' +
                m[s] +
                '" aria-label="' +
                teams[m[s]].name +
                " " +
                pretty(m.day) +
                '">' +
                logo(m[s]) +
                m[s] +
                " <b>" +
                m.score[s] +
                "</b></button>",
            )
            .join("") +
          "</div>",
      )
      .join("") +
    "</div>";
  $("latest").textContent = "Latest finals · " + pretty(last);
  $("latest").onclick = () => {
    selectedDate = last;
    renderSchedule();
  };
}
function seasonCheck() {
  const m = game;
  $("pattern").hidden = !m.box;
  if (!m.box) return;
  const games = gamesFor(team).reverse();
  const count = (g, side) => parseInt(g.box.team[side][lens], 10);
  const diff = (g) => count(g, sideOf(g)) - count(g, otherOf(g));
  const selected = diff(m);
  const groups = [-1, 0, 1].map((sign) =>
    games.filter((g) => Math.sign(diff(g)) === sign),
  );
  const record = (arr) => {
    const w = arr.filter((g) => g.winner === team).length;
    return w + "–" + (arr.length - w);
  };
  $("lens").value = lens;
  $("patternTeam").textContent =
    team + " · " + games.length + " games through " + pretty(lastFinal);
  $("records").innerHTML = groups
    .map(
      (arr, i) =>
        '<div class="' +
        (arr.includes(m) ? "matched" : "") +
        '"><small>' +
        ["Fewer", "Same", "More"][i] +
        "</small><b>" +
        (arr.length ? record(arr) : "—") +
        "</b><span>" +
        arr.length +
        (arr.length === 1 ? " game" : " games") +
        "</span></div>",
    )
    .join("");
  $("summary").innerHTML =
    "<b>" +
    pretty(m.day) +
    " vs " +
    m[otherOf(m)] +
    " · " +
    (m.winner === team ? "W " : "L ") +
    m.score[sideOf(m)] +
    "–" +
    m.score[otherOf(m)] +
    " · " +
    (selected > 0 ? "+" : "") +
    selected +
    " " +
    lenses[lens].toLowerCase() +
    "</b><br>" +
    team +
    " went " +
    record(groups[1 + Math.sign(selected)]) +
    " when it had " +
    (selected === 0
      ? "the same number as"
      : selected > 0
        ? "more than"
        : "fewer than") +
    " its opponent.";
  const [s, w] = chart("gameDots", 153),
    x = d3.scaleBand(
      games.map((g) => g.id),
      [31, w - 4],
    ),
    bound = Math.max(
      1,
      d3.max(games, (g) => Math.abs(diff(g))),
    ),
    y = d3.scaleLinear([-bound, bound], [124, 17]);
  for (let v of [-bound, 0, bound]) {
    line(
      s,
      28,
      y(v),
      w - 4,
      y(v),
      v === 0 ? "#7c8b99" : "#343e47",
      v === 0 ? null : "3 4",
    );
    txt(s, 25, y(v) + 4, (v > 0 ? "+" : "") + v, "end");
  }
  txt(s, 31, 149, pretty(games[0].day));
  txt(s, w - 4, 149, pretty(games.at(-1).day), "end");
  const bar = s
    .selectAll("g.gameMark")
    .data(games)
    .join("g")
    .attr("class", "gameMark")
    .attr("transform", (g) => "translate(" + x(g.id) + ",0)")
    .attr("tabindex", 0)
    .attr("role", "button")
    .attr(
      "aria-label",
      (g) =>
        pretty(g.day) +
        " vs " +
        g[otherOf(g)] +
        " " +
        lenses[lens] +
        " gap " +
        diff(g),
    )
    .attr("aria-pressed", (g) => (g === m ? "true" : "false"));
  bar
    .append("rect")
    .attr("width", x.bandwidth())
    .attr("height", 132)
    .attr("fill", (g) => (g === m ? "#36414d" : "transparent"));
  bar
    .append("rect")
    .attr("x", x.bandwidth() * 0.19)
    .attr("width", x.bandwidth() * 0.62)
    .attr("y", (g) => Math.min(y(0), y(diff(g))) - (!diff(g) ? 1 : 0))
    .attr("height", (g) => Math.max(2, Math.abs(y(diff(g)) - y(0))))
    .attr("fill", (g) => (g.winner === team ? C[0] : C[1]));
  bar
    .filter((g) => g === m)
    .append("circle")
    .attr("cx", x.bandwidth() / 2)
    .attr("cy", (g) => y(diff(g)))
    .attr("r", 4.5)
    .attr("fill", "#121820")
    .attr("stroke", "white")
    .attr("stroke-width", 2);
  const select = (g) => {
    guide(-1);
    game = g;
    selectedDate = g.day;
    renderTeam();
  };
  bar
    .on("click", (e, g) => select(g))
    .on("keydown", (e, g) => {
      if (["Enter", " "].includes(e.key)) {
        e.preventDefault();
        select(g);
        $("gameDots")
          .querySelector("[aria-pressed=true]")
          .focus({ preventScroll: true });
      }
    })
    .on("pointermove", (e, g) => {
      hide();
      $("spark")
        ?.querySelector('[data-day="' + g.day + '"]')
        ?.classList.add("hot");
      $("gamebar")
        .querySelector('[data-game="' + g.id + '"]')
        ?.classList.add("hot");
      tip(
        e,
        "<b>" +
          pretty(g.day) +
          " · " +
          team +
          " " +
          g.score[sideOf(g)] +
          " – " +
          g.score[otherOf(g)] +
          " " +
          g[otherOf(g)] +
          "</b>" +
          lenses[lens] +
          " " +
          count(g, sideOf(g)) +
          " – " +
          count(g, otherOf(g)) +
          "<br>Click to open this game",
      );
    })
    .on("pointerleave", hide);
}
function referenceRanks(ps, changes, key) {
  const base = teams[team].attrs[key],
    peers = Object.values(teams).filter((t) => t !== teams[team]),
    mean = d3.mean(Object.values(teams), (t) => t.attrs[key]);
  const values = [base, ...changes.map((c) => +(base + c[key]).toFixed(1))];
  const ranks = values.map(
    (v) => 1 + peers.filter((t) => t.attrs[key] > v).length,
  );
  $("benchmark").innerHTML =
    '<div class="row"><h3>' +
    dims[key] +
    ' · league position</h3><span class="sub">League mean ' +
    fmt(mean) +
    "</span></div>" +
    values
      .map(
        (v, i) =>
          '<div class="rankRow"><span>' +
          (i ? ps[i - 1].name : team + " now") +
          '</span><div class="track"><em style="left:' +
          (100 * (30 - ranks[i])) / 29 +
          "%;background:" +
          C[i ? i - 1 : 2] +
          '"></em></div><b>' +
          (peers.some((p) => p.attrs[key] === v) ? "T" : "") +
          "#" +
          ranks[i] +
          "</b><span>" +
          fmt(v) +
          "</span></div>",
      )
      .join("") +
    "<p>Left is #30, right is #1. T indicates a tie. We add each rotation change to the published rating and hold the other 29 teams fixed. This isolates the roster effect.</p>";
}

function tradeChecks(D) {
  const ATTR_ZH = {},
    fmtM = String,
    f1 = String,
    sgn = String;
  function maxIncomingAllowed(payroll, outSal, nOut, cba) {
    if (outSal <= 0) return Math.max(0, cba.cap - payroll);
    if (payroll >= cba.apron2) return outSal; // 第二土豪線：只能收 100%
    if (payroll >= cba.apron1) return outSal; // 第一土豪線：只能收 100%
    const capRoom = Math.max(0, cba.cap - (payroll - outSal));
    let matchMax; // 一般超帽：≤7.5M → 200%+25 萬；7.5M～29M → +7.5M；>29M → 125%+25 萬
    if (outSal <= 7_500_000) matchMax = outSal * 2 + 250_000;
    else if (outSal <= 29_000_000) matchMax = outSal + 7_500_000;
    else matchMax = outSal * 1.25 + 250_000;
    const beforeApron1 = Math.max(outSal, cba.apron1 - (payroll - outSal));
    const effMatch =
      payroll - outSal + matchMax > cba.apron1
        ? Math.min(matchMax, Math.max(outSal, beforeApron1))
        : matchMax;
    return Math.max(capRoom, effMatch);
  }

  function checkStepien(teamAbbr, outPickIds) {
    const firsts = (D.teams[teamAbbr]?.picks?.firsts || []).filter(
      (p) => !outPickIds.has(p.id),
    );
    const yrs = new Set(firsts.map((p) => p.year));
    for (let y = 2027; y <= 2032; y++) {
      if (!yrs.has(y) && !yrs.has(y + 1))
        return {
          ok: false,
          msg: `${y}、${y + 1} 連續兩年都沒有首輪籤，不能這樣送`,
        };
    }
    return { ok: true, msg: "首輪籤沒有連續兩年空缺" };
  }

  function evaluateSide(abbr, outP, inP, outPk, inPk) {
    const t = D.teams[abbr],
      cba = D.cba;
    const outSal = outP.reduce((s, p) => s + p.sal, 0);
    const inSal = inP.reduce((s, p) => s + p.sal, 0);
    const netSal = inSal - outSal;
    const postPay = t.payroll + netSal;
    const maxIn = maxIncomingAllowed(t.payroll, outSal, outP.length, cba);

    let salOk = inSal <= maxIn + 100_000,
      salMsg = "",
      salFix = "";
    // 第二土豪線禁止打包：打包送出多人後，交易後總薪資仍在第二土豪線以上，才不能換更高薪的球員（降到線下就放行）
    const hiOut = outP.length
      ? outP.reduce((a, b) => (b.sal > a.sal ? b : a))
      : null;
    const hiIn = inP.length
      ? inP.reduce((a, b) => (b.sal > a.sal ? b : a))
      : null;
    if (
      postPay >= cba.apron2 &&
      outP.length >= 2 &&
      hiIn &&
      hiIn.sal > hiOut.sal
    ) {
      salOk = false;
      salMsg = `${abbr} 交易後總薪資 ${fmtM(postPay)} 仍超第二土豪線（${fmtM(cba.apron2)}），不能打包多人換取更高薪的 ${hiIn.name}（${fmtM(hiIn.sal)} > ${hiOut.name} ${fmtM(hiOut.sal)}）`;
      salFix = `${abbr} 改成一換一、換薪水不高於 ${fmtM(hiOut.sal)} 的球員，或讓交易後總薪資降到第二土豪線以下（還差 ${fmtM(postPay - cba.apron2 + 1)}）`;
    } else if (salOk) {
      salMsg = inSal
        ? `收進 ${fmtM(inSal)}，上限 ${fmtM(maxIn)}，沒問題`
        : "沒有收進薪資";
    } else {
      const over = inSal - maxIn;
      salMsg = `收進 ${fmtM(inSal)}，超過上限 ${fmtM(maxIn)}（多了 ${fmtM(over)}）`;
      salFix = `${abbr} 再多送出約 ${fmtM(over)} 的年薪，或少拿一位球員`;
    }

    const postRoster = t.rosterCount - outP.length + inP.length;
    const rosOk = postRoster <= cba.maxRoster && postRoster >= 12;
    const rosWarn = rosOk && postRoster < cba.minRoster;
    const rosMsg =
      postRoster > cba.maxRoster
        ? `交易後 ${postRoster} 人，超過 ${cba.maxRoster} 人上限`
        : postRoster < 12
          ? `交易後只剩 ${postRoster} 人，太少`
          : rosWarn
            ? `交易後 ${postRoster} 人，之後要再簽人補到 ${cba.minRoster} 人`
            : `交易後 ${postRoster} 人`;
    const rosFix =
      postRoster > cba.maxRoster
        ? `${abbr} 多送出 ${postRoster - cba.maxRoster} 人，或少拿 ${postRoster - cba.maxRoster} 人`
        : postRoster < 12
          ? `${abbr} 少送幾個人`
          : "";

    const stp = outPk.some((x) => x.round === 1)
      ? checkStepien(abbr, new Set(outPk.map((x) => x.id)))
      : { ok: true, msg: "沒有送出首輪籤" };

    // 交易後固定 240 分鐘 10 人輪替槽位重算總評與各項能力（與 build_trade_data.py 同源，消除辛普森悖論）
    const outIds = new Set(outP.map((p) => p.id));
    const nextPlist = [
      ...t.players.filter((p) => !outIds.has(p.id)),
      ...inP,
    ].sort((a, b) => b.ovr - a.ovr || b.mpg - a.mpg);
    const rot = nextPlist.filter((p) => p.mpg >= 4).slice(0, 10);
    const useRot = rot.length ? rot : nextPlist.slice(0, 10);
    const rotW = D.rotWeights || [34, 32, 30, 28, 26, 22, 20, 18, 16, 14];
    let tw = 0,
      wOvr = 0;
    for (let i = 0; i < useRot.length; i++) {
      const w = rotW[i] || 10;
      tw += w;
      wOvr += useRot[i].ovr * w;
    }
    const nextOvr = wOvr / (tw || 1);
    const dAttrs = {};
    for (const k of Object.keys(t.attrs)) {
      let wv = 0;
      for (let i = 0; i < useRot.length; i++) {
        const w = rotW[i] || 10;
        wv += (useRot[i].attrs[k] || 65) * w;
      }
      const nv = wv / (tw || 1);
      dAttrs[k] = +(nv - t.attrs[k]).toFixed(1);
    }

    const outTvP = outP.reduce((s, p) => s + p.tv, 0),
      outTvPk = outPk.reduce((s, x) => s + x.tv, 0);
    const inTvP = inP.reduce((s, p) => s + p.tv, 0),
      inTvPk = inPk.reduce((s, x) => s + x.tv, 0);
    return {
      abbr,
      outSal,
      inSal,
      netSal,
      postPay,
      maxIn,
      salOk,
      salMsg,
      salFix,
      rosOk,
      rosWarn,
      rosMsg,
      rosFix,
      postRoster,
      stpOk: stp.ok,
      stpMsg: stp.msg,
      stpFix: stp.ok ? "" : `${abbr} 換一支不同年份的首輪籤`,
      allOk: salOk && rosOk && stp.ok,
      dOvr: +(nextOvr - t.ovr).toFixed(1),
      dAttrs,
      outTv: +(outTvP + outTvPk).toFixed(1),
      inTv: +(inTvP + inTvPk).toFixed(1),
      inTvP: +inTvP.toFixed(1),
      inTvPk: +inTvPk.toFixed(1),
      netTv: +(inTvP + inTvPk - (outTvP + outTvPk)).toFixed(1),
    };
  }
  function isRebuilding(t) {
    const gp = (t.w || 0) + (t.l || 0);
    const winPct = gp ? (t.w || 0) / gp : 0.5;
    return (t.predWins ?? 41) < 38 && winPct < 0.45;
  }

  /* 不賣頭號球星：非重建隊送出隊上總評前 2 名，換回的最佳球員總評又低 5 分以上，直接不會同意（2026-12-15） */
  function starVeto(abbr, outP, inP) {
    const t = D.teams[abbr];
    if (isRebuilding(t) || !outP.length) return null;
    const top2 = [...(t.players || [])]
      .sort((a, b) => b.ovr - a.ovr || b.mpg - a.mpg)
      .slice(0, 2);
    const star = outP
      .filter((p) => top2.some((x) => x.id === p.id))
      .sort((a, b) => b.ovr - a.ovr)[0];
    if (!star) return null;
    const bestIn = inP.length ? Math.max(...inP.map((p) => p.ovr)) : 0;
    return bestIn < star.ovr - 5 - 1e-6 ? star : null; // 1e-6：避免 64.4−5=59.400000000000006 這類浮點誤差在剛好低 5 分時誤擋
  }

  /* 評估單隊做這筆交易的實質動機（用來過濾「雙輸／無意義互換」並顯示理由） */
  function tradeMotives(abbr, ev, outP, inP, outPk, inPk) {
    const t = D.teams[abbr],
      cba = D.cba;
    const tags = [];
    let score = 0;

    // 1. 戰力升級
    if (ev.dOvr >= 0.3) {
      score += Math.min(28, ev.dOvr * 9);
      tags.push(`總評 ${sgn(ev.dOvr)}`);
    }

    // 2. 補強短板屬性（需在總評不掉太多的前提下）
    const needHits = (t.needs?.attrs || []).filter(
      (k) => (ev.dAttrs[k] || 0) >= 1.2,
    );
    if (needHits.length && ev.dOvr >= -0.2) {
      const gain = needHits.reduce((s, k) => s + (ev.dAttrs[k] || 0), 0);
      score += Math.min(14, gain * 2.5);
      tags.push("補" + needHits.map((k) => ATTR_ZH[k]).join("、"));
    }

    // 3. 省薪／降土豪線／避稅
    const taxPressure =
      t.payroll >= cba.apron2
        ? 1.6
        : t.payroll >= cba.apron1
          ? 1.35
          : t.payroll >= cba.tax
            ? 1.15
            : 0.7;
    if (ev.netSal <= -4_000_000) {
      const savedM = -ev.netSal / 1e6;
      const dropApron2 = t.payroll >= cba.apron2 && ev.postPay < cba.apron2;
      const dropApron1 = t.payroll >= cba.apron1 && ev.postPay < cba.apron1;
      const dropTax = t.payroll >= cba.tax && ev.postPay < cba.tax;
      score += Math.min(
        22,
        savedM * 0.75 * taxPressure +
          (dropApron2 ? 10 : dropApron1 ? 7 : dropTax ? 5 : 0),
      );
      tags.push(
        dropApron2
          ? `脫離二線 省${fmtM(-ev.netSal)}`
          : dropApron1
            ? `脫離一線 省${fmtM(-ev.netSal)}`
            : `省薪 ${fmtM(-ev.netSal)}`,
      );
    }

    // 4. 淨收選秀權（含首輪／次輪）
    // 籤的價值已算進交易價值淨值（tradeWill 第 1 項），這裡只給重建隊一點「想要籤」的額外動機，其他球隊只列理由不加分（2026-12-15）
    const netPkTv =
      inPk.reduce((s, x) => s + x.tv, 0) - outPk.reduce((s, x) => s + x.tv, 0);
    if (netPkTv >= 2.5) {
      const inR1 = inPk.filter((x) => x.round === 1).length,
        inR2 = inPk.filter((x) => x.round === 2).length;
      if (isRebuilding(t)) score += Math.min(10, netPkTv * 0.25);
      const pkTxt = [inR1 ? `${inR1}首輪` : "", inR2 ? `${inR2}次輪` : ""]
        .filter(Boolean)
        .join("+");
      tags.push(pkTxt ? `收 ${pkTxt}` : `收選秀權 +${f1(netPkTv)}`);
    }

    // 5. 陣容年輕化（換回明顯更年輕且有輪替實力的主力）
    const outCore = outP.filter((p) => p.ovr >= 66),
      inCore = inP.filter((p) => p.ovr >= 66);
    if (outCore.length && inCore.length) {
      const outAge = outCore.reduce((s, p) => s + p.age, 0) / outCore.length;
      const inAge = inCore.reduce((s, p) => s + p.age, 0) / inCore.length;
      if (
        outAge - inAge >= 2.5 &&
        inCore.some((p) => p.age <= 25.5 && p.ovr >= 70)
      ) {
        score += Math.min(14, (outAge - inAge) * 2.0);
        tags.push("年輕化");
      }
    }

    // 6. 甩掉多年負資產大合約
    const outBad = outP.reduce(
      (s, p) =>
        s +
        (p.yrs >= 2 && (p.tvBreak?.contract || 0) <= -6
          ? -p.tvBreak.contract
          : 0),
      0,
    );
    const inBad = inP.reduce(
      (s, p) =>
        s +
        (p.yrs >= 2 && (p.tvBreak?.contract || 0) <= -6
          ? -p.tvBreak.contract
          : 0),
      0,
    );
    if (outBad - inBad >= 6 && !tags.some((x) => x.includes("省"))) {
      score += Math.min(12, (outBad - inBad) * 0.6);
      tags.push("清長約");
    }

    return { score, tags: tags.slice(0, 2) };
  }

  /* 綜合意願：以 tradeMotives 的正面動機為底，再扣價值吃虧、戰力退步、多付薪資／越線，給出「會同意／考慮中／不會同意」＋一句理由。
   判定面板與自動配對用同一套，避免兩套標準打架。 */
  function tradeWill(abbr, ev, outP, inP, outPk, inPk) {
    const t = D.teams[abbr],
      cba = D.cba;
    const mot = tradeMotives(abbr, ev, outP, inP, outPk, inPk);
    let s = mot.score;
    // 1. 交易價值淨值：差 3 分內算持平，吃虧超過 3 分開始扣
    s +=
      ev.netTv >= 0
        ? Math.min(ev.netTv, 20) * 0.8
        : -Math.max(0, -ev.netTv - 3) * 1.8;
    // 2. 球隊實力退步（重建隊比較不在意）
    const rebuilding = isRebuilding(t);
    if (ev.dOvr < -0.2) s -= -ev.dOvr * (rebuilding ? 4 : 9);
    // 3. 多付薪資、被推過稅線／土豪線
    if (ev.netSal >= 2_000_000) {
      const pr =
        ev.postPay >= cba.apron2
          ? 1.6
          : ev.postPay >= cba.apron1
            ? 1.2
            : ev.postPay >= cba.tax
              ? 0.8
              : 0.25;
      s -= (ev.netSal / 1e6) * pr;
    }
    if (t.payroll < cba.apron2 && ev.postPay >= cba.apron2) s -= 8;
    else if (t.payroll < cba.apron1 && ev.postPay >= cba.apron1) s -= 5;
    else if (t.payroll < cba.tax && ev.postPay >= cba.tax) s -= 3;
    const veto = starVeto(abbr, outP, inP);
    if (veto) s = Math.min(s, -12);
    const level = s >= 6 ? "yes" : s >= -4 ? "maybe" : "no";
    // 理由：總評、薪資、價值，再補一個動機（補短板、收選秀權、年輕化、清長約）
    const bits = [];
    if (veto) bits.push(`不賣頭號球星 ${veto.name}`);
    if (Math.abs(ev.dOvr) >= 0.1) bits.push(`總評 ${sgn(ev.dOvr)}`);
    if (ev.netSal <= -1_000_000) bits.push(`省 ${fmtM(-ev.netSal)}`);
    else if (ev.netSal >= 1_000_000) bits.push(`多付 ${fmtM(ev.netSal)}`);
    bits.push(
      Math.abs(ev.netTv) <= 3
        ? "價值持平"
        : ev.netTv > 0
          ? `價值多賺 ${f1(ev.netTv)}`
          : `價值少 ${f1(-ev.netTv)}`,
    );
    const extra = mot.tags.find((x) => !/^總評|^省薪/.test(x));
    if (extra) bits.push(extra.replace(/省\$[\d.]+M/, "").trim());
    return {
      level,
      score: s,
      label: { yes: "會同意", maybe: "考慮中", no: "不會同意" }[level],
      why: bits.join(" · "),
      mot,
    };
  }
  const check = (a, b, x = [], y = []) => {
    function side(A, B, X, Y) {
      const k = A[0].team,
        ev = evaluateSide(k, A, B, X, Y);
      return { ...ev, will: tradeWill(k, ev, A, B, X, Y).level };
    }
    return [side(a, b, x, y), side(b, a, y, x)];
  };
  check.limit = (t, salary, size) =>
    maxIncomingAllowed(t.payroll, salary, size, D.cba) + 100000;
  return check;
}

const evaluateDeal = tradeChecks({ teams, rotWeights: weights, cba });
const leagueRank = (k, v, club = team) =>
  1 +
  Object.values(teams).filter((t) => t.abbr !== club && t.attrs[k] > v + 1e-6)
    .length;
$("statswitch").onclick = (e) => {
  if (e.target.dataset.ls) {
    $("leadStat").value = e.target.dataset.ls;
    overview();
  }
};
function overview() {
  document
    .querySelectorAll("[data-ls]")
    .forEach((b) =>
      b.setAttribute("aria-pressed", b.dataset.ls === $("leadStat").value),
    );
  const t = teams[team],
    gs = gamesFor(team),
    stat = $("leadStat").value;
  const rows = t.players
    .map((p) => {
      const logs = gs.flatMap((g) =>
        g.box[sideOf(g)].filter((r) => String(r.pid) === p.id),
      );
      return { p, n: logs.length, v: d3.mean(logs, (r) => r[stat]) || 0 };
    })
    .sort((a, b) => b.v - a.v);
  $("leaders").innerHTML = rows
    .filter((r) => r.n)
    .slice(0, 4)
    .map(
      ({ p, n, v }) =>
        `<button data-card="${p.id}">${face(p)}<span><strong>${p.name}</strong><small>${p.pos} · ${n} games</small><i style="width:${(100 * v) / (rows[0].v || 1)}%"></i></span><b>${fmt(v)}</b></button>`,
    )
    .join("");
  const pools = [
    gs,
    gs.filter((g) => g.winner === team),
    gs.filter((g) => g.winner !== team),
  ];
  const rates = pools.map((pool) => {
    let stats = pool.map((g) => g.box.team[sideOf(g)]);
    return stats.length
      ? fmt(
          (100 * d3.sum(stats, (r) => r.ast)) /
            d3.sum(stats, (r) => +r.fg.split("-")[0]),
        ) + "%"
      : "—";
  });
  const ranks = ["ortg", "drtg"].map(
    (k, i) =>
      1 +
      Object.values(teams).filter((q) => (i ? q[k] < t[k] : q[k] > t[k]))
        .length,
  );
  $("identityStats").innerHTML = ranks
    .map(
      (r, i) =>
        `<div><small>${i ? "Defense" : "Offense"}</small><b>#${r}</b> / 30<div class="track"><em style="width:${(100 * (30 - r)) / 29}%"></em></div></div>`,
    )
    .join("");
  $("ball").innerHTML = pools
    .map(
      (pool, i) =>
        `<div><small>${["All games", "Wins", "Losses"][i]} · ${pool.length}</small><b>${rates[i]}</b></div>`,
    )
    .join("");
}
$("leadStat").onchange = overview;
const checksText = ([m, n]) =>
  [m, n]
    .map(
      (e) =>
        `<div><b>${e.abbr}</b> · Salary ${e.salOk ? "passes" : "blocked"} · ${e.postRoster} players ${e.rosOk ? (e.rosWarn ? "(refill needed)" : "✓") : "blocked"} · <strong class="${e.allOk && e.will === "yes" ? "mint" : "gold"}">${e.allOk ? { yes: "Interested", maybe: "Undecided", no: "Declines" }[e.will] : "Blocked"}</strong></div>`,
    )
    .join("");
let packageMode = false,
  cacheKey = "",
  deals = [];
const eligible = (t) => t.players.filter((p) => p.sal > 0 && !p.salEst);
function scan() {
  if (cacheKey === team) return;
  const t = teams[team],
    core = t.players
      .slice()
      .sort((a, b) => b.ovr - a.ovr || b.mpg - a.mpg)
      .slice(0, 2);
  const sets = (ps) =>
    ps.flatMap((p, i) => [[p], ...ps.slice(i + 1).map((q) => [p, q])]);
  function price(club, players) {
    return sets(players).map((group) => {
      const salary = d3.sum(group, (p) => p.sal);
      return {
        group,
        salary,
        limit: evaluateDeal.limit(club, salary, group.length),
      };
    });
  }
  const outs = price(
    t,
    eligible(t).filter((p) => !core.includes(p)),
  );
  deals = [];
  for (let other of Object.values(teams)) {
    if (other === t) continue;
    const ins = price(other, eligible(other));
    for (const outgoing of outs)
      for (const incoming of ins) {
        const a = outgoing.group,
          b = incoming.group;
        if (
          a.length !== b.length ||
          outgoing.salary > incoming.limit ||
          incoming.salary > outgoing.limit
        )
          continue;
        const [m, n] = evaluateDeal(a, b);
        if (
          !m.allOk ||
          !n.allOk ||
          m.dOvr < 0 ||
          m.dAttrs.outside <= 0 ||
          m.dAttrs.play <= 0 ||
          [m, n].some((e) => e.will === "no")
        )
          continue;
        deals.push({ a, b, m, n });
      }
  }
  cacheKey = team;
  $("protected").textContent =
    "Keeping " + core.map((p) => p.name).join(" & ") + " · top two by OVR";
}
let shortlist = null;
$("linked").onclick = () => {
  shortlist = pair();
  $("sizeDeal").value = "2";
  $("played").checked = $("keepBoards").checked = false;
  $("bothYes").checked = true;
  $("priority").value = "outside";
  packageMode = true;
  go("trade");
};
$("targetSet").onclick = () => {
  shortlist = null;
  packages();
};
function packages() {
  $("targetSet").hidden = !shortlist;
  if (shortlist)
    $("targetSet").textContent =
      "Includes " + shortlist.map((p) => p.name).join(" or ") + "  ×";

  scan();
  const k = $("priority").value;
  const list = deals
    .filter(
      ({ a, b, m, n }) =>
        (!shortlist || b.some((p) => shortlist.includes(p))) &&
        (!$("bothYes").checked || m.will === n.will) &&
        (!$("played").checked || [...a, ...b].every((p) => p.g >= 10)) &&
        (!$("keepBoards").checked || m.dAttrs.reb >= -3) &&
        (!$("sizeDeal").value || a.length === +$("sizeDeal").value),
    )
    .sort(
      (x, y) =>
        y.m.dAttrs[k] - x.m.dAttrs[k] ||
        y.m.dOvr - x.m.dOvr ||
        y.m.dAttrs.reb - x.m.dAttrs.reb,
    );
  $("countDeals").textContent =
    list.length + (list.length > 100 ? " matches · top 100" : " matches");
  $("proposal").replaceChildren(
    ...list
      .slice(0, 100)
      .map(({ a, b, m }, i) =>
        option(
          i,
          i +
            1 +
            " · " +
            b[0].team +
            " · " +
            b.map((p) => p.name).join(" + ") +
            "  /  " +
            signed(m.dAttrs[k]),
        ),
      ),
  );
  $("proposal").disabled = !list.length;
  const menu = $("proposal");
  $("proposal").onchange = () => {
    $("priorDeal").disabled = menu.selectedIndex <= 0;
    $("nextDeal").disabled = menu.selectedIndex >= menu.options.length - 1;
    displayDeal(list[+menu.value]);
  };
  for (const [id, step] of [
    ["priorDeal", -1],
    ["nextDeal", 1],
  ])
    $(id).onclick = () => {
      menu.selectedIndex += step;
      menu.onchange();
    };
  $("proposal").onchange();
}
function displayDeal(r) {
  const el = $("dealView");
  if (!r) {
    el.innerHTML =
      '<p>No package meets these constraints. We protect the two highest-rated players and require gains in both shooting and playmaking.</p><button id="relaxDeal">Reset package filters</button>';
    $("relaxDeal").onclick = () => {
      shortlist = null;
      $("sizeDeal").value = "";
      for (const id of ["bothYes", "played", "keepBoards"])
        $(id).checked = false;
      packages();
    };
    return;
  }
  const { a, b, m, n } = r,
    players = (arr) =>
      arr
        .map(
          (p) =>
            `<button data-card="${p.id}">${face(p)}<span>${p.name}<small>${p.pos} · ${p.g} GP · ${money(p.sal)}</small></span></button>`,
        )
        .join("");
  const teamsIn = [m, n];
  el.innerHTML = `<div id="exchange">${teamsIn.map((e, i) => `<div><small>${e.abbr} sends · ${money(e.outSal)}</small>${players(i ? b : a)}</div>`).join("")}</div>
 <div id="rulesLine">${checksText(teamsIn)}</div>
 <div class="notice" id="cost">${m.abbr} payroll ${delta(m.netSal)} · OVR ${signed(m.dOvr)} &nbsp; / &nbsp; ${n.abbr} payroll ${delta(n.netSal)} · OVR ${signed(n.dOvr)}. ${a
   .concat(b)
   .filter((p) => !p.g)
   .map(
     (p) =>
       '<b class="gold">' + p.name + " has 0 games. Model minutes only.</b>",
   )
   .join(" ")}</div>
 <details id="why"><summary>How did both teams qualify?</summary>${teamsIn.map((e) => `<p>${e.abbr} takes in ${money(e.inSal)} against a ${money(e.maxIn)} limit. Payroll after trade ${money(e.postPay)}. Net trade value ${signed(e.netTv)}.</p>`).join("")}TrueOVR estimates interest from roster needs, value, age, salary, team strength and star protection. These are model judgments, not real offers. No picks or full NBA eligibility checks.</details>
 <div class="row"><h2>Before and after</h2><select id="sideRank" aria-label="Inspect team">${teamsIn.map((e) => "<option>" + e.abbr + "</option>").join("")}</select></div>
 <div id="shift"></div><p class="notice">Ranks compare each scenario with the other 29 published ratings held fixed. T indicates a tie. Higher scores are better.</p>`;
  $("sideRank").onchange = () => {
    let e = teamsIn[$("sideRank").selectedIndex],
      t = teams[e.abbr];
    const badge = (k, v) =>
      (Object.values(teams).some((q) => q !== t && q.attrs[k] === v)
        ? "T"
        : "") +
      "#" +
      leagueRank(k, v, e.abbr);
    $("shift").innerHTML =
      "<div><small>Skill</small><small>Before</small><small>Rank · #30 → #1</small><small>After</small><small>Change</small></div>" +
      ["outside", "play", "reb", "rim", "inside", "perim"]
        .map((k) => {
          let v = t.attrs[k],
            d = e.dAttrs[k],
            z = +(v + d).toFixed(1),
            x = ((30 - leagueRank(k, v, e.abbr)) / 29) * 100,
            y = ((30 - leagueRank(k, z, e.abbr)) / 29) * 100;
          return `<div data-change="${k}"><b>${dims[k]}</b><span>${fmt(v)} <b>${badge(k, v)}</b></span><div class="track" style="--tone:${d >= 0 ? "var(--mint)" : "var(--gold)"}"><em style="left:${Math.min(x, y)}%;width:${Math.abs(x - y)}%"></em><i style="left:${x}%"></i><i style="left:${y}%"></i></div><span>${fmt(z)} <b>${badge(k, z)}</b></span><b class="${d >= 0 ? "mint" : "gold"}">${signed(d)}</b></div>`;
        })
        .join("");
  };
  $("sideRank").onchange();
}
function showPackages(on) {
  packageMode = on;
  tradeInput.placeholder = on
    ? "Find a player for a package or 1-for-1 trade"
    : "Search by player, team or abbreviation";
  $("packages").hidden = !on;
  $("single").hidden = on;
  $("switchDeals").textContent = on ? "Compare 1-for-1" : "Find packages";
  if (on) {
    $("scenario").textContent = teams[team].name + " / Package search";
    packages();
  } else renderTrade();
}
$("switchDeals").onclick = () => showPackages(!packageMode);
$("exploreDeals").onclick = () => {
  packageMode = true;
  shortlist = null;
  go("trade");
};
for (let id of ["priority", "played", "bothYes", "keepBoards", "sizeDeal"])
  $(id).onchange = packages;

let rankKey = "ovr",
  leaderData;
function renderLeague() {
  if (!leaderData) {
    const logs = d3.group(
      matches.flatMap((m) => [...m.box.home, ...m.box.away]),
      (r) => String(r.pid),
    );
    leaderData = everyone.flatMap((p) => {
      const rows = logs.get(p.id) || [];
      if (rows.length < 10) return [];
      const entry = { p, games: rows.length, ovr: +fmt(p.ovr) };
      for (const k of ["pts", "reb", "ast"])
        entry[k] = +fmt(d3.mean(rows, (r) => r[k]));
      return [entry];
    });
  }
  const labels = { ovr: "OVR", pts: "PTS", reb: "REB", ast: "AST" };
  document
    .querySelectorAll("[data-rank]")
    .forEach((b) => b.setAttribute("aria-pressed", b.dataset.rank === rankKey));
  const list = [...leaderData].sort(
    (a, b) =>
      b[rankKey] - a[rankKey] ||
      b.games - a.games ||
      a.p.name.localeCompare(b.p.name),
  );
  const rank = (k, v) => 1 + list.filter((r) => r[k] > v).length;
  const best = list[0][rankKey];
  const rows = list.filter((r) => rank(rankKey, r[rankKey]) <= 20);
  $("leaguePodium").innerHTML = rows
    .slice(0, 3)
    .map(
      ({ p, ...r }) =>
        `<button data-card="${p.id}">${face(p)}<small>#${rank(rankKey, r[rankKey])} · ${p.team}</small><strong>${p.name}</strong><b>${fmt(r[rankKey])}</b> ${labels[rankKey]}</button>`,
    )
    .join("");
  $("leagueCaption").textContent =
    "Top 20 of " +
    list.length +
    " · Per-game stats · OVR is a model rating, not an MVP vote. Select a player for six skills and game logs.";
  const cols = ["ovr", "pts", "reb", "ast"];
  $("leagueList").innerHTML =
    `<div class="leagueRow"><span>Rank</span><span>Player</span>${cols.map((k) => `<button data-rank="${k}" class="${k === rankKey ? "mint" : ""}">${labels[k]}${k === rankKey ? " ↓" : ""}</button>`).join("")}</div>` +
    rows
      .map(
        ({ p, ...r }) =>
          `<button class="leagueRow" data-card="${p.id}"><b>#${rank(rankKey, r[rankKey])}</b><span>${p.name}<small>${p.team} · ${r.games} GP · #${rank("ovr", r.ovr)} OVR</small></span>${cols.map((k) => `<b class="${k === rankKey ? "mint" : ""}">${fmt(r[k])}</b>`).join("")}<i style="width:${(100 * r[rankKey]) / best}%"></i></button>`,
      )
      .join("");
}
$("league").onclick = (e) => {
  const k = e.target.closest("[data-rank]")?.dataset.rank;
  if (k) {
    rankKey = k;
    renderLeague();
  }
};

// Use a fixed order and the pre-brush maximum so filtering cannot inflate a bar.
function teamCounts(rows, preview = false) {
  const root = $("teamCounts"),
    clubs = Object.keys(teams).sort();
  const count = d3.rollup(
    rows,
    (a) => a.length,
    (p) => p.team,
  );
  const upper = Math.max(
    1,
    ...d3
      .rollup(
        pool,
        (a) => a.length,
        (p) => p.team,
      )
      .values(),
  );
  if (!root.children.length) {
    root.innerHTML = clubs
      .map(
        (k) =>
          `<button type="button" data-group="${k}"><i></i><span>${k}</span></button>`,
      )
      .join("");
    for (const btn of root.children) {
      const k = btn.dataset.group;
      const members = () => shown.filter((p) => p.team === k);
      const reveal = () => {
        for (const node of $("plot").querySelectorAll(".point,.portrait")) {
          const group = node.classList.contains("portrait")
            ? node.parentNode
            : node;
          group.classList.toggle(
            "groupFade",
            player.get(node.dataset.pid).team !== k,
          );
        }
      };
      const reset = () => {
        root.parentNode
          .querySelectorAll(".groupFade")
          .forEach((n) => n.classList.remove("groupFade"));
        hide();
      };
      btn.onpointerenter = reveal;
      btn.onpointermove = (e) => {
        const group = members();
        tip(
          e,
          "<b>" +
            teams[k].name +
            " · " +
            group.length +
            "</b>" +
            group
              .slice(0, 4)
              .map((p) => p.name)
              .join("<br>") +
            (group.length > 4 ? "<br>+" + (group.length - 4) + " more" : "") +
            "<br>Click for best fit · Shift for B",
        );
      };
      btn.onfocus = reveal;
      btn.onpointerleave = btn.onblur = reset;
      btn.onclick = (e) => {
        reset();
        choose(members()[0], e.shiftKey);
      };
    }
  }
  $("countLabel").textContent =
    rows.length + " players · " + count.size + " teams";
  for (const btn of root.children) {
    const k = btn.dataset.group,
      n = count.get(k) || 0;
    btn.disabled = !n;
    btn.setAttribute(
      "aria-label",
      teams[k].name + ", " + n + " players. Select best fit.",
    );
    btn.className = preview
      ? ""
      : k === A?.team && k === B?.team
        ? "bothPicks"
        : k === A?.team
          ? "pickA"
          : k === B?.team
            ? "pickB"
            : "";
    btn.firstChild.style.height = (100 * n) / upper + "%";
    btn.firstChild.dataset.count = btn.firstChild.textContent = n || "";
  }
}

// Keep snapshots local to this document. The browser entry only needs its index.
const viewNames = {
  calendar: "Schedule",
  team: "Team",
  league: "Stats",
  scout: "Player search",
  trade: "Trade lab",
};
const routeViews = [];
let routeIndex = -1,
  restoring = false,
  beforeRoute;
const routeFields =
  "calendarTeam club leadStat rosterSort lens need pos cap gp mix axis xaxis mode search faces priority sizeDeal played bothYes keepBoards".split(
    " ",
  );
function captureView() {
  const values = {};
  for (const id of routeFields) {
    const el = $(id);
    values[id] = el.type === "checkbox" ? el.checked : el.value;
  }
  return {
    page,
    team,
    game,
    focus,
    skill,
    selectedDate,
    rankKey,
    lens,
    A,
    B,
    own,
    box,
    includeOwn,
    sort,
    direction,
    manualPair,
    packageMode,
    shortlist,
    savedSwap,
    values,
    scroll: scrollY,
    detail: document.querySelector(".gameSheet")?.dataset.match,
    root: document.querySelector(".gameSheet")?.dataset.root,
    proposal: $("proposal").value,
    side: $("sideRank")?.value,
    judge: $("judge")?.value,
    listTop: $("list").scrollTop,
  };
}
for (const event of ["click", "keydown"])
  document.addEventListener(
    event,
    () => {
      if (routeIndex < 0) return;
      const snapshot = captureView();
      beforeRoute = snapshot;
      setTimeout(() => {
        if (beforeRoute === snapshot) beforeRoute = null;
      });
    },
    true,
  );
function visitView(name) {
  if (!restoring) {
    if (routeIndex === -1) {
      routeIndex = 0;
      history.scrollRestoration = "manual";
      history.replaceState({ scout: 0 }, "");
    } else if (
      (name !== page ||
        (name === "team" && beforeRoute && beforeRoute.team !== team)) &&
      tour < 0
    ) {
      routeViews[routeIndex] = beforeRoute || captureView();
      routeViews.length = ++routeIndex;
      history.pushState({ scout: routeIndex }, "");
    }
  }
  const prev = routeViews[routeIndex - 1];
  $("returnView").hidden = !prev || tour >= 0;
  $("returnView").textContent = prev
    ? "← " +
      (prev.page === "team" ? prev.team + " report" : viewNames[prev.page])
    : "";
}
$("returnView").onclick = () => history.back();
window.addEventListener("popstate", (e) => {
  const next = e.state?.scout,
    v = routeViews[next];
  if (!v) return;
  routeViews[routeIndex] = captureView();
  routeIndex = next;
  restoring = true;
  try {
    $("modal").close();
    guide(-1);
    closeHits();
    closeGameSheet();
    ({
      team,
      game,
      focus,
      skill,
      selectedDate,
      rankKey,
      lens,
      A,
      B,
      own,
      box,
      includeOwn,
      sort,
      direction,
      manualPair,
      packageMode,
      shortlist,
      savedSwap,
    } = v);
    for (const [id, val] of Object.entries(v.values)) {
      const el = $(id);
      if (el.type === "checkbox") el.checked = val;
      else el.value = val;
    }
    go(v.page, false);
    if (page === "calendar" && v.detail) {
      const btn = [...$(v.root).querySelectorAll("[data-open]")].find(
        (el) => el.dataset.open === v.detail,
      );
      if (btn) expandGame(btn, false);
    }
    if (page === "trade") {
      for (const id of packageMode ? ["proposal", "sideRank"] : ["judge"]) {
        const val = id === "sideRank" ? v.side : v[id];
        if (val && $(id) && [...$(id).options].some((o) => o.value === val)) {
          $(id).value = val;
          $(id).onchange();
        }
      }
    }
    if (page === "scout") $("list").scrollTop = v.listTop;
    window.scrollTo(0, v.scroll);
  } finally {
    restoring = false;
  }
});
function go(name, top = true) {
  visitView(name);
  hide();
  page = name;
  for (let id of ["team", "league", "scout", "trade", "calendar"])
    $(id).hidden = id !== page;
  document.querySelectorAll("[data-page]").forEach((b) => {
    b.classList.toggle("active", b.dataset.page === page);
    b.setAttribute("aria-current", b.dataset.page === page ? "page" : "false");
  });
  if (page === "team") renderTeam();
  else if (page === "calendar") renderSchedule();
  else if (page === "league") renderLeague();
  else if (page === "scout") renderScout();
  else renderTrade();
  if (top) window.scrollTo(0, 0);
}
const steps = [
  [
    "One night in Dallas",
    "Aldama led Dallas with 23 against Philadelphia. Who leads over the whole season?",
  ],
  [
    "Meet the stars",
    "Flagg averages 25.8 points, Irving 19.4. Open Flagg’s card to compare last season’s 77.4 OVR with 100.9 through 25 games.",
  ],
  [
    "Look at the roster",
    "Flagg also leads in overall rating. Click a number in a row to inspect that player’s season trend.",
  ],
  [
    "Six team skills",
    "Rebounding ranks first, playmaking 26th and shooting last. Dallas also gave the ball away 18 times against Philadelphia.",
  ],
  [
    "Check the season",
    "Dallas went 5–7 when it had more turnovers, 10–4 with fewer. That is a clue, not a cause.",
  ],
  [
    "Search for shooters",
    "Look toward the upper left for strong shooters on smaller contracts. Hyland and Gillespie both rate highly in playmaking.",
  ],
  [
    "Two for two",
    "The Minnesota deal keeps both stars. Shooting reaches #17 but rebounding falls to tied #17. Lively has no games in this snapshot.",
  ],
  [
    "Require 10 games",
    "The Phoenix option lifts playmaking to #9 and keeps rebounding at #8. Rim defense falls to #24. Which would you choose?",
  ],
];
function guide(step) {
  let n = step;
  tour = n;
  $("tour").hidden = n < 0;
  if (n < 0) return;
  $("tour").innerHTML =
    "<strong>" +
    (n + 1) +
    " / 8 &nbsp; " +
    steps[n][0] +
    "</strong><div>" +
    steps[n][1] +
    "</div>" +
    (n ? '<button id="prev">Back</button>' : "") +
    '<button class="primary" id="next">' +
    (n === 7 ? "Finish" : "Next →") +
    '</button><button id="exit" aria-label="Exit demo">✕</button>';
  if (n) $("prev").onclick = () => guide(step - 1);
  $("exit").onclick = () => guide(-1);
  $("next").onclick = () => guide(step === 7 ? -1 : step + 1);
  if (n === 0) {
    $("calendarTeam").value = "";
    selectedDate = "2026-12-17";
    go("calendar");
    return;
  }

  setTeam("DAL");
  lens = n === 4 ? "tov" : "reb";
  if (n <= 4) {
    go("team");
    if (n > 1)
      $([null, null, "focus", "strength", "pattern"][n]).scrollIntoView({
        block: "center",
      });
    return;
  }
  filters(false, "outside");
  $("axis").value = "shooting";
  A = player.get("1630538");
  B = player.get("1631221");
  manualPair = true;
  if (n === 5) {
    go("scout");
    $("results").scrollIntoView({ block: "start" });
    window.scrollBy(0, -140);
    return;
  }
  packageMode = true;
  shortlist = pair();
  $("priority").value = "outside";
  $("sizeDeal").value = "2";
  $("bothYes").checked = true;
  $("played").checked = n === 7;
  $("keepBoards").checked = false;
  go("trade");
  $("shift").scrollIntoView({ block: "center" });
}
for (let [k, t] of Object.entries(teams)) $("club").add(option(k, t.name));
for (let k of keys) $("need").add(option(k, dims[k]));
for (let k of [...new Set(data.map((p) => p.pos))].sort())
  $("pos").add(option(k, k));
// Free exploration leaves the scripted demo so its claims never describe a different cohort.
function leaveGuide(e) {
  if (tour < 0 || e.target.closest("#tour,#demo,#info,#modal,#reset")) return;
  if (
    e.target.closest(
      "select,input,button,.point,.overlay,#sensitivity rect,#spark rect",
    )
  )
    guide(-1);
}
document.addEventListener("change", leaveGuide, true);
document.addEventListener("input", leaveGuide, true);
document.addEventListener("click", leaveGuide, true);
$("club").onchange = () => {
  setTeam($("club").value);
  go("team");
};
$("rosterSort").onchange = roster;
$("game").onchange = () => {
  game = seasonGames.find((m) => m.id === $("game").value);
  renderTeam();
};
$("schedule").onclick = () => {
  $("calendarTeam").value = team;
  selectedDate = game.day;
  go("calendar");
};
$("box").onclick = boxScore;
$("close").onclick = () => $("modal").close();
$("modal").onclick = (e) => {
  if (e.target !== $("modal")) return;
  let r = $("modal").getBoundingClientRect();
  if (
    e.clientX < r.left ||
    e.clientX > r.right ||
    e.clientY < r.top ||
    e.clientY > r.bottom
  )
    $("modal").close();
};
for (const [key, label] of Object.entries(lenses))
  $("lens").add(option(key, label));
$("lens").onchange = () => {
  lens = $("lens").value;
  seasonCheck();
};
$("goGame").onclick = () => $("gameTitle").scrollIntoView({ block: "center" });
$("budget").onclick = () => {
  filters(true, $("need").value);
  renderScout();
};
$("topPair").onclick = () => {
  manualPair = false;
  A = B = null;
  renderScout();
};
$("find").onclick = () => {
  filters(false, skill);
  go("scout");
};
$("demo").onclick = () => guide(0);
$("reset").onclick = () => {
  lens = "reb";
  guide(-1);
  $("rosterSort").value = "ovr";
  setTeam("DAL");
  go("team");
};
$("all").onclick = () => {
  filters(false);
  includeOwn = true;
  renderScout();
};
$("toTrade").onclick = () => {
  packageMode = false;
  go("trade");
};
$("back").onclick = () => go("scout");
$("search").oninput = () => list(false);
$("mode").onchange = () => skills(pair());
for (let id of ["cap", "mix", "pos", "need", "gp", "axis", "xaxis"])
  $(id).oninput = () => {
    box = null;
    if (["pos", "need", "gp", "cap"].includes(id) && !manualPair) A = B = null;
    if (id !== "mix") $("search").value = "";
    renderScout(false, id === "mix" || id === "axis");
  };
$("even").onclick = () => {
  $("mix").value = 50;
  $("mix").oninput();
};
$("faces").onchange = () => scatter();
$("unfilter").onclick = () => {
  box = null;
  $("need").value = $("pos").value = $("search").value = "";
  $("cap").value = 63;
  $("gp").value = 0;
  renderScout();
};
$("clear").onclick = () => {
  box = null;
  renderScout();
};
$("recover").onclick = () => {
  if (box) box = null;
  else filters(false);
  renderScout();
};
document.addEventListener("click", (e) => {
  let b = e.target.closest("button");
  if (!b) return;
  let d = b.dataset;
  if (d.page) {
    guide(-1);
    if (d.page === "calendar") {
      if (
        $("calendarTeam").value &&
        $("calendarTeam").value !== team &&
        page !== "calendar"
      )
        $("calendarTeam").value = "";
      if (page === "team") selectedDate = game.day;
    }
    if (d.page === "trade" && savedSwap) [A, B] = savedSwap;
    go(d.page);
  }
  if (d.game) {
    $("modal").close();
    game = seasonGames.find((m) => m.id === d.game);
    renderTeam();
  }
  if (d.focus) {
    let was = $("modal").open;
    $("modal").close();
    focus = player.get(d.focus);
    roster();
    profile();
    if (!was && (e.target.closest(".person") || !e.detail))
      playerCard(focus.id);
    if (was) $("focus").scrollIntoView({ block: "center" });
  }
  if (d.sort) {
    direction = sort === d.sort ? -direction : -1;
    sort = d.sort;
    list(false);
  }
});
$("info").onclick = () =>
  modal(
    "How Scout Lab works",
    `
<h3>From the last game to the next roster</h3><p>Start on Schedule. Pick a matchup, switch sides by clicking the opponent logo, then open a player card from the roster or box score. Choose a team by clicking its name. Compare a game with season-long strengths. Select a skill and choose Find players. Click a dot for A or Shift-click for B. Search candidates by name or team. Portraits prioritize A and B, then estimated total minutes (games × MPG) where space permits. Drag a rectangle to zoom. Team bars count matching players on a fixed scale during a brush. Hover to isolate a team, then click to pick its highest fit score or Shift-click for B. Clear zoom preserves filters. Clear filters removes the salary, skill, games and position limits. Trade lab runs two separate swaps.</p>
<h3>Comparing games</h3><p>Each bar compares one team with its opponent. Counts above zero mean more, including turnovers. Color shows the result. The three records split all completed games by the sign of that difference. These are descriptive associations, not causes. The $15M guard preset is an illustrative budget and keeps your selected skill.</p>
<h3>Schedule and forecasts</h3><p>Dates use Eastern time. This trial snapshot contains 398 final scores and 832 scheduled games. The 26 published TrueOVR forecasts show projected points and win probability. For other games we compare the two records using smoothed odds (wins + 1) / (losses + 1). Each team's probability is its odds divided by the sum of both teams’ odds. These estimates ignore injuries, venue and future form. They are not live scores.</p>
<h3>From a player to a lineup</h3><p>Overall rating (OVR) combines individual skills, defense, estimated on-court impact, playing time and availability. It is not a percentage or a count of wins. Player cards compare published <a href="https://trueovr.com/2025-26.html" target="_blank" rel="noopener">2025–26 ratings</a> with this season so far where names match and games are available. Sample sizes differ.</p><p>The TrueOVR lineup model is a Transformer trained on five NBA seasons of lineup scoring margins. It samples five-player units against the other 29 teams. The offline app uses published outputs. The six scouting dimensions summarize player skills with rotation weights, separate from simulated game outcomes. Search uses player-page ratings, while trade simulations use the trade model's rotation inputs.</p><h3>Ratings and samples</h3><p>TrueOVR v0.3.0, 2026–27 through Dec 17. The snapshot spans 30 teams, 398 completed games and 496 players. The shortlist uses 427 players with positive salary data matched across the player and trade pages. 68 estimated salaries and one unmatched profile are excluded. The roster displays this season’s minutes from player profiles. The rotation simulation uses separate model minutes from the trade page, including estimates for players with no appearances. Missing history is not filled in.</p>
<h3>How to read the charts</h3><p>Each Team strengths row ranks teams within that skill. The left edge is #30, the right edge is #1. The dashed line is halfway between #15 and #16. Green marks the top ten, gold the bottom ten. Hover for the original rating and league mean. Rank is one plus the number of teams strictly above the selected team. Click a skill to target its top quartile. Player percentiles count all lower scores plus half of ties, divided by 427. This reference stays fixed as you filter. The radar rings mark 25-point intervals.</p>
<h3>Fit and the crossover</h3><p>Fit = offense × (1 − defense weight) + defense × defense weight. The two lines cross where the weighted scores are equal. This is a preference test, not a win forecast. Overall rating (OVR) is the source model’s separate estimate. Salary is annual USD. GP = games played; MPG = minutes per game. Small samples and rounded inputs can affect rankings.</p>
<h3>Trade assumptions</h3><p>Each swap reorders the roster by OVR, breaking ties by minutes. The top ten with at least four minutes per game receive 34, 32, 30, 28, 26, 22, 20, 18, 16 and 14 minutes. Changes compare weighted averages computed from the same rounded inputs. Trade value is the source model’s talent, age and contract estimate. Salary change is incoming minus outgoing. Manual swaps compare two separate trades. Package search protects the two highest overall ratings and scans one-for-one and two-for-two trades with non-estimated salaries. It uses the TrueOVR snapshot’s salary limits, apron rules, roster size and interest model. Package changes use the published baseline and rounded model scores. No picks, full eligibility checks, or actual offers. Rankings use fixed peers. Offense and defense rank published ORTG and DRTG, lower is better for defense. Per-game leaders use appearances for this club. Assisted field goals are assists divided by made shots from the field.</p>
<h3>Sources · links require internet</h3><p><a href="https://trueovr.com/" target="_blank" rel="noopener">TrueOVR ratings</a> · <a href="https://trueovr.com/games/" target="_blank" rel="noopener">Game logs</a> · <a href="https://trueovr.com/trade/" target="_blank" rel="noopener">Trade model</a>. Photos and team marks from NBA CDN. Built with D3 v7, Barlow and Righteous.</p>`,
  );
window.addEventListener("scroll", hide, { passive: true });
window.addEventListener("keydown", (e) => {
  if (e.key === "Escape") hide();
});
let resizeTimer;
window.addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => {
    if (page === "team") renderTeam();
    else if (page === "calendar") renderSchedule();
    else if (page === "scout" && A) {
      scatter();
      skills(pair());
      sensitivity(pair());
      historyChart(pair(), "trend", "histNote");
    } else if (page === "trade") {
      if (packageMode) return;
      let k = $("judge")?.value;
      renderTrade();
      if (k && $("judge")) {
        $("judge").value = k;
        $("judge").onchange();
      }
    }
  }, 90);
});
setTeam("DAL");
go("calendar");
document.fonts.ready.then(() => {
  if (page === "team") renderTeam();
});
