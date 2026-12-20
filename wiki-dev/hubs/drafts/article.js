({ profile, lead, note, jump, layout, people, compare, book, replaceParagraphs, collection }) => {

// Rank the complete list before folding it. Stable ties retain the source order.
function rankSources(list) {
 const chance = row => Number(row.querySelector('.rate strong, strong.rate').textContent.slice(0,-1));
 list.replaceChildren(...[...list.children].sort((a,b)=>chance(b)-chance(a)));
}

function personRow(art, who, region, chance) {
 const entry = make('li','person');
 const info = make('div','person-info');
 info.append(who,region);
 entry.append(art,info);
 if (chance) entry.append(make('strong','rate',chance));
 return entry;
}

// Only homogeneous, unconditional drops are comparable. Leave mixed or qualified prose intact.
function questDrops(block) {
 const lines = [[]];
 for (const n of block.childNodes) {
  if (n.nodeName==='BR') lines.push([]);
  else lines.at(-1).push(n);
 }
 const last = lines.at(-1);
 const more = last.length===1 && last[0].matches?.('a') && last[0].textContent==='See all sources';
 if (more) lines.pop();
 if (!lines.length) return;
 const drops = [];
 for (const line of lines) {
  const [who,preposition,zone,text] = line;
  if (line.length!==4 || !who.matches?.('.erenshor-link--character') ||
      preposition.textContent!==' in ' || !zone.matches?.('.erenshor-link--zone')) return;
  const rate = text.textContent.match(/^ drops it \(([0-9]+(?:\.[0-9]+)?%)\)$/);
  if (!rate) return;
  drops.push({who,zone,rate:rate[1]});
 }
 const list = make('ul','people');
 for (const {who,zone,rate} of drops) {
  const region = make('div','region');
  region.append(zone);
  const art = fragment(people[who.dataset.erenshorPage]).querySelector('.portrait');
  list.append(personRow(art,who,region,rate));
 }
 rankSources(list);
 const header = make('div','source-heading');
 header.append(make('strong','','Dropped by'),make('span','','Chance per kill'));
 block.replaceChildren(header,list);
 if (more) block.append(last[0]);
}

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
 const steps = [...root.querySelectorAll('.erenshor-quest-step')];
 const nav = root.querySelector('.detail-parent');
 nav.removeAttribute('style');
 nav.className = 'cp-nav';
 const main = make('div',quest ? 'article-study cp-quest' : 'article-study');
 const rendered = fragment(profile);
 const card = rendered.querySelector(quest ? '.cp-quest-card' : '.cp-item-card');
 if (!card) throw Error('Missing native profile');
 const body = make('div','study-body');
 const intro = fragment(lead);
 const overview = make('div','overview');
 overview.append(...intro.childNodes);
 const title = box.querySelector('.pi-title').textContent;
 const rows = new Map();
 const acquisition = rendered.querySelector('.sources');
 const head = (node,id,label) => {
  node.id = id;
  node.append(make('h2','',label));
 };
 for (const field of box.querySelectorAll('.pi-data')) {
  const label = field.querySelector('.pi-data-label')?.textContent.trim();
  const value = field.querySelector('.pi-data-value');
  if (quest && ['Bring','Items'].includes(label)) rows.set(label,value);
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
 main.prepend(...rendered.querySelectorAll('style'));

 while (main.nextSibling) body.append(main.nextSibling);
 if (tool) {
  const game = make('section','game');
  game.append(tool);
  const effect = body.querySelector(':scope > .item-spell-details');
  if (effect) game.append(effect);
  const guide = body.querySelector('.item-quality-guide');
  if (guide) game.append(guide);
  body.prepend(game);
 }

 if (!quest) {
  main.classList.add('item-article', layout);
  const game = body.querySelector('.game');
  if (tab) {
   const guide = game.querySelector('.item-quality-guide');
   const heading = make('div','equipment-title');
   heading.id = 'Quality';
   heading.append(make('h2','','Item quality'));
   if (guide) heading.append(guide);
   game.prepend(heading);
  }
  if (acquisition?.children.length) {
   if (layout==='guide-first') body.prepend(acquisition);
   else body.append(acquisition);
  }
 }
 mw.hook('wikipage.content').fire($(main));

 if (note) {
  const section = fragment(note);
  body.append(...section.childNodes);
 }
 if (steps.length) {
  steps.forEach((s,i)=>{ if (!s.id) s.id = 'Route_'+(i+1); });
  if (jump) overview.append(link(steps[jump[1]-1].id,jump[0]));
 }
 const sections = { Sources:'Sources', Quality:'Item quality', Uses:'Uses', Walkthrough:'Walkthrough', Quest_chain:'Quest chain', Notes:'Notes' };
 for (const section of body.querySelectorAll(Object.keys(sections).map(id=>'#'+id).join(','))) {
  nav.insertBefore(link(section.id,sections[section.id]),nav.querySelector('span'));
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
  before.before(outcomes);

 }
 if (quest) {
  for (const block of body.querySelectorAll('.erenshor-quest-sources')) questDrops(block);
  if (collection) {
   const titles = steps.map(step=>step.querySelector('.erenshor-quest-step-title > span:first-child'));
   if (titles.length!==collection.length+2) throw Error('Review collection steps');
   for (const [i,name] of collection.entries()) {
    if (!titles[i+1].textContent.endsWith(name)) throw Error('Check ingredient '+name);
    titles[i+1].textContent=name;
   }
   steps[1].before(make('h3','ingredients-title','2. Gather the ingredients'));
   const hint = steps[1].querySelector('.erenshor-quest-step-content > p');
   if (hint.textContent.trim().replace(/\s+/g,' ')!=='Enemies in several zones can drop the Essence of Nature.') throw Error('Review ingredient hint');
   const essence = hint.querySelector('.erenshor-link--item');
   const sepulcher = steps[1].querySelector('.region .erenshor-link[data-erenshor-page="Blooming Sepulcher"]');
   hint.replaceChildren('If you still need the Gift of Fernalla, try ',sepulcher.cloneNode(true),
    '. Fernallan Guardians and Rotting Guardians there can drop the ',essence,'.');
   titles.at(-1).textContent=titles.at(-1).textContent.replace(/^\d+\. /,'3. ');
  }
  for (const map of body.querySelectorAll('.erenshor-quest-step-map a')) {
   const step = map.closest('.erenshor-quest-step-title');
   if (step) map.setAttribute('aria-label','Open interactive map for '+step.firstElementChild.textContent);
  }
  const journals=[...body.querySelectorAll('.erenshor-quest-journal')];
  if (journals.length>1) {
   const details=make('details','entries');
   details.append(make('summary','','Journal entries'));
   journals[0].before(details);
   details.append(...journals);
  }
 }
 if (related.children.length) body.append(related);
 return {steps:steps.length,quest};
}
