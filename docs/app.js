"use strict";
const $ = (id) => document.getElementById(id);
const fmt = (n) =>
  n == null ? "—" : n.toLocaleString("ru-RU", { maximumFractionDigits: 1 });
const pct = (n, total) => (total ? fmt((n * 100) / total) + "%" : "—");
const rub = (n) => (n == null ? "не указана" : fmt(n) + " ₽");
const esc = (s) =>
  String(s).replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const date = (s) => s.split("-").reverse().join(".");
const norm = (s) => s.toLowerCase().replaceAll("ё", "е");
const link = (url, title) =>
  '<a target="_blank" rel="noopener" href="' +
  esc(url) +
  '">' +
  esc(title) +
  " ↗</a>";
const osm = (id) =>
  "https://www.openstreetmap.org/" +
  (id[0] === "n" ? "node" : "way") +
  "/" +
  id.slice(1);
const groups = (a, key) => {
  const g = new Map();
  for (const x of a) {
    const k = key(x);
    if (!g.has(k)) g.set(k, []);
    g.get(k).push(x);
  }
  return [...g];
};
function median(a) {
  const rates = a
      .map((j) => j.pay)
      .filter(Boolean)
      .sort((a, b) => a - b),
    n = rates.length;
  return n ? (rates[n >> 1] + rates[(n - 1) >> 1]) / 2 : null;
}
function options(el, items, first) {
  const prev = el.value;
  el.replaceChildren(
    new Option(first, ""),
    ...items.map((t) => new Option(t, t)),
  );
  if (items.includes(prev)) el.value = prev;
}
const { objects: O, places, labels, meta } = D;
const map = L.map("map", {
  zoomControl: false,
  zoomSnap: 0.25,
  minZoom: 5,
  maxZoom: 18,
  preferCanvas: true,
  scrollWheelZoom: false,
  zoomAnimation: false,
  fadeAnimation: false,
  markerZoomAnimation: false,
});
const border = L.geoJSON(D.border, {
  color: "#548778",
  weight: 1.6,
  fillColor: "#fafbf3",
  fillOpacity: 1,
  interactive: false,
}).addTo(map);
const home = () =>
  map.fitBounds(border.getBounds(), {
    paddingTopLeft: [16, 68],
    paddingBottomRight: [16, 48],
    animate: false,
  });
home();
L.control.zoom({ position: "topright" }).addTo(map);
map.attributionControl
  .setPrefix(link("https://leafletjs.com", "Leaflet"))
  .addAttribution(link("https://osm.org/copyright", "© OSM"));
for (const k of [0, 1])
  L.polyline(
    D.roads.filter((a) => a[0] === k).map((a) => a[1]),
    { color: k ? "#94ccea" : "#e0cba6", weight: k ? 2 : 1, interactive: false },
  ).addTo(map);
map.createPane("streets").style.zIndex = 410;
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  minZoom: 10,
  maxZoom: 18,
  pane: "streets",
  opacity: 0.93,
}).addTo(map);
const pair = L.layerGroup().addTo(map);
map.createPane("pair").style.zIndex = 490;
map.on("popupclose", () => pair.clearLayers());
const markers = L.layerGroup().addTo(map),
  city = $("city"),
  q = $("query"),
  profession = $("profession");
const tabs = [...document.querySelectorAll(".tabs button")];
const colors = ["#356ddd", "#8b5bd1", "#05956f", "#cc427f", "#e48925"];
const payColors = ["#417bbe", "#128367", "#c6661c", "#75838c"];
const band = (p) => (p == null ? 3 : p < 45000 ? 0 : p < 70000 ? 1 : 2);
let mode = 0,
  sample = D.sets[0],
  J = sample.jobs,
  rows = [],
  checks = [],
  byObject = new Map();
const point = (x) =>
  mode
    ? mode === 2
      ? places[x.city]
      : x.point || places[x.city]
    : x.slice(2, 4);
const category = (x) => (mode ? band(x.pay) : x[0]);
function setup(next, reset = false) {
  mode = next;
  tabs.forEach((b, i) => {
    b.classList.toggle("on", i === mode);
    b.setAttribute("aria-pressed", String(i === mode));
  });
  if (reset) {
    q.value = "";
    city.value = "";
    profession.value = "";
  }
  options(
    city,
    Object.keys(mode ? sample.cities : D.zones).sort((a, b) =>
      a.localeCompare(b, "ru"),
    ),
    "Весь Татарстан",
  );
  q.placeholder = mode ? "Должность, компания, адрес" : "Название или адрес";
  profession.hidden = !mode;
  options(
    profession,
    [...new Set(J.map((j) => j.category))].sort(),
    "Все профессии",
  );
  const names = mode
    ? ["Менее 45 тыс. ₽", "45–69,9 тыс. ₽", "От 70 тыс. ₽", "Без ставки"]
    : labels;
  $("layers").innerHTML = names
    .map(
      (n, i) =>
        '<label class="layer"><input type="checkbox" checked><em style="background:' +
        (mode ? payColors : colors)[i] +
        '"></em>' +
        esc(n) +
        "<span></span></label>",
    )
    .join("");
  checks = [...$("layers").querySelectorAll("input")];
  checks.forEach((b) => (b.onchange = () => filter(false)));
  $("hint").textContent = [
    "Объект относится к ближайшему центру в пределах " +
      meta.zoneKm +
      " км. Вне зон показываем остальные точки.",
    "Если дом не определён однозначно, отметка указывает на центр города.",
    "Медиана нижней границы по выбранным объявлениям с положительной ставкой. Пустые значения пропускаются.",
    "Один дом и похожее название в пределах " +
      meta.matchM +
      " м. Каждая связь требует проверки.",
  ][mode];
  $("legend").textContent = [
    "Число в круге · группа объектов",
    "Дом или центр города · число объявлений",
    "Медиана «от» · тыс. ₽ по городам",
    "Совпадение названия и близость к дому",
  ][mode];
  filter(true);
}
function filter(fit) {
  map.closePopup();
  const search = norm(q.value.trim());
  const candidates = (mode ? J : O).filter(
    (x) =>
      (!city.value || city.value === (mode ? x.city : x[7])) &&
      (mode !== 3 || x.matches.length) &&
      (!mode || !profession.value || x.category === profession.value) &&
      norm(
        (mode
          ? [x.city, x.title, x.company, x.address, x.id]
          : [x[1], x[4], x[5], x[7]]
        ).join(" "),
      ).includes(search),
  );
  checks.forEach(
    (b, i) =>
      (b.parentNode.lastChild.textContent = fmt(
        candidates.filter((x) => category(x) === i).length,
      )),
  );
  rows = candidates.filter((x) => checks[category(x)].checked);
  if (fit) {
    if (!city.value && !search) home();
    else if (rows.length)
      map.fitBounds(rows.map(point), {
        paddingTopLeft: [36, 80],
        paddingBottomRight: [36, 60],
        maxZoom: 13,
        animate: false,
      });
  }
  $("total").textContent = rows.length
    ? [
        "Каталог объектов",
        "Список вакансий",
        "Ставки в выборке",
        "Возможные связи",
      ][mode] +
      " · " +
      fmt(rows.length)
    : "Ничего не найдено · измените фильтры";
  $("list").replaceChildren();
  more(0);
  draw();
}
function vacancy(x) {
  const anchor = x.house
    ? link(osm(x.house), "Дом OSM")
    : "Условный центр города";
  return (
    "<b>" +
    esc(x.title) +
    "</b><br>" +
    esc(x.company) +
    " · " +
    (x.pay ? "от " + rub(x.pay) : "ставка не указана") +
    "<br>" +
    esc(x.address) +
    "<br>" +
    date(x.date) +
    " · " +
    link(x.url, sample.history ? "Список города" : "Объявление") +
    "<br>" +
    anchor +
    " · " +
    esc(x.status) +
    x.matches
      .map(
        (m) =>
          "<hr>" +
          link(osm(m.osm), m.name) +
          " · " +
          fmt(m.distance) +
          " м<br>" +
          esc(m.address || "У объекта нет адреса") +
          "<br>Связь требует проверки",
      )
      .join("")
  );
}
function card(x) {
  if (mode) return vacancy(x);
  const bank = D.banks[x[5]],
    possible = byObject.get(x[5]) || [];
  return (
    "<b>" +
    esc(x[1] || "Без названия") +
    "</b><br>" +
    labels[x[0]] +
    " · " +
    esc(x[7]) +
    "<br>" +
    esc(x[4] || "Адрес не указан") +
    "<br>" +
    x[2] +
    ", " +
    x[3] +
    " · " +
    link(osm(x[5]), "OSM") +
    (bank
      ? "<hr>" +
        link("https://www.cbr.ru/finorg/foinfo/?ogrn=" + bank.ogrn, bank.name) +
        "<br>Сверено по организации. Отделение не проверено."
      : "") +
    (possible.length
      ? "<hr><b>Возможные вакансии · " +
        possible.length +
        "</b><br>" +
        possible.map(vacancy).join("<hr>")
      : "")
  );
}
function popup(p, g) {
  let head = "";
  map.closePopup();
  if (mode === 3 && g[0].matches.length) {
    for (const x of g)
      for (const m of x.matches) {
        const o = O.find((o) => o[5] === m.osm),
          pt = o.slice(2, 4);
        L.polyline([x.point, pt], {
          color: "#ac5018",
          weight: 4,
          dashArray: "4 3",
          pane: "pair",
          interactive: false,
        }).addTo(pair);
        L.circleMarker(pt, {
          radius: 8,
          color: "white",
          fillColor: "#ac5018",
          fillOpacity: 1,
          pane: "pair",
          interactive: false,
        }).addTo(pair);
      }
  }
  if (mode) {
    const cities = [...new Set(g.map((x) => x.city))].join(", ");
    head =
      "<b>" +
      esc(cities) +
      " · " +
      g.length +
      " объявл." +
      (median(g) ? " · медиана " + rub(median(g)) : "") +
      "</b><hr>";
  }
  L.popup({
    maxWidth: Math.min(310, $("map").clientWidth - 80),
    autoPanPaddingTopLeft: [10, 68],
  })
    .setLatLng(p)
    .setContent(head + g.map(card).join("<hr>"))
    .openOn(map);
}
function showOne(x) {
  const p = point(x);
  map.setView(p, mode && (mode === 2 || !x.point) ? 10 : mode === 3 ? 18 : 16, {
    animate: false,
  });
  popup(p, [x]);
  $("canvas").scrollIntoView({ block: "center" });
}
function more(n) {
  for (const x of rows.slice(n, n + 60)) {
    const b = document.createElement("button");
    b.textContent = (
      mode
        ? [
            x.city,
            x.title,
            x.company,
            x.pay ? "от " + rub(x.pay) : "без ставки",
            x.status,
          ]
        : [x[1] || "Без названия", labels[x[0]], x[7], x[4]]
    )
      .filter(Boolean)
      .join(" · ");
    b.onclick = () => showOne(x);
    $("list").append(b);
  }
  if (rows.length > n + 60) {
    const b = document.createElement("button");
    b.textContent = "Показать ещё";
    b.onclick = () => {
      b.remove();
      more(n + 60);
    };
    $("list").append(b);
  }
}
function draw() {
  markers.clearLayers();
  const z = map.getZoom(),
    size = z < 9 ? 65 : z < 13 ? 46 : 32;
  const occupied = [];
  let batches = groups(rows, (x) => {
    if (mode === 2 || (mode && !x.point)) return x.city;
    const p = map.project(point(x), z);
    return [Math.round(p.x / size), Math.round(p.y / size)].join();
  });
  if (z < 11 && mode !== 2) {
    const merged = [];
    for (const [, g] of batches.sort((a, b) => b[1].length - a[1].length)) {
      const center = map.project(point(g[0])),
        m = merged.find((x) => center.distanceTo(x[0]) < 55);
      if (m) m[1].push(...g);
      else merged.push([center, g]);
    }
    batches = merged;
  }
  for (const [, g] of batches) {
    let p = [0, 1].map(
      (i) => g.reduce((s, x) => s + point(x)[i], 0) / g.length,
    );
    if (!map.getBounds().pad(0.15).contains(p)) continue;
    if (z < 11 && mode !== 2 && g.length > 1)
      p = point(
        g.reduce((a, b) =>
          map.distance(point(a), p) < map.distance(point(b), p) ? a : b,
        ),
      );
    const multi = g.length > 1,
      r =
        mode === 2
          ? 47
          : multi
            ? Math.min(54, 27 + Math.log(g.length) * 3)
            : 16;
    const amount = mode ? median(g) : null;
    const col = mode
      ? payColors[band(amount)]
      : multi
        ? "#076958"
        : colors[g[0][0]];
    const count =
      mode === 2
        ? amount
          ? fmt(amount / 1000)
          : "—"
        : multi
          ? fmt(g.length)
          : "";
    const cp = map.latLngToContainerPoint(p);
    occupied.push([cp.x - r / 2, cp.y - r / 2, cp.x + r / 2, cp.y + r / 2]);
    const icon = L.divIcon({
      className: "",
      iconSize: [r, r],
      html:
        '<div class="cluster" style="background:' +
        col +
        ";width:" +
        r +
        "px;height:" +
        r +
        'px">' +
        count +
        "</div>",
    });
    L.marker(p, {
      icon,
      title: mode
        ? [...new Set(g.map((x) => x.city))].join(", ")
        : multi
          ? g.length + " объектов"
          : g[0][1],
    })
      .on("click", () => {
        if (
          multi &&
          mode !== 2 &&
          z < 18 &&
          g.some((x) => map.distance(point(x), p) > 1)
        )
          map.setView(p, Math.min(18, z + 2));
        else popup(p, g);
      })
      .addTo(markers);
  }
  if (z < 10) {
    const towns =
      z > 8
        ? Object.keys(places)
        : [
            "Казань",
            "Набережные Челны",
            "Альметьевск",
            "Бугульма",
            "Чистополь",
            "Буинск",
            "Арск",
            "Агрыз",
            "Нижнекамск",
          ];
    for (const c of towns) {
      if (c.length > 20) continue;
      const p = places[c],
        cp = map.latLngToContainerPoint(p),
        w = c.length * 7 + 6;
      for (const [x, y] of [
        [-w / 2, 29],
        [-w / 2, -44],
        [32, -8],
        [-w - 32, -8],
      ]) {
        const l = cp.x + x,
          t = cp.y + y;
        if (
          l < 1 ||
          l + w > map.getSize().x ||
          t < 55 ||
          t + 15 > map.getSize().y - 42 ||
          occupied.some(
            ([a, b, r, d]) => l < r && l + w > a && t < d && t + 16 > b,
          )
        )
          continue;
        occupied.push([l, t, l + w, t + 16]);
        L.marker(p, {
          interactive: false,
          keyboard: false,
          icon: L.divIcon({
            className: "place",
            html: esc(c),
            iconAnchor: [-x, -y],
          }),
        }).addTo(markers);
        break;
      }
    }
  }
}
const paths = [
  "M3 21V7l9-4v18m0-12h9v12M6 10h2m-2 4h2m8-1h2m-2 4h2M1 21h22",
  "M3 7h18v14H3zM8 7V3h8v4M3 12l9 2 9-2",
  "M7 21V3h6a5 5 0 0 1 0 10H4m0 4h12",
  "M8 12h8M9 6H7a6 6 0 000 12h2M15 6h2a6 6 0 010 12h-2",
];
function metrics(a, icons = false) {
  return a
    .map(
      ([name, value], i) =>
        '<div class="metric">' +
        (icons
          ? '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="' +
            paths[i] +
            '"/></svg>'
          : "") +
        "<span>" +
        esc(name) +
        "</span><b>" +
        esc(value) +
        "</b></div>",
    )
    .join("");
}
function table(headers, a) {
  return (
    "<table><thead><tr>" +
    headers.map((h) => "<th>" + esc(h) + "</th>").join("") +
    "</tr></thead><tbody>" +
    a
      .map(
        (r) =>
          "<tr>" + r.map((v) => "<td>" + esc(v) + "</td>").join("") + "</tr>",
      )
      .join("") +
    "</tbody></table>"
  );
}
function graph(title, a, unit = "") {
  const max = Math.max(1, ...a.map((x) => x[1]));
  return (
    "<article><strong>" +
    esc(title) +
    "</strong>" +
    a
      .map(
        ([name, v]) =>
          "<div>" +
          esc(name) +
          "<b>" +
          fmt(v) +
          unit +
          '</b></div><i style="width:' +
          (100 * v) / max +
          '%"></i>',
      )
      .join("") +
    "</article>"
  );
}
function render() {
  J = sample.jobs;
  byObject = new Map();
  for (const j of J)
    for (const m of j.matches) {
      if (!byObject.has(m.osm)) byObject.set(m.osm, []);
      byObject.get(m.osm).push(j);
    }
  const s = sample.summary,
    cs = Object.entries(sample.cities).sort((a, b) => b[1].n - a[1].n);
  const ranks = (k) =>
    groups(J, (x) => x[k])
      .map(([k, a]) => [k, a.length])
      .sort((a, b) => b[1] - a[1])
      .slice(0, 6);
  $("subtitle").textContent =
    "География предприятий · найм в " +
    cs.length +
    " городах выборки · OSM от " +
    date(meta.osmDate);
  $("metrics").innerHTML = metrics(
    [
      ["Объекты на карте", fmt(O.length)],
      ["Вакансии в выборке", fmt(s.n)],
      ["Медиана ставки «от»", rub(s.median)],
      ["Возможные связи", fmt(s.matched)],
    ],
    true,
  );
  $("note").textContent =
    "Публикации с " +
    date(J.at(-1).date) +
    " по " +
    date(J[0].date) +
    ". Указано " +
    fmt(s.paid) +
    " положительных ставок. Среднее «от» — " +
    rub(s.mean) +
    ". Показатели ниже описывают всю выбранную выгрузку. Фильтры над картой действуют на карту и каталог.";
  $("labor").innerHTML =
    graph("Работодатели · объявления", ranks("company")) +
    graph("Группы профессий · по заголовку", ranks("category")) +
    graph("Должности · точные названия", ranks("title")) +
    graph(
      "Медиана «от» · от 10 ставок",
      cs
        .filter(([, a]) => a.paid >= 10)
        .sort((a, b) => b[1].median - a[1].median)
        .slice(0, 6)
        .map(([k, a]) => [k, a.median]),
      " ₽",
    );
  $("cities").innerHTML = table(
    ["Город", "Объявления", "Ставки", "Медиана «от»", "Один дом", "Кандидаты"],
    cs.map(([k, a]) => [k, a.n, a.paid, rub(a.median), a.geo, a.matched]),
  );
  $("funnel").innerHTML = metrics([
    ["Собрано строк", fmt(sample.raw)],
    ["После отбора", fmt(s.n)],
    ["Найден один дом", fmt(s.geo)],
    ["Кандидаты", fmt(s.matched)],
  ]);
  $("reasons").textContent =
    "Отложено при отборе — " +
    Object.entries(sample.excluded)
      .map(([k, n]) => k + " (" + n + ")")
      .join(", ") +
    ". Для " +
    pct(s.geo, s.n) +
    " строк после отбора найден один дом. Остальные причины показаны в методике.";
  $("examples").replaceChildren();
  const candidates = J.filter((x) => x.matches.length).sort(
    (a, b) => a.matches[0].distance - b.matches[0].distance,
  );
  const examples = groups(candidates, (x) => x.company)
    .slice(0, 2)
    .map(([, g]) => g[0]);
  for (const x of examples) {
    const box = document.createElement("article");
    box.innerHTML =
      "<strong>" +
      esc(x.matches[0].name) +
      " · " +
      esc(x.city) +
      "</strong><p>" +
      esc(x.title) +
      " · " +
      (x.pay ? "от " + rub(x.pay) : "без ставки") +
      "<br>Между домом и объектом " +
      fmt(x.matches[0].distance) +
      " м</p><button>Показать связь на карте ↗</button>";
    box.querySelector("button").onclick = () => {
      setup(3, true);
      showOne(x);
    };
    $("examples").append(box);
  }
  const nb = O.filter((o) => o[0] === 0).length;
  $("banknote").textContent =
    "У " +
    fmt(O.filter((o) => o[4]).length) +
    " из " +
    fmt(O.length) +
    " объектов заполнена хотя бы часть адреса. Для " +
    Object.keys(D.banks).length +
    " из " +
    nb +
    " банковских точек найдено соответствие в реестре ЦБ по организации. Наличие отделения по этому адресу отдельно не проверялось.";
  const zones = Object.entries(D.zones);
  $("zones").innerHTML = table(
    ["Зона", "Объекты", "С названием", "С адресом", ...labels],
    zones.map(([k, a]) => [
      k,
      fmt(a.n),
      pct(a.named, a.n),
      pct(a.address, a.n),
      ...a.counts.map(fmt),
    ]),
  );
  $("method").innerHTML =
    "<p>Городские зоны построены по ближайшему центру в пределах " +
    meta.zoneKm +
    " км. Дома сопоставляются по улице и номеру в радиусе " +
    meta.houseKm +
    " км. В индексе " +
    fmt(meta.houses) +
    " адресов. Охват показывает заполненность данных OSM. Доля всех реальных предприятий в регионе неизвестна.</p>" +
    table(["Результат по вакансии", "Строки"], Object.entries(sample.status)) +
    "<p>Группы профессий определены по ключевым словам. Нулевые ставки пропущены при расчёте зарплат. В автоматическом сборе часть сочетаний должностей и торговых сетей отмечена для ручной проверки. Географические совпадения всегда предварительные.</p>";
  $("graphs").innerHTML =
    graph(
      "Доля в ВРП · 2025",
      [
        ["Обработка", 20.9],
        ["Добыча", 19],
        ["Торговля", 9.7],
        ["Строительство", 7],
        ["Транспорт и хранение", 5.8],
        ["Сельское хозяйство", 4.1],
      ],
      "%",
    ) +
    graph(
      "Объекты в городских зонах",
      zones
        .filter(([k]) => k !== "Вне зон")
        .slice(0, 6)
        .map(([k, v]) => [k, v.n]),
    );
  $("sourceinfo").textContent =
    (sample.history
      ? "Архив собран по поисковой выдаче. Ссылки ведут на городские списки. "
      : "Собрано до " +
        meta.pages +
        " стр. на город, всего " +
        meta.sourcePages +
        " стр. Ссылки ведут на объявления. ") +
    "Срезы получены разными методами. Разница между ними не измеряет динамику рынка. CSV открывается в Excel. Карта региона работает без сети, для уличной подложки нужен интернет.";
  const suffix = sample.history ? "-archive" : "";
  $("downloads").innerHTML =
    [
      ["objects", "Объекты"],
      ["jobs" + suffix, "Вакансии"],
      ["matches" + suffix, "Связи"],
      ["excluded" + suffix, "Отложенные строки"],
      ["zones", "Зоны"],
      ["banks", "Банки"],
    ]
      .map(([f, t]) => '<a download href="' + f + '.csv">' + t + " ↓</a>")
      .join("") + '<a href="metrics.json">Сводка JSON</a>';
}
D.sets.forEach((s, i) =>
  $("snapshot").add(
    new Option((s.history ? "Архив" : "Автосбор") + " · " + date(s.asof), i),
  ),
);
$("snapshot").onchange = () => {
  sample = D.sets[+$("snapshot").value];
  render();
  setup(mode, true);
};
tabs.forEach((b, i) => (b.onclick = () => setup(i)));
city.onchange = q.oninput = profession.onchange = () => filter(true);
$("reset").onclick = () => setup(mode, true);
$("home").onclick = home;
map
  .on("moveend", draw)
  .on("focus", () => map.scrollWheelZoom.enable())
  .on("blur", () => map.scrollWheelZoom.disable());
render();
setup(0, true);
