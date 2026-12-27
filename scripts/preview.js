/* Included only in the self-contained HTML. All changes live in this tab. */
function makePreview(sample) {
  const people = [sample.student, ...sample.tutors].map((row, i) => ({
    ...row, id:String(i), department:row.postal_code.slice(0, 2), role:i ? "tutor" : "student"
  }));
  let me = people[0], nextId = 100;
  const offers = sample.offers.map((o, i) => ({...o, id:"offer" + i, tutor_id:String(o.teacher + 1)}));
  const slots = [], bookings = [], reviews = [];
  for (const [i, o] of offers.entries()) {
    for (const days of [1, 3]) {
      const start = new Date();
      start.setUTCDate(start.getUTCDate() + days);
      start.setUTCHours(9 + i, 0, 0, 0);
      slots.push({id:String(nextId++), offer_id:o.id, is_booked:false, start_utc:start.toISOString(),
        end_utc:new Date(+start + 3600000).toISOString()});
    }
  }
  const offer = id => offers.find(o => o.id === id);
  const own = o => o.tutor_id === me.id;
  const id = () => String(nextId++);

  function request(path, method, data) {
    const parts = path.split("/");
    const last = parts.at(-1);
    if (path === "/auth/me") return me;
    if (path.startsWith("/users/")) return people.find(u => u.id === last);
    if (path === "/tutors/me/profile") return method === "PUT" ? Object.assign(me, data) : me;
    if (path === "/offers/mine") return offers.filter(own);
    if (path === "/offers/") {
      if (method === "GET") return [...offers];
      const row = {...data, id:id(), tutor_id:me.id};
      offers.push(row);
      return row;
    }
    if (path.startsWith("/timeslots/of-offer/")) {
      return slots.filter(s => s.offer_id === last).sort((a,b) => a.start_utc.localeCompare(b.start_utc));
    }
    if (path === "/timeslots/") {
      if (data.start_utc >= data.end_utc || new Date(data.start_utc) <= new Date())
        throw new Error("Choisissez une plage horaire à venir.");
      if (slots.some(s => own(offer(s.offer_id)) && s.end_utc > data.start_utc && s.start_utc < data.end_utc))
        throw new Error("Un autre cours occupe déjà cet horaire.");
      const row = {...data, id:id(), is_booked:false};
      slots.push(row);
      return row;
    }
    if (path === "/bookings/list/mine") return bookings.filter(b => b.student_id === me.id);
    if (path === "/bookings/list/on-my-offers") return bookings.filter(b => own(offer(b.offer_id)));
    if (path === "/bookings/") {
      const slot = slots.find(s => s.id === data.timeslot_id);
      if (slot?.is_booked) throw new Error("Ce créneau est déjà réservé.");
      if (slot) slot.is_booked = true;
      const row = {...data, id:id(), student_id:me.id, status:"PENDING"};
      bookings.unshift(row);
      return row;
    }
    if (path.startsWith("/bookings/")) {
      const row = bookings.find(b => b.id === parts[2]);
      if (row.status !== "PENDING" || !own(offer(row.offer_id))) throw new Error("Demande indisponible.");
      row.status = last === "ACCEPT" ? "ACCEPTED" : "REJECTED";
      if (last === "REJECT" && row.timeslot_id) {
        slots.find(s => s.id === row.timeslot_id).is_booked = false;
        row.timeslot_id = null;
      }
      return row;
    }
    if (path.startsWith("/reviews/for/")) {
      const row = {...data, tutor_id:last, created_at:new Date().toISOString()};
      const previous = reviews.findIndex(r => r.tutor_id === last);
      if (previous !== -1) reviews.splice(previous, 1);
      reviews.unshift(row);
      return row;
    }
    if (path.startsWith("/reviews/of-tutor/")) {
      const rows = reviews.filter(r => r.tutor_id === parts[3]);
      if (last !== "summary") return rows;
      return {rating_count:rows.length, rating_avg:rows.length ? rows.reduce((v,r) => v+r.rating,0)/rows.length : null};
    }
    throw new Error("Fonction indisponible dans la démo.");
  }
  return {request, people, switchUser(key) { me = people.find(u => u.id === key); }};
}
