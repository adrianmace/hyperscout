const $ = selector => document.querySelector(selector);
const paths = {
  server: "M5 3H19Q21 3 21 5V9Q21 11 19 11H5Q3 11 3 9V5Q3 3 5 3ZM5 13H19Q21 13 21 15V19Q21 21 19 21H5Q3 21 3 19V15Q3 13 5 13ZM7 7H8M7 17H8",
  plus: "M5 12H19M12 5V19",
  check: "M22 12A10 10 0 1 1 12 2Q15 2 17 3M8 11L12 15L22 5",
  clock: "M22 12A10 10 0 1 1 2 12A10 10 0 1 1 22 12M12 6V12L16 14",
  search: "M18 10A8 8 0 1 1 2 10A8 8 0 1 1 18 10M16 16L22 22",
  filter: "M3 6H21M6 12H18M10 18H14",
  refresh: "M21 4V10H15M3 20V14H9M21 10A9 9 0 0 0 4 8M3 14A9 9 0 0 0 20 16"
};
document.querySelectorAll("i").forEach(icon => {
  icon.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[icon.dataset.icon]}"/></svg>`;
});

const dialog = $("dialog"), form = $("form"), fields = form.elements;
let servers = [], failed = false, toastTimer, pendingRequest;

function notify(message) {
  $("#toast").textContent = message;
  $("#toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $("#toast").hidden = true, 3000);
}

function element(tag, text, className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = className;
  return node;
}

function resetFilters() {
  $("#query").value = "";
  $("#filter").selectedIndex = 0;
  render();
}

const serverName = s => s.name || (s.installed ? "Unknown server" : "Unsynced server");
const statusLabel = s => s.channel ? "Configured" : "Pending setup";
const columns = [
  {label: "Server", value: serverName},
  {label: "Destination channel", value: s => s.channel},
  {label: "Status", value: statusLabel},
  {label: "Last post", value: s => s.last, newestFirst: true}
];
const collator = new Intl.Collator(undefined, {numeric: true, sensitivity: "base"});
let sortColumn = columns[0], descending = false;

function compareServers(a, b) {
  const left = sortColumn.value(a), right = sortColumn.value(b);
  // Keep missing channels and timestamps last in either direction.
  if (!left || !right) return Number(Boolean(right)) - Number(Boolean(left));
  return collator.compare(left, right) * (descending ? -1 : 1);
}

const sort = $("#sort");
function setSort(column, reverse) {
  sortColumn = column;
  descending = reverse;
  sort.value = column.label;
  updateHeaders();
  render();
}

sort.onchange = () => {
  const column = columns.find(item => item.label === sort.value);
  setSort(column, !!column.newestFirst);
};
$("#direction").onclick = () => setSort(sortColumn, !descending);

function updateHeaders() {
  const direction = descending ? "descending" : "ascending";
  $("#direction").textContent = descending ? "Desc ↓" : "Asc ↑";
  $("#direction").setAttribute("aria-label", `Sorted ${direction}. Reverse order`);
  columns.forEach(column => {
    const active = sortColumn === column;
    column.arrow.textContent = active ? (descending ? "↓" : "↑") : "↕";
    column.button.classList.toggle("active", active);
    column.button.setAttribute("aria-label", active
      ? `${column.label}, sorted ${direction}. Reverse order`
      : `Sort by ${column.label}`);
  });
}

columns.forEach(column => {
  sort.add(new Option(column.label === "Destination channel" ? "Channel" : column.label, column.label));
  const button = element("button", column.label);
  const arrow = element("span", "");
  arrow.setAttribute("aria-hidden", "true");
  button.append(arrow);
  button.onclick = () => setSort(column, sortColumn === column ? !descending : !!column.newestFirst);
  column.button = button;
  column.arrow = arrow;
  $("#columns").append(button);
});
$("#columns").append(element("span", "Actions"));
updateHeaders();

function render() {
  const count = servers.filter(s => s.channel).length;
  document.querySelectorAll("article b").forEach((node, i) => {
    node.textContent = failed ? "—" : [servers.length, count, servers.length-count][i];
  });
  const query = $("#query").value.toLowerCase().trim();
  const filter = $("#filter").selectedIndex;
  const matches = servers.filter(s => (!filter || Boolean(s.channel) === (filter === 1)) &&
    [s.name, s.id, s.channel].some(value => value?.toLowerCase().includes(query)));
  matches.sort(compareServers);
  $("#list").replaceChildren(...matches.map(s => {
    const row = element("div", "", "row");
    const name = element("div", serverName(s));
    name.append(element("small", s.id));
    const status = element("em", statusLabel(s), s.channel ? "configured" : "pending");
    const button = element("button", s.channel ? "Edit" : "Set up");
    button.onclick = () => edit(s);
    row.append(name, element("span", s.channel ? "# " + s.channel : "—"), status,
      element("time", s.last ? new Date(s.last).toLocaleString() : "No posts yet"), button);
    return row;
  }));
  $("#empty").hidden = matches.length > 0;
  const [heading, hint, action, handler] = failed ?
    ["Unable to load servers", "Check your connection and try again.", "Retry", refresh] :
    servers.length ? ["No matching servers", "Try a different search or status.", "Clear filters", resetFilters] :
    ["No servers yet", "Add your first server to start managing voice notifications.", "Add server", () => edit()];
  $("#empty h2").textContent = heading;
  $("#empty p").textContent = hint;
  $("#action").textContent = action;
  if (!failed && !servers.length) $("#action").prepend($("#add i").cloneNode(true));
  $("#action").onclick = handler;
  $("footer").textContent = failed ? "Data unavailable" : `Showing ${matches.length} of ${servers.length} server${servers.length === 1 ? "" : "s"}`;
}

async function refresh() {
  pendingRequest?.abort();
  pendingRequest = new AbortController();
  try {
    const response = await fetch("/api/servers", {signal: pendingRequest.signal});
    if (!response.ok) throw Error();
    const data = await response.json();
    servers = data.servers;
    failed = false;
    $("#status").textContent = data.connected === null ? "Standalone" : data.connected ? "Bot online" : "Bot offline";
    $("#status").classList.toggle("online", !!data.connected);
  } catch (error) {
    if (error.name === "AbortError") return;
    failed = true;
    servers = [];
    $("#status").className = "";
    $("#status").textContent = "Disconnected";
  }
  render();
}

function edit(server = {}) {
  fields.server.value = server.id || "";
  fields.server.readOnly = !!server.id;
  fields.channel.value = server.channel || "";
  fields.spam.value = server.spam ?? 5;
  fields.deletion.value = server.deletion ?? 1440;
  function mode(remove) {
    $("#error").textContent = "";
    $("dialog h2").textContent = remove ? "Remove configuration?" : server.id ? "Server settings" : "Add server";
    $("#remove").hidden = !server.channel || remove;
    $("#fields").hidden = remove;
    $("#confirm").hidden = !remove;
    $("#confirm").textContent = "Voice notifications will stop for " + (server.name || server.id) + ". Hyperscout will stay in the server.";
    $("#save").textContent = remove ? "Remove configuration" : "Save changes";
    $("#save").classList.toggle("danger", remove);
    form.noValidate = remove;
  }
  mode(false);
  $("#remove").onclick = () => mode(true);
  $("#cancel").onclick = () => form.noValidate ? mode(false) : dialog.close();
  dialog.showModal();
}

form.onsubmit = async event => {
  event.preventDefault();
  const id = fields.server.value;
  if (!fields.server.readOnly && servers.some(s => s.id === id && s.channel)) {
    $("#error").textContent = "This server is already configured. Edit it in the server list.";
    return;
  }
  const remove = form.noValidate;
  $("#save").disabled = true;
  try {
    const response = await fetch("/api/servers/" + encodeURIComponent(id), {
      method: remove ? "DELETE" : "PUT",
      headers: {"Content-Type":"application/json", "X-Hyperscout":"1"},
      body: remove ? undefined : JSON.stringify({channel:fields.channel.value, spam:Number(fields.spam.value), deletion:Number(fields.deletion.value)})
    });
    if (!response.ok) {
      $("#error").textContent = response.status === 400 ? await response.text() : "Could not update server settings.";
      return;
    }
    dialog.close();
    resetFilters();
    await refresh();
    notify(remove ? "Configuration removed" : "Server settings saved");
  } catch {
    $("#error").textContent = "Connection failed. Please try again.";
  } finally {
    $("#save").disabled = false;
  }
};

$("#close").onclick = () => dialog.close();
$("#add").onclick = () => edit();
$("#refresh").onclick = async () => { await refresh(); if (!failed) notify("Servers refreshed"); };
$("#query").oninput = render;
$("#filter").onchange = render;
refresh();
setInterval(() => { if (!document.hidden && !dialog.open) refresh(); }, 30000);
