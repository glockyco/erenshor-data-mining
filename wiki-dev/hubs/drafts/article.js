({ lead, note, jump, kind, layout, people, compare, book, replaceParagraphs }) => {
 const root = document.querySelector('#mw-content-text > .mw-parser-output');
 const box = root.querySelector('aside.portable-infobox');
 const quest = box.classList.contains('pi-type-Quest');
 const make = (tag, cls, text) => {
  const node = document.createElement(tag);
  node.className = cls;
  if (text) node.textContent = text;
  return node;
 };
 const link = (hash, text) => {
  const a = make('a', '', text);
  a.href = '#' + hash;
  return a;
 };
 const fragment = html => {
  const t = document.createElement('template');
  t.innerHTML = html;
  return t.content.querySelector('.mw-parser-output');
 };
 const original = [...root.querySelectorAll(':scope > p')];
 const pictures = [...box.querySelectorAll('figure')];
 const steps = [...root.querySelectorAll('.erenshor-quest-step')];
 const nav = root.querySelector('.detail-parent');
 nav.removeAttribute('style');
 nav.className = 'cp-nav';
 const main = make('div','article-study');
 const card = make('aside','cp-card');
 const facts = make('div','facts');
 const body = make('div','study-body');
 const intro = fragment(lead);
 const overview = make('div','overview');
 overview.append(...intro.childNodes);
 const title = box.querySelector('.pi-title').textContent;
 card.append(make('div','cp-name',title));
 for (const fig of pictures) {
  const photo = make('div','cp-photo');
  const img = fig.querySelector('img');
  const caption = fig.querySelector('figcaption')?.textContent.trim();
  if (!img || !img.naturalWidth) throw Error('Missing picture ' + title);
  img.alt = caption && caption !== 'Render' ? caption : title;
  photo.append(fig.querySelector('a') || img);
  if (caption && !['Render','Screenshot',title].includes(caption)) photo.append(make('div','caption',caption));
  card.append(photo);
 }
 const rows = new Map();
 const acquisition = make('section','sources');
 const requires = make('section','progress');
 const head = (node,id,label) => {
  node.id = id;
  node.append(make('h2','',label));
 };
 head(acquisition,'Sources','Where to get it');
 head(requires,'Connections','Quest progression');
 let group;
 for (const field of box.querySelectorAll('.pi-header,.pi-data')) {
  if (field.matches('.pi-header')) { group = field.textContent.trim(); continue; }
  const label = field.querySelector('.pi-data-label')?.textContent.trim();
  const value = field.querySelector('.pi-data-value');
  if (!value) throw Error('Unrecognized infobox row');
  if (!label) { facts.append(value); continue; }
  if (label === 'Map') {
   const more = make('span','');
   const map = value.querySelector('a');
   map.textContent = 'Interactive map';
   more.append(map);
   nav.append(more);
   continue;
  }
  if (label === 'Browse') {
   [...value.querySelectorAll('a')].filter(a=>!a.textContent.startsWith('All ')).forEach(a=>body.append(a));
   continue;
  }
  if (label === 'Other sources' && value.innerText.trim() === rows.get('Reward from')?.textContent.trim()) continue;
  const row = make('div','cp-row');
  const name = make('strong','',label);
  const content = make('div','values');
  content.append(...value.childNodes);
  row.append(name,content);
  rows.set(label,content);
  if (!quest && ['Dropped by','Sold by','Auction House','Obtained by using'].includes(label)) {
   acquisition.append(row);
  } else if (quest && group === 'Progression') {
   requires.append(row);
  } else {
   if (group && group !== 'Details') facts.append(make('div','cp-sub',group));
   group = null;
   facts.append(row);
  }
 }
 const related = make('nav','related');
 related.append(...body.children);
 const tab = root.querySelector('.item-tooltip-quality-set');
 const tool = tab || root.querySelector(':scope > .item-tooltip');
 if (!quest && !tool) throw Error('Missing item card');
 const before = root.querySelector(':scope > .erenshor-quest-journal');
 if (replaceParagraphs) {
  if (original.length!==replaceParagraphs.length ||
      original.some((node,i)=>!node.innerText.trim().startsWith(replaceParagraphs[i]))) {
   throw Error('Review changed article prose before trying the new copy');
  }
  original.forEach(node=>node.remove());
 }
 if (book) {
  const quote = root.querySelector(':scope > blockquote');
  const blocks = [...quote.querySelectorAll(':scope > p')];
  if (!blocks.length || original.length!==blocks.length ||
      original.some((node,i)=>node.attributes.length || node.innerHTML.trim()!==blocks[i].innerHTML.trim())) {
   throw Error('Transcriptions differ. Retain both for editorial review.');
  }
  original.forEach(node=>node.remove());
  quote.classList.add('book');
  for (const paragraph of blocks) {
   if (/^Entry [0-9]+:$/.test(paragraph.textContent)) paragraph.classList.add('entry-title');
  }
 }
 if (quest && original.length) original[0].remove();
 box.replaceWith(main);
 main.append(overview,card,body);
 card.append(facts);
 while (main.nextSibling) body.append(main.nextSibling);
 if (tool) {
  const game = make('section','game');
  game.append(tool);
  const guide = body.querySelector('.item-quality-guide');
  if (guide) game.append(guide);
  body.prepend(game);
 }
 if (acquisition.children.length > 1) body.append(acquisition);
 if (!quest) {
  main.classList.add('item-article', layout);
  const game = body.querySelector('.game');
  const first = game.querySelector('.item-tooltip');
  const field = (label, value) => {
   const row = make('div','cp-row');
   row.append(make('strong','',label),value);
   return row;
  };
  if (tab) {
   const identity = first.querySelector('.item-tooltip-type a');
   const classes = [...first.querySelectorAll('.item-tooltip-class')].map(e=>e.textContent);
   const detail = make('div','identity');
   detail.append(field('Type',kind),field('Slot',identity.cloneNode(true)),field('Classes',classes.join(', ')));
   const proc = first.querySelector('.item-tooltip-proc-name');
   if (proc) detail.append(field('On attack',proc.querySelector('.erenshor-link').cloneNode(true)));
   card.append(detail);
   card.append(facts);
   const guide = game.querySelector('.item-quality-guide');
   const heading = make('div','equipment-title');
   heading.id = 'Quality';
   heading.append(make('h2','','Item quality'));
   if (guide) heading.append(guide);
   game.prepend(heading);
  }
  if (tab) card.classList.add('equipment');
  const trade = make('div','trade');
  for (const key of ['Buy','Sell']) {
   const value = rows.get(key);
   if (!value) continue;
   const cell = value.parentNode;
   value.textContent = Number(value.textContent.replaceAll(',','')).toLocaleString('en-US')+' gold';
   trade.append(cell);
  }
  if (trade.children.length) {
   facts.append(make('div','cp-sub','Trade'),trade);
   if (rows.has('Auction House')) {
    const auction = make('div','auction');
    auction.append('Simulated players may list this on the ',rows.get('Auction House').querySelector('a'),'.');
    facts.append(auction);
   }
  }
  acquisition.replaceChildren();
  const sources = ['Sold by','Dropped by'].filter(key=>rows.has(key));
  const compact = layout==='reference-first' && sources.length===1 && !rows.get(sources[0]).querySelector('.item-more') &&
    rows.get(sources[0]).querySelectorAll('.erenshor-link--character').length<=2;
  for (const key of sources) {
   const vendors = key==='Sold by';
   const content = rows.get(key);
   if (content.querySelector('.item-more')) {
    const title = vendors ? 'Vendors' : 'Drops';
    const more = content.querySelector('.item-more');
    const hidden = more.querySelector('.mw-collapsible-content') || more;
    const entries = make('ul','conditions');
    const addLines = parent => {
     let row = make('li','');
     for (const node of [...parent.childNodes]) {
      if (node.nodeName==='BR') {
       if (row.textContent.trim()) entries.append(row);
       row = make('li','');
      } else row.append(node);
     }
     if (row.textContent.trim()) entries.append(row);
    };
    more.remove();
    addLines(content);
    addLines(hidden);
    const group = make('section','catalogue');
    group.append(make('h2','',title));
    const show = make('ul','conditions');
    show.append(...[...entries.children].slice(0,5));
    const details = make('details','');
    details.append(make('summary','',vendors?'More vendors ('+entries.children.length+')':'More drops ('+entries.children.length+')'),entries);
    group.append(show,details);
    acquisition.append(group);
    continue;
   }
   const list = make('ul','people');
   for (const person of rows.get(key).querySelectorAll('.erenshor-link--character')) {
    const name = person.dataset.erenshorPage;
    const profile = fragment(people[name]);
    const entry = make('li','person');
    const info = make('div','person-info');
    const chance = person.nextSibling?.textContent.match(/\(([\d.]+%)\)/);
    if (!vendors && !chance) throw Error('Missing drop chance for '+name);
    info.append(person,profile.querySelector('.region'));
    entry.append(profile.querySelector('.portrait'),info);
    if (chance) entry.append(make('strong','rate',chance[1]));
    list.append(entry);
   }
   if (!list.children.length) throw Error('Missing sources for '+title);
   if (compact) {
    facts.prepend(make('div','cp-sub',vendors?key:'Dropped by · Chance per kill'),list);
   } else {
    const heading = make('div','source-heading');
    heading.append(make('h2','',vendors?'Vendors':'Dropped by'));
    if (!vendors) heading.append(make('span','','Chance per kill'));
    acquisition.append(heading,list);
   }
  }
  const other = rows.get('Obtained by using');
  if (other) acquisition.append(make('h2','','From items'),other);
  if (!acquisition.children.length) acquisition.remove();
  else if (layout==='guide-first') body.prepend(acquisition);

 }

 if (note) {
  const section = fragment(note);
  body.append(...section.childNodes);
 }
 if (requires.children.length > 1) {
  const chain = body.querySelector('#Quest_chain')?.closest('h2');
  if (chain) {
   requires.firstElementChild.remove();
   chain.after(requires);
  } else body.append(requires);
 }
 if (steps.length) {
  steps.forEach((s,i)=>{ if (!s.id) s.id = 'Route_'+(i+1); });
  if (jump) overview.append(link(steps[jump[1]-1].id,jump[0]));
 }
 for (const [id,label] of [['Sources','Sources'],['Quality','Item quality'],['Walkthrough','Walkthrough'],['Connections','Progression'],['Quest_chain','Quest chain'],['Notes','Notes']]) {

  if (id==='Connections' && body.querySelector('#Quest_chain')) continue;
  if (body.querySelector('#'+id)) nav.insertBefore(link(id,label),nav.querySelector('span'));
 }
 if (compare==='pages' && layout==='reference-first') {
  const paragraph = steps[0].querySelector('.erenshor-quest-step-content > p');
  const pages = [...paragraph.querySelectorAll(':scope > .erenshor-link--item')];
  if (pages.length!==7) throw Error('Review journal page count');
  const table = make('table','ledger');
  table.id = 'Journal_pages';
  const header = table.createTHead().insertRow();
  for (const label of ['Page','Boss','Zone']) {
   const cell = make('th','',label);
   cell.scope = 'col';
   header.append(cell);
  }
  const tbody = table.createTBody();
  for (const [i,page] of pages.entries()) {
   const refs = [];
   for (let n=page.nextElementSibling; n && n!==pages[i+1]; n=n.nextElementSibling) {
    if (n.matches('a')) refs.push(n);
   }
   if (refs.length<2 || !page.innerText.includes('Pg. '+(i+1))) throw Error('Check journal sources');
   const row = tbody.insertRow();
   const th = make('th','');
   th.scope = 'row';
   const label = [...page.querySelectorAll('a')].find(a=>a.textContent.includes('Pg. '));
   label.textContent = 'Page '+(i+1);
   th.append(page);
   row.append(th);
   row.insertCell().append(refs.shift());
   const zones = row.insertCell();
   for (const ref of refs) {
    if (zones.children.length) zones.append(' or ');
    zones.append(ref);
   }
  }
  if (paragraph.querySelector('a')) throw Error('Unaccounted quest link');
  paragraph.textContent = 'Each boss always drops its page. Pick them up in any order as you travel.';
  paragraph.after(table);
  steps[0].classList.add('collection');
  rows.get('Bring').replaceChildren(link('Journal_pages','All seven journal pages'));
 }
 if (title==='Malaroth Food') {
  const outcomes = make('section','recipes');
  const input = rows.get('Bring'), output = rows.get('Items');
  const items = [...input.querySelectorAll('.erenshor-link--item')];
  const rewards = [...output.querySelectorAll('.erenshor-link--item')];
  if (items.length!==7 || rewards.length!==2) throw Error('Review recipe variants');
  const base = items.slice(0,3);
  if (!base.every((item,i)=>item.dataset.erenshorKey===items[i+3].dataset.erenshorKey)) throw Error('Review ingredients');
  const summons = ['Shivunax','Demented Malaroth'].map(name =>
   overview.querySelector('a[title="'+name+'"]').cloneNode(true));
  head(outcomes,'Recipes','Baking oven recipes');
  outcomes.append(make('p','','Trade one of each ingredient to the oven at the same time.'));
  if (layout==='guide-first') {
   const pair = make('div','feeds');
   for (const [i,reward] of rewards.entries()) {
    const recipe = make('section','feed');
    const heading = make('h3','');
    heading.append(reward);
    const list = make('ul','');
    for (const ingredient of i ? items.slice(3) : base) {
     const li = make('li','');
     li.append(ingredient);
     list.append(li);
    }
    const result = make('div','summons','Summons ');
    result.append(summons[i]);
    recipe.append(heading,list,result);
    pair.append(recipe);
   }
   outcomes.append(pair);
  } else {
   const table = make('table','ingredients');
   const header = table.createTHead().insertRow();
   for (const text of ['Ingredient',...rewards]) {
    const th = make('th','');
    th.scope = 'col';
    th.append(text);
    header.append(th);
   }
   const tbody = table.createTBody();
   for (const item of [...base,items[6]]) {
    const row = tbody.insertRow();
    const th = make('th','');
    th.scope = 'row';
    th.append(item);
    row.append(th);
    row.insertCell().textContent = item===items[6]?'—':'1';
    row.insertCell().textContent = '1';
   }
   const result = table.createTFoot().insertRow();
   const label = make('th','','Summons');
   label.scope = 'row';
   result.append(label);
   for (const creature of summons) result.insertCell().append(creature);
   outcomes.append(table);
  }
  input.parentNode.remove();
  output.parentNode.previousElementSibling.remove();
  output.parentNode.remove();
  const row = make('div','cp-row');
  row.append(make('strong','','Recipes'),link('Recipes','Compare feeds'));
  facts.append(row);
  before.before(outcomes);

 }
 if (quest) {
  const journals=[...body.querySelectorAll('.erenshor-quest-journal')];
  if (journals.length>1) {
   const details=make('details','entries');
   details.append(make('summary','','Journal entries'));
   journals[0].before(details);
   details.append(...journals);
  }
 }
 if (related.children.length) body.append(related);
 if (quest && matchMedia('(max-width:760px)').matches) {
  const info=make('details','reference');
  info.append(make('summary','','Quest details'));
  info.append(facts);
  card.append(info);
 }
 return {steps:steps.length,quest};
}
