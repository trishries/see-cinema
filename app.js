/**
 * SEE CINEMA — frontend
 * Fetches live data from /api/showtimes; falls back to MOCK on failure.
 */

// ── Venue order / metadata (must match backend VENUES list) ───────────────
const VENUES = [
  { id:'filmforum',  name:'Film Forum',             hood:'SoHo',              url:'https://filmforum.org/films' },
  { id:'ifc',        name:'IFC Center',             hood:'Greenwich Village',  url:'https://www.ifccenter.com/films/' },
  { id:'anthology',  name:'Anthology Film Archives',hood:'East Village',       url:'https://anthologyfilmarchives.org/film_screenings' },
  { id:'quad',       name:'Quad Cinema',            hood:'Greenwich Village',  url:'https://quadcinema.com/movies/' },
  { id:'paris',      name:'Paris Theater',          hood:'Midtown',            url:'https://paristheaternyc.com/' },
  { id:'metrograph', name:'Metrograph',             hood:'Lower East Side',    url:'https://metrograph.com/calendar/' },
  { id:'angelika',   name:'Angelika',               hood:'SoHo',              url:'https://www.angelikafilmcenter.com/nyc' },
];

// ── MOCK data — shown while API loads or on failure ───────────────────────
const MOCK = {
  filmforum: [
    { title:"Jeanne Dielman, 23 Commerce Quay", director:"Chantal Akerman", year:"1975", runtime:"3h 21m", type:"revival", synopsis:"Akerman's monumental portrait of a Brussels housewife. Three days of domestic routine observed in hypnotic real time, building to a shattering conclusion.", times:["12:00pm","4:30pm","8:30pm"] },
    { title:"A Complete Unknown", director:"James Mangold", year:"2024", runtime:"2h 21m", type:"new", synopsis:"The story of Bob Dylan's explosive rise in the New York folk scene in the early 1960s, culminating in his controversial embrace of electric rock.", times:["1:15pm","4:00pm","7:00pm","9:45pm"] },
    { title:"35mm Preservation Series", director:"Various", year:"", runtime:"", type:"series", synopsis:"A rotating program of 35mm prints from the Film Forum vault, presented with introductions by archivists and filmmakers.", times:["3:00pm","7:30pm"] },
  ],
  ifc: [
    { title:"The Brutalist", director:"Brady Corbet", year:"2024", runtime:"3h 35m", type:"new", synopsis:"An epic portrait of Hungarian-Jewish architect László Tóth who emigrates to America after WWII, spanning decades of ambition, trauma, and creation.", times:["11:00am","3:30pm","7:45pm"] },
    { title:"Nosferatu", director:"Robert Eggers", year:"2024", runtime:"2h 12m", type:"new", synopsis:"Eggers' ravishing gothic reimagining of the 1922 vampire classic, shot in bleached shadows with a ferocious central performance.", times:["1:00pm","4:15pm","7:00pm","9:30pm"] },
    { title:"Blue Velvet", director:"David Lynch", year:"1986", runtime:"2h", type:"revival", synopsis:"Lynch's masterwork of suburban dread. A severed ear found in a field opens a portal into a violent, dreamlike underworld beneath a picturesque American town.", times:["5:30pm","9:00pm"] },
  ],
  anthology: [
    { title:"Maya Deren: Meshes of the Afternoon", director:"Maya Deren", year:"1943", runtime:"14m", type:"series", synopsis:"Part of the ongoing Essential Cinema retrospective. Deren's landmark experimental short, presented alongside other foundational works of the American avant-garde.", times:["6:00pm","8:00pm"] },
    { title:"Wavelength", director:"Michael Snow", year:"1967", runtime:"45m", type:"revival", synopsis:"A single 45-minute zoom across a Manhattan loft. Snow's structural landmark remains one of the most discussed and polarizing works in experimental film.", times:["7:30pm"] },
  ],
  quad: [
    { title:"Hard to Be a God", director:"Aleksei German", year:"2013", runtime:"2h 57m", type:"revival", synopsis:"German's final film, 15 years in the making. An overwhelming, viscerally immersive journey through a medieval-like alien civilization drowning in filth and chaos.", times:["1:00pm","5:00pm","9:00pm"] },
    { title:"Dune: Part Two", director:"Denis Villeneuve", year:"2024", runtime:"2h 46m", type:"new", synopsis:"The conclusion of Villeneuve's adaptation of Herbert's novel. Paul Atreides unites with the Fremen and rides to war against the forces that destroyed his family.", times:["2:00pm","6:00pm"] },
  ],
  paris: [
    { title:"A Real Pain", director:"Jesse Eisenberg", year:"2024", runtime:"1h 30m", type:"new", synopsis:"Two cousins reunite for a tour through Poland to honor their late grandmother. A tender, funny, and quietly devastating portrait of grief, memory, and family.", times:["12:30pm","2:45pm","5:00pm","7:15pm","9:30pm"] },
  ],
  metrograph: [
    { title:"Yi Yi", director:"Edward Yang", year:"2000", runtime:"2h 53m", type:"revival", synopsis:"Yang's masterpiece follows a Taipei family through a year of small crises and quiet revelations. One of the great films about the texture of modern urban life.", times:["11:30am","4:00pm","8:00pm"] },
    { title:"Microhabitat", director:"Jeon Go-woon", year:"2017", runtime:"1h 46m", type:"revival", synopsis:"A Korean woman chooses cigarettes and whiskey over rent, couch-surfing through her old friends' apartments. Wry and aching in equal measure.", times:["2:00pm","6:30pm"] },
    { title:"Metrograph Selects: Hong Sang-soo", director:"Hong Sang-soo", year:"Various", runtime:"", type:"series", synopsis:"A weekend retrospective of five Hong features, presented in 35mm where available. The full program runs Friday through Sunday.", times:["1:00pm","5:30pm","9:15pm"] },
  ],
  angelika: [
    { title:"Anora", director:"Sean Baker", year:"2024", runtime:"2h 19m", type:"new", synopsis:"Palme d'Or winner. A young sex worker from Brooklyn marries the son of a Russian oligarch, setting off a chaotic series of events that tests everyone's limits.", times:["11:15am","1:45pm","4:30pm","7:00pm","9:45pm"] },
    { title:"All We Imagine as Light", director:"Payal Kapadia", year:"2024", runtime:"1h 58m", type:"new", synopsis:"Two nurses in Mumbai — one longing for an absent husband, one pursuing a secret romance — journey to a coastal village and find unexpected freedom.", times:["12:00pm","2:30pm","5:00pm","7:30pm"] },
  ],
};

// ── State ─────────────────────────────────────────────────────────────────
const TAG_CLASS = { new:'tag-new', revival:'tag-revival', series:'tag-series', special:'tag-special' };
let active = new Set(VENUES.map(v => v.id));
let currentData = null;  // live API data or null (→ use MOCK)
let isLoading = false;
let currentFilm = null;
let currentVenue = null;

// ── Date header ───────────────────────────────────────────────────────────
const dn = new Date();
document.getElementById('hdate').textContent =
  dn.toLocaleDateString('en-US', { weekday:'long', month:'long', day:'numeric', year:'numeric' });

// ── API config ────────────────────────────────────────────────────────────
// Set window.API_BASE to your backend URL when hosting frontend separately,
// e.g. add to index.html: <script>window.API_BASE="https://your-app.onrender.com"</script>
const API_BASE = window.API_BASE || '';

// ── API fetch ─────────────────────────────────────────────────────────────
async function fetchShowtimes() {
  const today = dn.toISOString().split('T')[0];
  const resp = await fetch(`${API_BASE}/api/showtimes?date_param=${today}`);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

async function loadData() {
  isLoading = true;
  renderListings();   // show skeletons immediately

  try {
    const data = await fetchShowtimes();
    // Convert API response to per-venue film arrays keyed by slug
    currentData = {};
    for (const venue of data.venues) {
      currentData[venue.slug] = venue.films || [];
    }
    setStatus(`live · updated ${new Date().toLocaleTimeString('en-US', {hour:'numeric', minute:'2-digit'})}`);
  } catch (err) {
    console.warn('API unavailable, using mock data:', err.message);
    currentData = null;
    setStatus('showing preview data · backend offline');
  }

  isLoading = false;
  renderListings();
}

function setStatus(msg) {
  const bar = document.getElementById('status-bar');
  document.getElementById('status-msg').textContent = msg;
  bar.style.display = 'flex';
}

async function triggerRefresh() {
  const btn = document.getElementById('refresh-btn');
  btn.disabled = true;
  btn.textContent = '↺ Refreshing…';
  try {
    await fetch(`${API_BASE}/api/refresh`, { method: 'POST' });
    // Wait a moment then reload data
    setTimeout(() => loadData().finally(() => {
      btn.disabled = false;
      btn.textContent = '↺ Refresh';
    }), 3000);
  } catch {
    btn.disabled = false;
    btn.textContent = '↺ Refresh';
  }
}

// ── Filters ───────────────────────────────────────────────────────────────
function renderFilters() {
  const el = document.getElementById('filters');
  el.innerHTML = '';

  const allBtn = document.createElement('button');
  allBtn.className = 'f-btn' + (active.size === VENUES.length ? ' active' : '');
  allBtn.textContent = 'All Venues';
  allBtn.onclick = () => { active = new Set(VENUES.map(v => v.id)); renderFilters(); renderListings(); };
  el.appendChild(allBtn);

  VENUES.forEach(v => {
    const b = document.createElement('button');
    b.className = 'f-btn' + (active.has(v.id) ? ' active' : '');
    b.textContent = v.name;
    b.onclick = () => {
      if (active.size === 1 && active.has(v.id)) return;  // keep at least one
      if (active.has(v.id)) active.delete(v.id);
      else active.add(v.id);
      renderFilters();
      renderListings();
    };
    el.appendChild(b);
  });
}

// ── Listings ──────────────────────────────────────────────────────────────
function getFilmsForVenue(venueId) {
  if (isLoading) return null;               // null → show skeleton
  if (currentData) return currentData[venueId] || [];
  return MOCK[venueId] || [];
}

function renderListings() {
  const el = document.getElementById('listings');
  el.innerHTML = '';

  VENUES.filter(v => active.has(v.id)).forEach(v => {
    const films = getFilmsForVenue(v.id);
    const sec = document.createElement('div');
    sec.className = 'venue-section';

    sec.innerHTML = `<div class="venue-header">
      <span class="vname">${v.name.toUpperCase()}</span>
      <span class="vhood">${v.hood}</span>
      <a class="vlink" href="${v.url}" target="_blank" rel="noopener">↗ site</a>
    </div>`;

    const list = document.createElement('div');
    list.className = 'films-list';

    if (films === null) {
      // Loading skeleton
      for (let i = 0; i < 2; i++) {
        list.innerHTML += `<div class="loading-row">
          <div class="skeleton title"></div>
          <div class="skeleton meta"></div>
          <div class="skeleton times"></div>
        </div>`;
      }
    } else if (films.length === 0) {
      list.innerHTML = `<div class="empty-venue">No showtimes found · data may still be loading</div>`;
    } else {
      films.forEach(film => {
        const row = document.createElement('div');
        row.className = 'film-row';
        const tc = TAG_CLASS[film.type] || 'tag-new';
        const meta = [film.director, film.year, film.runtime].filter(Boolean).join(' · ');
        const badge = film.type
          ? `<span class="film-tag ${tc}">${film.type}</span>`
          : '';
        row.innerHTML = `
          <div class="film-title-row">
            <span class="film-title">${esc(film.title)}</span>
            ${badge}
          </div>
          <div class="film-meta">${esc(meta)}</div>
          <div class="times-row">${renderTimes(film)}</div>`;
        row.addEventListener('click', e => {
          // Don't open drawer if user clicked a time pill link
          if (e.target.tagName === 'A') return;
          openDrawer(film, v);
        });
        list.appendChild(row);
      });
    }

    sec.appendChild(list);
    el.appendChild(sec);
  });
}

function renderTimes(film) {
  const times = film.times || [];
  const urls  = film.ticket_urls || [];
  return times.map((t, i) => {
    const url = urls[i] || film.film_url || '';
    if (url) {
      return `<a class="t-pill" href="${esc(url)}" target="_blank" rel="noopener">${esc(t)}</a>`;
    }
    return `<span class="t-pill">${esc(t)}</span>`;
  }).join('');
}

// ── Drawer ────────────────────────────────────────────────────────────────
function openDrawer(film, venue) {
  currentFilm = film;
  currentVenue = venue;

  const tc = TAG_CLASS[film.type] || 'tag-new';
  const tagEl = document.getElementById('d-tag');
  tagEl.className = `film-tag ${tc}`;
  tagEl.textContent = film.type || 'now showing';

  document.getElementById('d-title').textContent = film.title;
  document.getElementById('d-venue').textContent =
    venue.name.toUpperCase() + ' · ' + venue.hood;
  document.getElementById('d-synopsis').textContent = film.synopsis || '';

  const timesEl = document.getElementById('d-times');
  timesEl.innerHTML = renderTimes(film);

  document.getElementById('d-cal').onclick = () => addCal(film, venue);

  const dr = document.getElementById('drawer');
  dr.classList.add('open');
}

function closeDrawer() {
  document.getElementById('drawer').classList.remove('open');
}

// ── Google Calendar ────────────────────────────────────────────────────────
function addCal(film, venue) {
  const d = new Date();
  const p = n => String(n).padStart(2, '0');
  const base = `${d.getFullYear()}${p(d.getMonth()+1)}${p(d.getDate())}`;
  const dt = `${base}T200000`;
  const de = `${base}T220000`;
  const url = 'https://calendar.google.com/calendar/render?action=TEMPLATE'
    + `&text=${encodeURIComponent(film.title + ' @ ' + venue.name)}`
    + `&dates=${dt}/${de}`
    + `&details=${encodeURIComponent((film.synopsis || '').slice(0, 200))}`
    + `&location=${encodeURIComponent(venue.name + ', New York, NY')}`;
  window.open(url, '_blank');
}

// ── Utility ───────────────────────────────────────────────────────────────
function esc(s) {
  return String(s || '')
    .replace(/&/g,'&amp;')
    .replace(/</g,'&lt;')
    .replace(/>/g,'&gt;')
    .replace(/"/g,'&quot;');
}

// ── Init ──────────────────────────────────────────────────────────────────
renderFilters();
loadData();

// Auto-refresh every 30 min (picks up APScheduler updates)
setInterval(loadData, 30 * 60 * 1000);
