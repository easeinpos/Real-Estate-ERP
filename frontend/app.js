// REPS SPA — dependency-free, talks only to the BFF (never ERPNext directly).
const S = { token: localStorage.getItem("reps_token") || null, config: null, lang: "en" };
const $ = (s, r = document) => r.querySelector(s);
const esc = (v) => String(v ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

const ICON = {
  dashboard: "▤", leads: "🎯", crm: "👤", tasks: "✓", projects: "🏗", units: "▦",
  tokens: "🎟", bookings: "📑", maps: "🗺", finance: "💳", approvals: "✔", reports: "📊",
  collection: "⏰", notices: "🔔", leases: "📄", tenants: "🏠", hr: "👥", portal: "🪪",
  admin_tenants: "🏢", admin_plans: "🧾", admin_billing: "💰", admin_usage: "📈",
};
const T = {
  ur: { dashboard: "ڈیش بورڈ", bookings: "بکنگ", logout: "لاگ آؤٹ", collection: "وصولی" },
  ar: { dashboard: "لوحة القيادة", bookings: "الحجوزات", logout: "تسجيل خروج", collection: "التحصيل" },
};
const t = (k, fb) => (T[S.lang] && T[S.lang][k]) || fb || k;

// ---------- API ----------
async function api(method, path, body) {
  const headers = {};
  if (S.token) headers.Authorization = "Bearer " + S.token;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const res = await fetch(path, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
  if (res.status === 204) return null;
  const text = await res.text();
  let data; try { data = JSON.parse(text); } catch { data = text; }
  if (!res.ok) {
    if (res.status === 401) { logout(); }
    throw new Error((data && data.error && data.error.message) || ("HTTP " + res.status));
  }
  return data;
}
async function apiText(path) {
  const res = await fetch(path, { headers: S.token ? { Authorization: "Bearer " + S.token } : {} });
  if (!res.ok) throw new Error("Document failed (" + res.status + ")");
  return res.text();
}

// ---------- toast / modal ----------
function toast(msg, type = "info") {
  const d = document.createElement("div");
  d.textContent = msg;
  d.style.cssText = `position:fixed;bottom:20px;left:50%;transform:translateX(-50%);z-index:99;
    background:${type === "error" ? "#dc2626" : "#0f172a"};color:#fff;padding:10px 18px;border-radius:8px;
    box-shadow:0 8px 30px rgba(0,0,0,.3);font-size:13px;max-width:90%`;
  document.body.appendChild(d);
  setTimeout(() => d.remove(), 3200);
}
function modal(html) {
  const bg = document.createElement("div");
  bg.className = "modal-bg";
  bg.innerHTML = `<div class="modal">${html}</div>`;
  bg.addEventListener("click", e => { if (e.target === bg) bg.remove(); });
  document.body.appendChild(bg);
  return bg;
}

// ---------- auth ----------
function logout() {
  if (S.token) api("POST", "/api/auth/logout").catch(() => {});
  S.token = null; S.config = null; localStorage.removeItem("reps_token");
  renderLogin();
}

async function renderLogin(err) {
  let tenants = [];
  try { tenants = (await api("GET", "/api/public/tenants")).tenants; } catch {}
  const opts = tenants.map(t => `<option value="${esc(t.id)}">${esc(t.name)} (${esc(t.id)})</option>`).join("");
  $("#app").className = "";
  $("#app").innerHTML = `
    <div class="login-wrap"><div class="login-card">
      <div class="brand">REPS<small>Real Estate Platform Suite</small></div>
      <form id="loginForm" style="margin-top:22px">
        <div class="field"><label>Workspace</label>
          <select id="tenant_id">${opts}<option value="$platform">Platform (Super Admin)</option></select></div>
        <div class="field"><label>Username</label><input id="username" autocomplete="username" value="sara"/></div>
        <div class="field"><label>Password</label><input id="password" type="password" value="demo1234"/></div>
        <button class="btn" style="width:100%" type="submit">Sign in</button>
        <div class="error">${esc(err || "")}</div>
      </form>
      <div class="creds"><b>Demo logins</b> (password <code data-fill="demo1234">demo1234</code>):<br/>
        gfs / <code data-u="sara">sara</code> · <code data-u="ali">ali</code> · <code data-u="admin">admin</code> ·
        <code data-u="kamran">kamran</code> · <code data-u="khalid">khalid</code> (portal)<br/>
        Platform: select <i>Platform</i>, user <code data-u="owner" data-t="$platform">owner</code>
      </div>
    </div></div>`;
  $("#loginForm").addEventListener("submit", async e => {
    e.preventDefault();
    try {
      const r = await api("POST", "/api/auth/login", {
        tenant_id: $("#tenant_id").value, username: $("#username").value, password: $("#password").value,
      });
      S.token = r.token; localStorage.setItem("reps_token", r.token);
      await loadApp();
    } catch (ex) { renderLogin(ex.message); }
  });
  document.querySelectorAll("[data-u]").forEach(c => c.addEventListener("click", () => {
    $("#username").value = c.dataset.u;
    if (c.dataset.t) $("#tenant_id").value = c.dataset.t;
  }));
}

// ---------- shell ----------
async function loadApp() {
  S.config = await api("GET", "/api/config");
  S.lang = (S.config.tenant && S.config.tenant.default_locale) || "en";
  applyDir();
  renderShell();
  navigate(defaultView());
}
function defaultView() {
  if (S.config.is_platform) return "admin_tenants";
  const roles = S.config.user.roles || [];
  if (roles.includes("Customer")) return "portal";
  return "dashboard";
}
function applyDir() {
  const rtl = S.lang === "ur" || S.lang === "ar";
  document.documentElement.dir = rtl ? "rtl" : "ltr";
  document.documentElement.lang = S.lang;
}
function renderShell() {
  const c = S.config;
  const brand = c.is_platform ? "REPS Platform" : esc(c.tenant.branding.lockup);
  const sub = c.is_platform ? "Operator Console" : esc(c.tenant.branding.company_name);
  const groups = c.sidebar.map(g => `
    <div class="nav-group"><h4>${esc(g.title)}</h4>
      ${g.modules.map(m => `<div class="nav-item" data-view="${esc(m.id)}">
        <span class="ico">${ICON[m.id] || "•"}</span><span>${esc(t(m.id, m.label))}</span></div>`).join("")}
    </div>`).join("");
  $("#app").className = "";
  $("#app").innerHTML = `
    <div class="shell">
      <aside class="sidebar"><div class="logo">${brand}<small>${sub}</small></div>${groups}</aside>
      <div class="main">
        <div class="topbar">
          <div class="title" id="viewTitle">—</div>
          <div class="right">
            <select id="langSel" style="width:auto">
              <option value="en">English</option><option value="ur">اردو</option><option value="ar">العربية</option>
            </select>
            <div class="who"><b>${esc(c.user.display_name)}</b>${esc((c.user.roles || []).join(", ") || "Platform")}</div>
            <button class="btn sm muted" id="logoutBtn">${esc(t("logout", "Logout"))}</button>
          </div>
        </div>
        <div class="content" id="content"></div>
      </div>
    </div>`;
  $("#langSel").value = S.lang;
  $("#langSel").addEventListener("change", e => { S.lang = e.target.value; applyDir(); renderShell(); navigate(S.view || defaultView()); });
  $("#logoutBtn").addEventListener("click", logout);
  document.querySelectorAll(".nav-item").forEach(n => n.addEventListener("click", () => navigate(n.dataset.view)));
}
function navigate(view, params) {
  S.view = view; S.params = params || {};
  document.querySelectorAll(".nav-item").forEach(n => n.classList.toggle("active", n.dataset.view === view));
  const label = (S.config.sidebar.flatMap(g => g.modules).find(m => m.id === view) || {}).label || view;
  $("#viewTitle").textContent = t(view, label);
  ($("#content")).innerHTML = `<div class="muted">Loading…</div>`;
  (VIEWS[view] || placeholder)(params || {}).catch(ex => {
    $("#content").innerHTML = `<div class="card"><b class="error">${esc(ex.message)}</b></div>`;
  });
}
const set = (html) => { $("#content").innerHTML = html; };

// ---------- views ----------
const VIEWS = {};

VIEWS.dashboard = async () => {
  const [sales, overdue] = await Promise.all([api("GET", "/api/reports/sales"), api("GET", "/api/collection/overdue")]);
  const inv = Object.entries(sales.inventory_status || {}).map(([k, v]) =>
    `<span class="pill s-${esc(k)}" style="margin:2px">${esc(k)}: ${v}</span>`).join(" ");
  set(`
    <div class="grid kpis">
      ${kpi(sales.bookings, "Bookings")}
      ${kpi(sales.units_total, "Units")}
      ${kpi(overdue.total_overdue, "Overdue", "var(--bad)")}
      ${kpi(Object.values(sales.inventory_status||{}).reduce((a,b)=>a+b,0), "Inventory items")}
    </div>
    <div class="card"><h3>Inventory status</h3>${inv || '<span class="muted">No units</span>'}</div>
    <div class="card"><div class="between"><h3>Recent bookings</h3>
      <button class="btn sm" data-go="bookings">View all</button></div>
      ${bookingsTable(sales.recent)}</div>`);
  bindGo();
};

VIEWS.projects = async () => {
  const { projects } = await api("GET", "/api/projects");
  set(`
    ${formCard("New Project", [
      ["name", "Name", "text"], ["location", "Location", "text"], ["type", "Type", "text"],
    ], "createProject")}
    <div class="card"><h3>Projects</h3>
      <table><thead><tr><th>Name</th><th>Location</th><th>Type</th><th>Status</th></tr></thead><tbody>
      ${projects.map(p => `<tr><td><b>${esc(p.name)}</b></td><td>${esc(p.location)}</td><td>${esc(p.type)}</td>
        <td><span class="pill s-${esc(p.status)}">${esc(p.status)}</span></td></tr>`).join("") ||
        emptyRow(4)}</tbody></table></div>`);
  bindForm("createProject", "/api/projects", () => navigate("projects"));
};

VIEWS.units = async () => {
  const [{ units }, { projects }] = await Promise.all([api("GET", "/api/units"), api("GET", "/api/projects")]);
  const projOpts = projects.map(p => `<option value="${esc(p.id)}">${esc(p.name)}</option>`).join("");
  set(`
    <div class="card"><h3>New Unit</h3>
      <div class="row">
        <div class="field"><label>Project</label><select id="f_project_id">${projOpts}</select></div>
        <div class="field"><label>Unit No</label><input id="f_unit_no"/></div>
        <div class="field"><label>Category</label><select id="f_category">
          ${["Commercial","Residential","Shop","Apartment","Office","ShowRoom","Villa","Parking"].map(c=>`<option>${c}</option>`).join("")}
        </select></div>
      </div>
      <div class="row">
        <div class="field"><label>Floor</label><input id="f_floor"/></div>
        <div class="field"><label>Size</label><input id="f_size" type="number" value="1000"/></div>
        <div class="field"><label>Standard Price</label><input id="f_standard_price" type="number" value="1000000"/></div>
      </div>
      <button class="btn" id="addUnit">Add Unit</button></div>
    <div class="card"><h3>Units</h3>
      <table><thead><tr><th>Unit</th><th>Category</th><th>Floor</th><th>Size</th>
        <th class="num">Std Price</th><th>Status</th></tr></thead><tbody>
      ${units.map(u => `<tr><td><b>${esc(u.unit_no)}</b></td><td>${esc(u.category)}</td><td>${esc(u.floor)}</td>
        <td>${esc(u.size)} ${esc(u.size_unit)}</td><td class="num">${esc(u.standard_price)}</td>
        <td><span class="pill s-${esc(u.status)}">${esc(u.status)}</span></td></tr>`).join("") || emptyRow(6)}
      </tbody></table></div>`);
  $("#addUnit").addEventListener("click", async () => {
    try {
      await api("POST", "/api/units", {
        project_id: $("#f_project_id").value, unit_no: $("#f_unit_no").value, category: $("#f_category").value,
        floor: $("#f_floor").value, size: Number($("#f_size").value), standard_price: $("#f_standard_price").value,
      });
      toast("Unit added"); navigate("units");
    } catch (e) { toast(e.message, "error"); }
  });
};

VIEWS.crm = async () => {
  const { customers } = await api("GET", "/api/customers");
  set(`
    ${formCard("New Customer", [
      ["name", "Name", "text"], ["father_name", "Father / Husband", "text"],
      ["cnic", "CNIC / Emirates ID", "text"], ["mobile", "Mobile", "text"], ["address", "Address", "text"],
    ], "createCustomer")}
    <div class="card"><h3>Customers (360° CRM)</h3>
      <table><thead><tr><th>Name</th><th>CNIC / ID</th><th>Mobile</th><th>Address</th></tr></thead><tbody>
      ${customers.map(c => `<tr><td><b>${esc(c.name)}</b><div class="muted">${esc(c.father_name)}</div></td>
        <td>${esc(c.cnic)}</td><td>${esc(c.mobile)}</td><td>${esc(c.address)}</td></tr>`).join("") || emptyRow(4)}
      </tbody></table></div>`);
  bindForm("createCustomer", "/api/customers", () => navigate("crm"));
};

VIEWS.bookings = async () => {
  const { bookings } = await api("GET", "/api/bookings");
  set(`<div class="toolbar"><button class="btn" id="newBooking">+ New Booking</button></div>
       <div class="card"><h3>Bookings</h3>${bookingsTable(bookings, true)}</div>`);
  $("#newBooking").addEventListener("click", () => navigate("booking_new"));
  bindBookingRows();
};

VIEWS.booking_new = async () => {
  const [{ customers }, { projects }, { units }] = await Promise.all([
    api("GET", "/api/customers"), api("GET", "/api/projects"), api("GET", "/api/units")]);
  const avail = units.filter(u => u.status === "Available");
  const cur = S.config.tenant.currency;
  set(`
    <div class="card"><h3>New Booking — ${esc(cur)}</h3>
      <div class="row">
        <div class="field"><label>Customer</label><select id="b_customer">${customers.map(c=>`<option value="${esc(c.id)}">${esc(c.name)}</option>`).join("")}</select></div>
        <div class="field"><label>Project</label><select id="b_project">${projects.map(p=>`<option value="${esc(p.id)}">${esc(p.name)}</option>`).join("")}</select></div>
        <div class="field"><label>Unit (available)</label><select id="b_unit">${avail.map(u=>`<option value="${esc(u.id)}" data-price="${u.standard_price_minor/100}">${esc(u.unit_no)} — ${esc(u.standard_price)}</option>`).join("")}</select></div>
      </div>
      <div class="row">
        <div class="field"><label>Sell Date</label><input id="b_booking_date" type="date" value="2025-01-15"/></div>
        <div class="field"><label>Standard Price</label><input id="b_standard" type="number" value="1000000"/></div>
        <div class="field"><label>Discount</label><input id="b_discount" type="number" value="100000"/></div>
      </div>
      <div class="row">
        <div class="field"><label>Booking Money</label><input id="b_booking_money" type="number" value="20000"/></div>
        <div class="field"><label># Installments</label><input id="b_count" type="number" value="29"/></div>
        <div class="field"><label>Due Day</label><input id="b_due_day" type="number" value="10"/></div>
      </div>
      <div class="row">
        <div class="field"><label>First Installment</label><input id="b_first" type="date" value="2025-02-10"/></div>
        <div class="field"><label>Possession Amount</label><input id="b_poss" type="number" value="10000"/></div>
        <div class="field"><label>Possession Date</label><input id="b_poss_date" type="date" value="2028-09-10"/></div>
      </div>
      <div class="flex"><button class="btn ghost" id="previewBtn">Preview Schedule</button>
        <button class="btn" id="saveBooking">Create Booking</button></div>
    </div>
    <div id="previewBox"></div>`);
  $("#b_unit").addEventListener("change", e => {
    const o = e.target.selectedOptions[0]; if (o && o.dataset.price) $("#b_standard").value = o.dataset.price;
  });
  const planFromForm = () => ({
    booking_date: $("#b_booking_date").value, currency: cur,
    standard_price: $("#b_standard").value, discount: $("#b_discount").value,
    booking_money: $("#b_booking_money").value, installment_count: Number($("#b_count").value),
    first_installment_date: $("#b_first").value, due_day: Number($("#b_due_day").value),
    possession_amount: $("#b_poss").value, possession_date: $("#b_poss_date").value,
  });
  const doPreview = async () => {
    try {
      const s = await api("POST", "/api/payment-plans/preview", { plan: planFromForm() });
      $("#previewBox").innerHTML = `<div class="card"><div class="between"><h3>Schedule preview</h3>
        ${totalsTags(s.totals)}</div>${scheduleTable(s, false)}</div>`;
    } catch (e) { $("#previewBox").innerHTML = `<div class="card"><b class="error">${esc(e.message)}</b></div>`; }
  };
  $("#previewBtn").addEventListener("click", doPreview);
  $("#saveBooking").addEventListener("click", async () => {
    try {
      const r = await api("POST", "/api/bookings", {
        customer_id: $("#b_customer").value, project_id: $("#b_project").value,
        unit_id: $("#b_unit").value, plan: planFromForm(),
      });
      toast("Booking " + r.booking_no + " created"); navigate("booking_detail", { id: r.id });
    } catch (e) { toast(e.message, "error"); }
  });
  doPreview();
};

VIEWS.booking_detail = async ({ id }) => {
  const isCustomer = (S.config.user.roles || []).includes("Customer");
  const b = await api("GET", isCustomer ? `/api/portal/bookings/${id}` : `/api/bookings/${id}`);
  const canPay = !isCustomer && (S.config.user.roles || []).some(r =>
    ["Accounts Officer", "Manager", "Tenant Admin", "Collection Officer"].includes(r));
  const docs = ["payment-schedule", "booking-form-office", "booking-form-client", "statement", "receipt"];
  set(`
    <button class="btn sm muted" id="back">← Back</button>
    <div class="card" style="margin-top:12px"><div class="between">
      <div><h3 style="margin:0">${esc(b.booking_no)} · ${esc(b.customer.name)}</h3>
        <div class="muted">${esc(b.unit.unit_no)} · ${esc(b.unit.category)} · ${esc(b.project.name)}</div></div>
      <span class="pill s-${esc(b.status)}">${esc(b.status)}</span></div>
      <div class="grid kpis" style="margin-top:14px">
        ${kpi(b.totals.total_sale, "Total Sale")}${kpi(b.totals.total_received, "Received", "var(--ok)")}
        ${kpi(b.totals.total_due_till_date, "Due Till Date")}${kpi(b.totals.total_balance, "Balance", "var(--bad)")}
      </div></div>
    <div class="card"><h3>Documents</h3><div class="toolbar">
      ${docs.map(d => `<button class="btn sm ghost" data-doc="${d}">${esc(d.replace(/-/g," "))}</button>`).join("")}
    </div></div>
    ${canPay ? paymentForm() : ""}
    <div class="card"><h3>Payment Schedule</h3>${scheduleTable(b.schedule, true)}</div>`);
  $("#back").addEventListener("click", () => navigate(isCustomer ? "portal" : "bookings"));
  document.querySelectorAll("[data-doc]").forEach(btn => btn.addEventListener("click", async () => {
    try {
      const html = await apiText(`/api/bookings/${id}/documents/${btn.dataset.doc}?lang=${S.lang}`);
      const w = window.open("", "_blank"); w.document.open(); w.document.write(html); w.document.close();
    } catch (e) { toast(e.message, "error"); }
  }));
  if (canPay) {
    $("#payBtn").addEventListener("click", async () => {
      try {
        const r = await api("POST", `/api/bookings/${id}/payments`, {
          amount: $("#p_amount").value, mode: $("#p_mode").value, received_on: $("#p_date").value,
          bank_account: $("#p_bank").value, reference: $("#p_ref").value,
        });
        showReceipt(r); navigate("booking_detail", { id });
      } catch (e) { toast(e.message, "error"); }
    });
  }
};

VIEWS.collection = async () => {
  const d = await api("GET", "/api/collection/overdue");
  const aging = Object.entries(d.aging).map(([k, v]) => kpi(v, k + " days")).join("");
  set(`
    <div class="grid kpis">${kpi(d.total_overdue, "Total Overdue", "var(--bad)")}${aging}</div>
    <div class="card"><h3>Overdue bookings</h3>
      <table><thead><tr><th>Booking</th><th>Customer</th><th class="num">Overdue</th><th class="num">Days</th></tr></thead>
      <tbody>${d.rows.map(r => `<tr data-bid="${esc(r.booking_id)}" style="cursor:pointer">
        <td><b>${esc(r.booking_no)}</b></td><td>${esc(r.customer)}</td>
        <td class="num">${esc(r.overdue)}</td><td class="num">${r.days_overdue}</td></tr>`).join("") || emptyRow(4)}
      </tbody></table></div>`);
  document.querySelectorAll("[data-bid]").forEach(tr =>
    tr.addEventListener("click", () => navigate("booking_detail", { id: tr.dataset.bid })));
};

VIEWS.notices = async () => {
  const d = await api("GET", "/api/collection/overdue");
  const level = days => days >= 60 ? "Cancellation" : days >= 45 ? "FINAL" : days >= 30 ? "REMINDER" : days >= 15 ? "DEMAND" : "—";
  set(`<div class="card"><h3>Notice ladder (auto-evaluated)</h3>
    <p class="muted">Demand (15d) → Reminder (30d) → Final (45d) → Cancellation-eligible (60d).</p>
    <table><thead><tr><th>Booking</th><th>Customer</th><th class="num">Days</th><th>Notice due</th></tr></thead>
    <tbody>${d.rows.map(r => `<tr data-bid="${esc(r.booking_id)}" style="cursor:pointer"><td><b>${esc(r.booking_no)}</b></td>
      <td>${esc(r.customer)}</td><td class="num">${r.days_overdue}</td>
      <td><span class="pill s-Overdue">${level(r.days_overdue)}</span></td></tr>`).join("") || emptyRow(4)}
    </tbody></table></div>`);
  document.querySelectorAll("[data-bid]").forEach(tr =>
    tr.addEventListener("click", () => navigate("booking_detail", { id: tr.dataset.bid })));
};

VIEWS.reports = async () => {
  const sales = await api("GET", "/api/reports/sales");
  set(`<div class="grid kpis">${kpi(sales.bookings, "Bookings")}${kpi(sales.units_total, "Units")}</div>
    <div class="card"><h3>Inventory absorption</h3>
      ${Object.entries(sales.inventory_status).map(([k,v])=>`<div class="kv"><span>${esc(k)}</span><span>${v}</span></div>`).join("")}
    </div>
    <div class="card"><h3>Recent bookings</h3>${bookingsTable(sales.recent)}</div>`);
};

VIEWS.portal = async () => {
  const { bookings } = await api("GET", "/api/portal/bookings");
  set(`<div class="card"><h3>My Bookings</h3>${bookingsTable(bookings, true)}</div>`);
  bindBookingRows();
};

// ---- platform / admin ----
VIEWS.admin_tenants = async () => {
  const { tenants } = await api("GET", "/api/admin/tenants");
  const { plans } = await api("GET", "/api/admin/plans");
  set(`
    <div class="card"><h3>Provision Tenant</h3>
      <div class="row">
        <div class="field"><label>ID</label><input id="t_id" placeholder="acme"/></div>
        <div class="field"><label>Name</label><input id="t_name" placeholder="Acme Estates"/></div>
        <div class="field"><label>Country</label><select id="t_country"><option value="PK">Pakistan</option><option value="AE">UAE</option></select></div>
      </div>
      <div class="row">
        <div class="field"><label>Plan</label><select id="t_plan">${plans.map(p=>`<option value="${esc(p.id)}">${esc(p.name)} — ${esc(p.price)}</option>`).join("")}</select></div>
        <div class="field"><label>Verticals</label><div class="flex" style="padding-top:6px">
          ${["builders","agencies","property"].map(v=>`<label style="font-weight:500"><input type="checkbox" style="width:auto" class="t_v" value="${v}" ${v==="builders"?"checked":""}/> ${v}</label>`).join("")}
        </div></div>
        <div class="field"><label>Admin user / pass</label><input id="t_admin" value="admin"/></div>
      </div>
      <button class="btn" id="provision">Provision</button></div>
    <div class="card"><h3>Tenants</h3>
      <table><thead><tr><th>ID</th><th>Name</th><th>Country</th><th>Plan</th><th>Seats</th><th>Status</th><th></th></tr></thead>
      <tbody>${tenants.map(tn => `<tr><td><b>${esc(tn.id)}</b></td><td>${esc(tn.name)}</td><td>${esc(tn.country)}/${esc(tn.currency)}</td>
        <td>${esc(tn.plan_id)}</td><td>${tn.seats}</td><td><span class="pill s-${esc(tn.status)}">${esc(tn.status)}</span></td>
        <td><button class="btn sm ${tn.status==="active"?"danger":""}" data-tid="${esc(tn.id)}" data-st="${tn.status==="active"?"suspended":"active"}">
          ${tn.status==="active"?"Suspend":"Activate"}</button></td></tr>`).join("")}</tbody></table></div>`);
  $("#provision").addEventListener("click", async () => {
    try {
      await api("POST", "/api/admin/tenants", {
        id: $("#t_id").value, name: $("#t_name").value, country: $("#t_country").value,
        plan_id: $("#t_plan").value, admin_username: $("#t_admin").value, admin_password: "demo1234",
        verticals: [...document.querySelectorAll(".t_v:checked")].map(c => c.value),
      });
      toast("Tenant provisioned"); navigate("admin_tenants");
    } catch (e) { toast(e.message, "error"); }
  });
  document.querySelectorAll("[data-tid]").forEach(btn => btn.addEventListener("click", async () => {
    try { await api("POST", `/api/admin/tenants/${btn.dataset.tid}/status`, { status: btn.dataset.st });
      navigate("admin_tenants"); } catch (e) { toast(e.message, "error"); }
  }));
};
VIEWS.admin_plans = async () => {
  const { plans } = await api("GET", "/api/admin/plans");
  set(`<div class="card"><h3>Subscription Plans</h3>
    <table><thead><tr><th>Plan</th><th>Verticals</th><th class="num">Price</th><th>Seats</th></tr></thead>
    <tbody>${plans.map(p=>`<tr><td><b>${esc(p.name)}</b></td><td>${p.verticals.map(v=>`<span class="tag">${esc(v)}</span>`).join(" ")}</td>
      <td class="num">${esc(p.price)}</td><td>${p.seats}</td></tr>`).join("")}</tbody></table></div>`);
};
VIEWS.admin_usage = async () => {
  const { usage } = await api("GET", "/api/admin/usage");
  set(`<div class="card"><h3>Usage</h3>
    <table><thead><tr><th>Tenant</th><th>Status</th><th class="num">Users</th><th class="num">Projects</th>
    <th class="num">Units</th><th class="num">Bookings</th></tr></thead>
    <tbody>${usage.map(u=>`<tr><td><b>${esc(u.name)}</b></td><td><span class="pill s-${esc(u.status)}">${esc(u.status)}</span></td>
      <td class="num">${u.users}</td><td class="num">${u.projects}</td><td class="num">${u.units}</td><td class="num">${u.bookings}</td></tr>`).join("")}
    </tbody></table></div>`);
};
VIEWS.admin_billing = async () => {
  const { invoices } = await api("GET", "/api/admin/billing/invoices");
  const period = new Date().toISOString().slice(0, 7);
  set(`<div class="toolbar"><input id="period" value="${period}" style="width:auto"/>
       <button class="btn" id="gen">Generate Invoices</button></div>
    <div class="card"><h3>Tenant Invoices</h3>
    <table><thead><tr><th>Invoice</th><th>Tenant</th><th>Period</th><th class="num">Amount</th><th>Status</th></tr></thead>
    <tbody id="invBody">${invoiceRows(invoices)}</tbody></table></div>`);
  $("#gen").addEventListener("click", async () => {
    try { const r = await api("POST", "/api/admin/billing/invoices/generate", { period: $("#period").value });
      $("#invBody").innerHTML = invoiceRows(r.invoices); toast("Invoices generated"); } catch (e) { toast(e.message, "error"); }
  });
};

async function placeholder() {
  const v = S.view;
  set(`<div class="card"><div class="placeholder"><div class="big">${ICON[v] || "🧩"}</div>
    <h3>${esc(t(v, v))}</h3>
    <p>This module is part of the product roadmap. The platform's headless engine, RBAC,
    and document services are already in place; this screen is wired and ready for its
    endpoints in the next increment.</p></div></div>`);
}

// ---------- shared bits ----------
const kpi = (v, l, color) => `<div class="kpi"><div class="v" ${color?`style="color:${color}"`:""}>${esc(v)}</div><div class="l">${esc(l)}</div></div>`;
const emptyRow = (n) => `<tr><td colspan="${n}" class="muted">Nothing yet.</td></tr>`;
function bookingsTable(rows, clickable) {
  if (!rows || !rows.length) return `<table><tbody>${emptyRow(6)}</tbody></table>`;
  return `<table><thead><tr><th>Booking</th><th>Customer</th><th>Unit</th><th class="num">Net</th>
    <th class="num">Received</th><th class="num">Outstanding</th><th>Status</th></tr></thead>
    <tbody>${rows.map(b => `<tr ${clickable?`data-bid="${esc(b.id)}" style="cursor:pointer"`:""}>
      <td><b>${esc(b.booking_no)}</b></td><td>${esc(b.customer)}</td><td>${esc(b.unit)}</td>
      <td class="num">${esc(b.net_amount)}</td><td class="num">${esc(b.received)}</td>
      <td class="num">${esc(b.outstanding)}</td><td><span class="pill s-${esc(b.status)}">${esc(b.status)}</span></td></tr>`).join("")}
    </tbody></table>`;
}
function bindBookingRows() {
  document.querySelectorAll("[data-bid]").forEach(tr =>
    tr.addEventListener("click", () => navigate("booking_detail", { id: tr.dataset.bid })));
}
function scheduleTable(s, ledger) {
  return `<table><thead><tr><th>#</th><th>Payment</th><th>Type</th><th>Due Date</th><th class="num">Due</th>
    ${ledger?'<th class="num">Paid</th><th class="num">Outstanding</th><th>Status</th>':''}</tr></thead>
    <tbody>${s.lines.map(l => `<tr><td>${l.sequence}</td><td>${esc(l.label)}</td><td>${esc(l.type)}</td>
      <td>${esc(l.due_date_human)}</td><td class="num">${esc(l.due_amount)}</td>
      ${ledger?`<td class="num">${esc(l.paid_amount)}</td><td class="num">${esc(l.outstanding)}</td>
        <td><span class="pill s-${esc(l.status)}">${esc(l.status)}</span></td>`:''}</tr>`).join("")}
    </tbody></table>`;
}
const totalsTags = (t) => `<div class="flex"><span class="tag">Sale ${esc(t.total_sale)}</span>
  <span class="tag">Net reconciled ✓</span></div>`;
function paymentForm() {
  return `<div class="card"><h3>Record Payment</h3>
    <div class="row">
      <div class="field"><label>Amount</label><input id="p_amount" type="number" value="30000"/></div>
      <div class="field"><label>Mode</label><select id="p_mode">
        <option>Cash</option><option>Bank</option><option>Online Transfer</option><option>Cheque</option></select></div>
      <div class="field"><label>Date</label><input id="p_date" type="date" value="2025-03-10"/></div>
    </div>
    <div class="row">
      <div class="field"><label>Bank Account</label><input id="p_bank" placeholder="Meezan Bank"/></div>
      <div class="field"><label>Reference</label><input id="p_ref" placeholder="CHQ-001"/></div>
    </div>
    <button class="btn" id="payBtn">Collect Payment</button></div>`;
}
function showReceipt(r) {
  modal(`<div class="receipt-ok"><div class="check">✓</div>
    <h3 style="margin:4px 0">${esc(r.status)}</h3></div>
    <div class="kv"><span>Booking</span><span>${esc(r.booking_no)}</span></div>
    <div class="kv"><span>Amount</span><span><b>${esc(r.amount)}</b></span></div>
    <div class="kv"><span>Mode</span><span>${esc(r.mode)}</span></div>
    <div class="kv"><span>Reference</span><span>${esc(r.reference || "—")}</span></div>
    <div class="kv"><span>Payment Entry (GL)</span><span>${esc(r.payment_entry)}</span></div>
    <div class="kv"><span>Allocated to</span><span>${r.allocations.map(a=>esc(a.label)).join(", ")}</span></div>
    <div style="margin-top:16px;text-align:end"><button class="btn" onclick="this.closest('.modal-bg').remove()">Done</button></div>`);
}
function formCard(title, fields, id) {
  return `<div class="card"><h3>${esc(title)}</h3><div class="row">
    ${fields.map(([k, l, ty]) => `<div class="field"><label>${esc(l)}</label><input id="f_${k}" type="${ty}"/></div>`).join("")}
    </div><button class="btn" data-form="${id}">Save</button></div>`;
}
function bindForm(id, path, done) {
  const btn = document.querySelector(`[data-form="${id}"]`);
  btn.addEventListener("click", async () => {
    const body = {};
    document.querySelectorAll("[id^=f_]").forEach(i => { body[i.id.slice(2)] = i.value; });
    try { await api("POST", path, body); toast("Saved"); done(); } catch (e) { toast(e.message, "error"); }
  });
}
function invoiceRows(invoices) {
  return invoices.map(i => `<tr><td><b>${esc(i.id)}</b></td><td>${esc(i.tenant_id)}</td><td>${esc(i.period)}</td>
    <td class="num">${esc(i.amount)}</td><td><span class="pill s-${esc(i.status)}">${esc(i.status)}</span></td></tr>`).join("")
    || emptyRow(5);
}
function bindGo() {
  document.querySelectorAll("[data-go]").forEach(b => b.addEventListener("click", () => navigate(b.dataset.go)));
}

// ---------- boot ----------
(async function boot() {
  if (S.token) { try { await loadApp(); return; } catch { S.token = null; localStorage.removeItem("reps_token"); } }
  renderLogin();
})();
