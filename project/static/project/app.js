"use strict";
const $ = id => document.getElementById(id);
const modal = $("modal"), content = $("content");
const date = $("date"), time = $("time"), guests = $("guests");
let profile, noticeTimer, refreshPromise;

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function button(label, action, className) {
  const node = el("button", label, className);
  node.type = "button";
  node.onclick = action;
  return node;
}

function show(title, wide = false) {
  $("title").textContent = title;
  $("error").textContent = "";
  content.replaceChildren();
  modal.classList.toggle("wide", wide);
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
}

function notify(message) {
  const box = $("notice");
  box.hidden = false;
  box.textContent = message;
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => box.hidden = true, 3500);
}

function report(error) {
  const message = error instanceof TypeError ? "Не вдалося з’єднатися із сервером." : error.message;
  if (modal.open) $("error").textContent = message;
  else notify(message);
}

$("dismiss").onclick = () => modal.close();
modal.onclick = event => {
  if (event.target === modal && !modal.matches(":hover")) modal.close();
};

function signOut() {
  profile = null;
  sessionStorage.removeItem("access");
  sessionStorage.removeItem("refresh");
  $("account").querySelector("span").textContent = "Увійти";
  modal.close();
}

async function renew() {
  const refresh = sessionStorage.getItem("refresh");
  try {
    const tokens = await api("token/refresh/", "POST", {refresh});
    if (sessionStorage.getItem("refresh") === refresh) sessionStorage.setItem("access", tokens.access);
  } catch (error) {
    if (error.status !== 401) throw error;
    signOut();
    throw new Error("Сеанс закінчився. Увійдіть знову.");
  }
}

async function api(path, method = "GET", body, retry = true) {
  const secured = /^(reservations|profile)\//.test(path);
  const headers = {Accept: "application/json"};
  if (body) headers["Content-Type"] = "application/json";
  if (secured) headers.Authorization = "Bearer " + sessionStorage.getItem("access");
  const result = await fetch("/api/" + path, {method, headers, body: JSON.stringify(body)});
  if (result.status === 401 && secured && retry) {
    refreshPromise ??= renew().finally(() => refreshPromise = null);
    await refreshPromise;
    return api(path, method, body, false);
  }
  if (result.status === 204) return;
  const data = await result.json().catch(() => ({}));
  if (!result.ok) {
    const message = data.detail || Object.values(data).flat().join(" ") || "Помилка сервера. Спробуйте ще раз.";
    throw Object.assign(new Error(message), {status:result.status});
  }
  return data;
}

async function loadProfile() {
  profile = await api("profile/");
  $("account").querySelector("span").textContent = profile.username;
}

function auth(next, register = false) {
  show(register ? "Реєстрація" : "Вхід");
  const form = $("auth").content.firstElementChild.cloneNode(true);
  content.append(form);
  const submit = form.querySelector(".primary");
  if (register) {
    form.elements.password.autocomplete = "new-password";
    form.elements.password.minLength = 8;
    form.elements.password.placeholder = "Щонайменше 8 символів";
    submit.textContent = "Зареєструватися";
    form.querySelector(".link").textContent = "Уже є акаунт? Увійти";
  }
  form.querySelector(".link").onclick = () => auth(next, !register);
  form.elements.username.focus();
  form.onsubmit = async event => {
    event.preventDefault();
    submit.disabled = true;
    $("error").textContent = "";
    const fields = Object.fromEntries(new FormData(form));
    try {
      if (register) await api("register/", "POST", fields);
      const {access, refresh} = await api("token/", "POST", fields);
      sessionStorage.setItem("access", access);
      sessionStorage.setItem("refresh", refresh);
      await loadProfile();
      modal.close();
      if (next) next();
      else notify("Ви увійшли як " + profile.username);
    } catch (error) { report(error); }
    finally { submit.disabled = false; }
  };
}

$("account").onclick = () => {
  if (!profile) return auth();
  show(profile.username);
  content.append(button("Мої бронювання", mine, "green primary"));
  if (profile.is_staff) {
    const admin = el("a", "Панель адміністратора", "link");
    admin.href = "/admin/";
    content.append(admin);
  }
  content.append(button("Вийти", signOut, "link"));
};

// Зображення демонстраційних страв розміщені сіткою 3 × 3 в menu.jpg.
const photos = ["Піца Маргарита", "Паста Карбонара", "Цезар з куркою", "Тірамісу",
  "Піца Пепероні", "Тальятеле з креветками", "Капрезе", "Панакота", "Чотири сири"];
let dishes = [], categories = [], selectedCategory = 0;

function photo(dish) {
  const item = el("span", null, "photo");
  const i = photos.indexOf(dish.name);
  if (i < 0) {
    item.style.backgroundImage = "none";
    item.innerHTML = '<svg><use href="#food"/></svg>';
  } else {
    item.style.backgroundPosition = (i % 3 * 50) + "% " + (Math.floor(i / 3) * 50) + "%";
  }
  return item;
}

function price(dish) {
  return el("span", Number(dish.price).toLocaleString("uk-UA") + " ₴", "price");
}

async function dishDetail(id, full) {
  try {
    const dish = await api("dishes/" + id + "/");
    show(dish.name);
    const picture = photo(dish);
    picture.classList.add("detail");
    const row = el("div", dish.category_name, "row");
    row.append(price(dish));
    content.append(picture, row, el("p", dish.description));
    if (!dish.is_available) content.append(el("p", "Тимчасово недоступна", "danger"));
    if (full) content.append(button("Назад до меню", fullMenu, "link"));
  } catch (error) { report(error); }
}

function menu(filters, list, full = false) {
  filters.replaceChildren();
  list.replaceChildren();
  for (const category of [{id:0, name:"Усі"}, ...categories]) {
    const chip = button(category.name, () => {
      selectedCategory = category.id;
      menu($("categories"), $("dishes"));
      if (full) menu(filters, list, true);
    });
    chip.setAttribute("aria-pressed", category.id === selectedCategory);
    filters.append(chip);
  }
  const items = dishes.filter(d => !selectedCategory || d.category === selectedCategory);
  if (!items.length) list.append(el("p", "Поки що страв немає.", "muted"));
  for (const dish of full ? items : items.slice(0, 4)) {
    const item = button("", () => dishDetail(dish.id, full), "dish");
    const text = el("span");
    text.append(el("strong", dish.name), el("small", dish.is_available ? dish.description : "Недоступна"));
    item.append(photo(dish), text, price(dish));
    list.append(item);
  }
}

function fullMenu() {
  show("Меню ресторану", true);
  const filters = el("div", null, "filters"), list = el("div");
  content.append(filters, list);
  menu(filters, list, true);
}

async function loadMenu() {
  try {
    [categories, dishes] = await Promise.all([api("categories/"), api("dishes/")]);
    if (!categories.some(c => c.id === selectedCategory)) selectedCategory = 0;
    menu($("categories"), $("dishes"));
  } catch (error) { report(error); }
}
$("refreshMenu").onclick = loadMenu;
$("openMenu").onclick = $("allMenu").onclick = () => {
  selectedCategory = 0;
  menu($("categories"), $("dishes"));
  fullMenu();
};

// Дата й час ресторану завжди за Києвом.
function kyivNow() {
  const info = new Intl.DateTimeFormat("sv-SE", {timeZone:"Europe/Kyiv",
    year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit"});
  return info.format(new Date());
}

function dateLabel(value) {
  if (!value) return "Виберіть";
  const format = value.slice(0,4) === kyivNow().slice(0,4)
    ? {day:"numeric",month:"long"} : {day:"2-digit",month:"2-digit",year:"numeric"};
  return new Date(value + "T12:00:00").toLocaleDateString("uk-UA", format);
}

function countLabel(number, forms) {
  const index = new Intl.PluralRules("uk").select(number);
  return number + " " + forms[index === "one" ? 0 : index === "few" ? 1 : 2];
}

const now = kyivNow();
date.min = now.slice(0, 10);
const initialDate = new Date(date.min + "T12:00:00Z");
if (now.slice(-5) >= "19:00") initialDate.setUTCDate(initialDate.getUTCDate()+1);
date.value = initialDate.toISOString().slice(0, 10);
time.value = "19:00";
let tables = [], selection, requestNumber = 0;

function tableIcon({seats, number}) {
  const wide = seats >= 6;
  const width = wide ? 62 : 40;
  const chairs = [];
  for (let i=0; i<Math.min(8, seats); i++) {
    let x = i % 2 === 0 ? -width / 2 - 8 : width / 2 + 2;
    let y = -9, w = 6, h = 18;
    if (i >= 2) {
      w = 16; h = 6;
      x = -8 + (Math.floor((i-2)/2) - (Math.ceil((Math.min(seats,8)-2)/2)-1)/2)*19;
      y = i % 2 === 0 ? -28 : 22;
    }
    chairs.push(`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="3"/>`);
  }
  return `<svg viewBox="-46 -31 92 62" aria-hidden="true">
    ${chairs.join("")}<rect x="${-width/2}" y="-19" width="${width}" height="38" rx="${seats<=2 ? 19 : 7}"/>
    <text text-anchor="middle" y="5.5">№${number}</text></svg>`;
}

function renderTables() {
  const count = Number(guests.value);
  const usable = table => table.is_available && !table.is_booked && table.seats >= count;
  if (!selection || !usable(selection)) selection = tables.find(usable);
  $("tables").replaceChildren();
  for (const table of tables) {
    const seats = countLabel(table.seats, ["місце","місця","місць"]);
    const state = !table.is_available ? "Недоступний" : table.is_booked ? "Зайнятий" : seats;
    const card = button("", () => {
      selection = table;
      renderTables();
      $("tables").querySelector('[aria-pressed="true"]').focus({preventScroll:true});
    }, "table");
    card.disabled = !usable(table);
    card.innerHTML = tableIcon(table);
    card.append(el("small", state));
    card.setAttribute("aria-pressed", selection === table);
    card.setAttribute("aria-label", "Столик №" + table.number + ", " + state);
    $("tables").append(card);
  }
  let warning = "";
  if (!date.value || !time.value || date.value + " " + time.value <= kyivNow()) {
    warning = "Виберіть майбутню дату й час за Києвом.";
  } else if (!guests.validity.valid) warning = "Вкажіть кількість гостей.";
  else if (!selection) warning = "Немає вільних столиків для такої кількості гостей на цей час.";
  $("warning").textContent = warning;
  $("submit").disabled = Boolean(warning);
  $("minus").disabled = count <= 1;
}

async function loadTables() {
  const id = ++requestNumber;
  const chosen = selection?.id;
  $("dateText").textContent = dateLabel(date.value);
  $("timeText").textContent = time.value || "––:––";
  $("submit").disabled = true;
  try {
    const query = new URLSearchParams({date:date.value, time:time.value});
    const result = date.value && time.value ? await api("tables/?" + query) : [];
    if (id !== requestNumber) return;
    tables = result;
    selection = tables.find(table => table.id === chosen);
    renderTables();
  } catch (error) {
    if (id !== requestNumber) return;
    tables = [];
    selection = null;
    $("tables").replaceChildren();
    $("warning").textContent = "Не вдалося завантажити столики. Натисніть «Оновити столики».";
  }
}

date.oninput = time.oninput = $("refreshTables").onclick = loadTables;
for (const field of [date, time]) {
  field.onclick = () => field.showPicker?.();
}
guests.oninput = renderTables;
$("minus").onclick = () => { guests.stepDown(); renderTables(); };
$("plus").onclick = () => { guests.stepUp(); renderTables(); };

function summary(item) {
  const people = countLabel(item.guests, ["гість","гості","гостей"]);
  return "Столик №" + item.table_number + " · " + people + " · " +
    item.date.split("-").reverse().join(".") + " о " + item.time;
}

function confirmBooking() {
  if (!profile) return auth(confirmBooking);
  if (!selection || $("submit").disabled) return;
  const data = {table:selection.id, guests:Number(guests.value), date:date.value, time:time.value};
  show("Підтвердьте вибір");
  const save = button("Створити бронювання", async () => {
    save.disabled = true;
    try {
      const reservation = await api("reservations/", "POST", data);
      show("Бронювання створено");
      content.append(el("p", summary(reservation)), el("p", reservation.status_display, "muted"),
        button("Мої бронювання", mine, "green primary"));
    } catch (error) { report(error); save.disabled = false; }
    await loadTables();
  }, "green primary");
  content.append(el("p", summary({...data,table_number:selection.number})), save);
}

$("visit").onsubmit = event => {
  event.preventDefault();
  renderTables();
  confirmBooking();
};

function confirmCancel(item) {
  show("Скасувати бронювання?");
  const cancel = button("Так, скасувати", async () => {
    cancel.disabled = true;
    try {
      await api("reservations/" + item.id + "/", "DELETE");
      await loadTables();
      await mine();
    } catch (error) { report(error); cancel.disabled = false; }
  }, "green primary");
  content.append(el("p", summary(item)), cancel, button("Залишити бронювання", mine, "link"));
}

async function details(id) {
  try {
    const item = await api("reservations/" + id + "/");
    show("Бронювання №" + id);
    content.append(el("p", summary(item)), el("p", item.status_display, "muted"));
    if (item.status !== "cancelled" && item.date + " " + item.time > kyivNow()) {
      content.append(button("Скасувати бронювання", () => confirmCancel(item), "link danger"));
    }
    content.append(button("До моїх бронювань", mine, "link"));
  } catch (error) { report(error); }
}

async function mine() {
  if (!profile) return auth(mine);
  show("Мої бронювання", true);
  const records = el("div");
  content.append(records);
  try {
    const list = await api("reservations/");
    if (!list.length) records.append(el("p", "У вас ще немає бронювань."));
    for (const item of list) {
      const record = el("div", null, "record");
      const row = el("div", null, "row");
      row.append(el("span", item.status_display), button("Деталі", () => details(item.id)));
      record.append(row, el("p", summary(item), "muted"));
      records.append(record);
    }
  } catch (error) { report(error); }
}
$("openMine").onclick = mine;
if (sessionStorage.getItem("access")) loadProfile().catch(report);
loadTables();
loadMenu();
