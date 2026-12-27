"use strict";

const $ = selector => document.querySelector(selector);
const offline = window.preview;
const API = location.protocol + "//" + location.hostname + ":5001";
let token = offline ? "" : sessionStorage.getItem("tutoring-token");
let me, toastTimer, revision = 0;
const labels = { PENDING: "En attente", ACCEPTED: "Acceptée", REJECTED: "Refusée" };
const names = user => [user.first_name, user.last_name].join(" ");
const money = amount => Number(amount).toLocaleString("fr-FR", {maximumFractionDigits:2}) + " €";
const date = value => new Date(value).toLocaleString("fr-FR", {
  weekday:"short", day:"numeric", month:"short", hour:"2-digit", minute:"2-digit"
});
const range = slot => date(slot.start_utc) + " – " +
  new Date(slot.end_utc).toLocaleTimeString("fr-FR", {hour:"2-digit", minute:"2-digit"});

// Escape all user-provided strings before inserting them in card templates.
function safe(value) {
  const span = document.createElement("span");
  span.textContent = value ?? "";
  return span.innerHTML;
}
function item(css = "") {
  const node = document.createElement("article");
  node.className = "item " + css;
  return node;
}
function toast(text, error = false) {
  clearTimeout(toastTimer);
  const el = $("#toast");
  el.textContent = text;
  el.hidden = false;
  el.classList.toggle("error", error);
  toastTimer = setTimeout(() => el.hidden = true, 3300);
}
function action(node, callback, event = "click") {
  node.addEventListener(event, async e => {
    e.preventDefault();
    const button = e.submitter || node;
    if (button.disabled) return;
    button.disabled = true;
    try {
      await callback(e);
    } catch (error) {
      toast(error.message, true);
    } finally {
      button.disabled = false;
    }
  });
}

async function apiJSON(path, method = "GET", data = null) {
  if (offline) return offline.request(path, method, data);
  const headers = {};
  if (token) headers.Authorization = "Bearer " + token;
  if (data) headers["Content-Type"] = "application/json";
  let response;
  try {
    response = await fetch(API + path, { method, headers, body: data ? JSON.stringify(data) : null });
  } catch {
    throw new Error("Impossible de joindre l’API locale sur le port 5001.");
  }
  const result = await response.json();
  if (!response.ok) {
    if (response.status === 401) {
      if (token) { logout(); throw new Error("Session expirée. Reconnectez-vous."); }
      throw new Error("Adresse e-mail ou mot de passe incorrect.");
    }
    const detail = result.detail;
    throw new Error(Array.isArray(detail) ? detail.map(v => v.msg).join(" · ") : detail || "Erreur de requête");
  }
  return result;
}

function logout() {
  $("#toast").hidden = true;
  token = null;
  me = null;
  revision++;
  sessionStorage.removeItem("tutoring-token");
  for (const id of ["#pageTutor", "#pageStudent", "#account"]) $(id).hidden = true;
  $("#pageAuth").hidden = false;
  $("#loginLink").click();
  $("#login").reset();
  $("#register").reset();
}
async function connect(payload, register = false) {
  const login = await apiJSON(register ? "/auth/register" : "/auth/token", "POST", payload);
  token = login.access_token;
  sessionStorage.setItem("tutoring-token", token);
  await loadAccount();
}

async function loadAccount() {
  $("#toast").hidden = true;
  me = await apiJSON("/auth/me");
  const tutor = me.role === "tutor";
  $("#pageAuth").hidden = true;
  $("#pageTutor").hidden = !tutor;
  $("#pageStudent").hidden = tutor;
  $("#account").hidden = !!offline;
  $("#who").textContent = names(me);
  $("#filters").reset();
  $("#local").checked = false;
  $("#localLabel").hidden = !me.department;
  $("#localLabel span").textContent = "Mon département (" + me.department + ")";
  $("#offerForm").reset();
  await switchTabs(tutor ? "t1" : "s1");
}

const view = {
  s1:["#offersList", () => loadOffers(false)],
  s2:["#tab_s2", () => loadBookings(false)],
  t1:["#tab_t1", () => loadOffers(true)],
  t3:["#tab_t3", () => loadBookings(true)],
  t5:["#tab_t5", loadReviews]
};

async function switchTabs(id) {
  const stamp = ++revision;
  document.querySelectorAll(".tab").forEach(button => {
    const active = button.dataset.tab === id;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
    $("#tab_" + button.dataset.tab).hidden = !active;
  });
  if (id === "t4") return loadProfile(stamp);
  if (!view[id]) return;
  const [selector, render] = view[id];
  const root = $(selector);
  root.textContent = "Chargement…";
  try {
    const cards = await render();
    if (stamp !== revision) return;
    if (id === "s1") $("#count").textContent = cards.length + " cours disponible" + (cards.length > 1 ? "s" : "");
    root.replaceChildren(...cards);
    if (!cards.length) root.textContent = ({
      s1:"Aucun cours ne correspond à ces critères.", s2:"Vous n’avez pas encore réservé de cours.",
      t1:"Publiez votre première offre dans l’onglet « Créer une offre ».",
      t3:"Aucune demande reçue pour le moment.", t5:"Aucun avis reçu pour le moment."
    })[id];
  } catch (error) {
    if (stamp === revision) root.textContent = error.message;
  }
}

async function loadOffers(tutor) {
  let list = await apiJSON(tutor ? "/offers/mine" : "/offers/");
  if (!tutor) {
    const normalize = s => s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    const q = normalize($("#offerQ").value.trim());
    const min = Number($("#priceMin").value || 0);
    const max = Number($("#priceMax").value || Infinity);
    list = list.filter(o => normalize(o.subject).includes(q === "maths" ? "math" : q) &&
                       o.price_hour >= min && o.price_hour <= max);
    const direction = $("#sortBy").value;
    if (direction) list.sort((a,b) => (a.price_hour - b.price_hour) * (direction === "asc" ? 1 : -1));
  }
  const people = new Map();
  for (const id of new Set(list.map(o => o.tutor_id))) {
    people.set(id, Promise.all([apiJSON("/users/" + id), apiJSON("/reviews/of-tutor/" + id + "/summary")]));
  }
  const cards = await Promise.all(list.map(async o => {
    const [person, rating] = await people.get(o.tutor_id);
    if (!tutor && $("#local").checked && me.department !== person.department) return null;
    return courseCard(o, person, rating, tutor);
  }));
  return cards.filter(Boolean);
}

function courseCard(o, person, rating, tutor) {
  const card = item("course");
  const symbols = new Map([["Anglais", "En"], ["Espagnol", "Es"], ["Mathématiques", "ƒx"],
                           ["Physique", "Δ"], ["Python", "Py"], ["SQL", "SQL"]]);
  const symbol = symbols.get(o.subject) || o.subject.slice(0, 2);
  const color = [...symbols.keys()].indexOf(o.subject) % 5;
  const score = rating.rating_count ? Number(rating.rating_avg).toFixed(1) + "/5 · " : "";
  const dept = person.department ? "Dép. " + person.department : "";
  card.innerHTML = '<div class="heading"><span class="symbol color' + color + '">' + safe(symbol) +
    '</span><h3>' + safe(o.subject) + '</h3><strong>' + money(o.price_hour) + '<small> / h</small></strong></div>' +
    '<p>' + safe(o.description) + '</p><div class="person"><span class="avatar">' +
    safe(person.first_name[0] + person.last_name[0]) + '</span>' + safe(names(person)) +
    '<span class="meta">' + safe(score + dept) + '</span></div>' +
    '<div class="actions"><button class="btn pri toggleSlots">Créneaux</button>' +
    (tutor ? '' : '<button class="btn book" title="Envoyer une demande sans date fixe">Sans date fixe</button>') +
    '</div><div class="slots" hidden></div>';
  if (!tutor) action(card.querySelector(".book"), () => reserve(o));
  const panel = card.querySelector(".slots");
  const button = card.querySelector(".toggleSlots");
  const fill = async () => {
    const slots = await apiJSON("/timeslots/of-offer/" + o.id);
    panel.replaceChildren();
    for (const slot of slots.filter(s => new Date(s.start_utc) > new Date())) {
      const row = document.createElement("div");
      row.className = "slot";
      row.innerHTML = '<span>' + range(slot) + '</span>';
      if (tutor || slot.is_booked) {
        row.append(slot.is_booked ? "Réservé" : "Libre");
      } else {
        const book = document.createElement("button");
        book.className = "btn pri reserve";
        book.textContent = "Réserver";
        action(book, async () => {
          try { await reserve(o, slot.id); }
          finally { if (panel.isConnected) await fill(); }
        });
        row.append(book);
      }
      panel.append(row);
    }
    if (!panel.children.length) panel.textContent = "Aucun créneau à venir.";
    if (tutor) {
      const form = document.createElement("form");
      form.innerHTML = '<label>Début<input type="datetime-local" class="slotStart" required></label>' +
        '<label>Fin<input type="datetime-local" class="slotEnd" required></label>' +
        '<button class="btn addSlot">Ajouter un créneau</button>';
      action(form, async () => {
        await apiJSON("/timeslots/", "POST", { offer_id:o.id,
          start_utc:new Date(form.querySelector(".slotStart").value).toISOString(),
          end_utc:new Date(form.querySelector(".slotEnd").value).toISOString() });
        await fill();
        toast("Créneau ajouté.");
      }, "submit");
      panel.append(form);
    }
  };
  action(button, async () => {
    if (panel.hidden) await fill();
    panel.hidden = !panel.hidden;
    button.textContent = panel.hidden ? "Créneaux" : "Fermer";
  });
  return card;
}

async function reserve(offer, timeslot_id = null) {
  await apiJSON("/bookings/", "POST", { offer_id:offer.id, timeslot_id });
  await switchTabs("s2");
  toast("Demande envoyée au tuteur.");
}

async function loadBookings(tutor) {
  const [bookings, offers] = await Promise.all([
    apiJSON("/bookings/list/" + (tutor ? "on-my-offers" : "mine")), apiJSON("/offers/")
  ]);
  return Promise.all(bookings.map(async b => {
    const offer = offers.find(o => o.id === b.offer_id);
    const [person, slots] = await Promise.all([apiJSON("/users/" + (tutor ? b.student_id : offer.tutor_id)),
      b.timeslot_id ? apiJSON("/timeslots/of-offer/" + b.offer_id) : []]);
    const slot = slots.find(s => s.id === b.timeslot_id);
    const card = item();
    card.innerHTML = '<div class="heading"><h3>' + safe(offer.subject) +
      '</h3><span class="status ' + b.status + '">' + labels[b.status] + '</span></div><p>' +
      safe(names(person)) + ' · ' + money(offer.price_hour) + '/h · ' +
      (slot ? range(slot) : b.status === "REJECTED" ? "Demande close" : "Horaire à convenir") + '</p>';
    if (!tutor && offline && b.status === "PENDING") {
      const hint = document.createElement("p");
      hint.textContent = "Pour répondre, sélectionnez « Tuteur · " + person.first_name + " » en haut de page.";
      card.append(hint);
    }
    if (tutor && b.status === "PENDING") {
      const row = document.createElement("div");
      row.className = "row";
      for (const [decision, label] of [["ACCEPT","Accepter"],["REJECT","Refuser"]]) {
        const button = document.createElement("button");
        button.className = "btn " + (decision === "ACCEPT" ? "pri" : "danger");
        button.textContent = label;
        action(button, async () => {
          await apiJSON("/bookings/" + b.id + "/" + decision, "POST");
          await switchTabs("t3");
        });
        row.append(button);
      }
      card.append(row);
    } else if (!tutor && b.status === "ACCEPTED") {
      const form = document.createElement("form");
      form.className = "row review";
      form.innerHTML = '<select class="rvRating" aria-label="Note">' +
        [5,4,3,2,1].map(n => '<option value="' + n + '">' + n + ' / 5</option>').join("") +
        '</select><input class="rvComment" aria-label="Commentaire" maxlength="1000" placeholder="Votre commentaire (facultatif)">' +
        '<button class="btn pri rvSend">Envoyer l’avis</button>';
      action(form, async () => {
        await apiJSON("/reviews/for/" + offer.tutor_id, "POST", {
          rating:Number(form.querySelector(".rvRating").value), comment:form.querySelector(".rvComment").value });
        form.replaceWith("Avis envoyé. Merci !");
      }, "submit");
      card.append(form);
      const note = document.createElement("p");
      note.className = "small";
      note.textContent = "Un nouvel avis remplace votre avis précédent pour ce tuteur.";
      card.append(note);
    }
    return card;
  }));
}

async function loadReviews() {
  const reviews = await apiJSON("/reviews/of-tutor/" + me.id);
  return reviews.map(r => {
    const card = item();
    card.innerHTML = '<h3>' + Number(r.rating) + '/5</h3><p>' + safe(r.comment) +
      '</p><div class="small">' + date(r.created_at) + '</div>';
    return card;
  });
}

async function loadProfile(stamp) {
  const profile = await apiJSON("/tutors/me/profile");
  if (stamp !== revision) return;
  $("#pf_city").value = profile.city || "";
  $("#pf_years").value = profile.years_experience ?? "";
  $("#pf_langs").value = (profile.languages || []).join(", ");
  $("#pf_bio").value = profile.bio || "";
}

action($("#profile"), async () => {
  await apiJSON("/tutors/me/profile", "PUT", {
    city:$("#pf_city").value.trim(), bio:$("#pf_bio").value.trim(),
    years_experience:$("#pf_years").value === "" ? null : Number($("#pf_years").value),
    languages:$("#pf_langs").value.split(",").map(s => s.trim()).filter(Boolean)
  });
  toast("Profil enregistré.");
}, "submit");

action($("#offerForm"), async () => {
  const subject = $("#offerSubject").value.trim();
  if (!subject) throw new Error("Indiquez une matière.");
  await apiJSON("/offers/", "POST", { subject, description:$("#offerDesc").value.trim(),
    price_hour:Number($("#offerPrice").value) });
  $("#offerForm").reset();
  await switchTabs("t1");
  toast("Offre publiée.");
}, "submit");

document.querySelectorAll(".tab").forEach(t => action(t, () => switchTabs(t.dataset.tab)));
action($("#filters"), () => switchTabs("s1"), "submit");
$("#local").onchange = () => switchTabs("s1");
$("#sortBy").onchange = () => switchTabs("s1");
$("#btnLogout").onclick = logout;
$("#registerLink").onclick = () => { $("#register").hidden = false; $("#login").hidden = true; };
$("#loginLink").onclick = () => { $("#register").hidden = true; $("#login").hidden = false; };
for (const form of [$("#login"), $("#register")]) {
  action(form, () => {
    const data = Object.fromEntries(new FormData(form));
    if (!data.postal_code) delete data.postal_code;
    return connect(data, form.id === "register");
  }, "submit");
}
document.querySelectorAll("[data-demo]").forEach(b =>
  action(b, () => connect({email:b.dataset.demo + "@example.com", password:"pass"})));

async function boot() {
  if (offline) {
    $("#offline").hidden = false;
    $("#mode").textContent = "Données fictives · Actualisez la page pour réinitialiser la démo.";
    const select = $("#as");
    for (const person of offline.people) {
      const role = person.role === "student" ? "Élève" : "Tuteur";
      select.add(new Option(role + " · " + person.first_name, person.id));
    }
    select.onchange = async () => {
      offline.switchUser(select.value);
      await loadAccount();
      if (me.role === "tutor") await switchTabs("t3");
    };
    return loadAccount();
  }
  $("#mode").textContent = "FastAPI · PostgreSQL";
  if (token) return loadAccount();
  logout();
}
boot().catch(error => {
  if (!offline) logout();
  toast(error.message, true);
});
