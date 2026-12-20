({ lead, note, jump, kind, layout, people, compare, book, replaceParagraphs, collection, recipe, playableClasses }) => {

// Factor shared gates only when both branches have the same location and condition.
function sharedRegion(region, make) {
 const nodes = [...region.childNodes];
 const sameLink = (a,b,kind) => a.matches?.('.erenshor-link--'+kind) &&
  a.querySelector('a').href===b.querySelector?.('a')?.href;
 const pair = nodes.filter(n=>n.matches?.('.erenshor-link--zone'));
 // Only combine repeated predicates with identical operators on one zone.
 if (pair.length===1 && nodes[0]===pair[0] && nodes.length>=6 && nodes.length%2===0 &&
     nodes[1].textContent===' (only before ' && nodes.at(-1).textContent===')' &&
     nodes.slice(2,-1).every((n,i)=>i%2 ? n.textContent===' and only before ' :
      n.matches?.('.erenshor-link--quest'))) {
  const limits = make('div','before-quests','Only before ');
  const quests = nodes.slice(2).filter(n=>n.matches?.('.erenshor-link--quest'));
  quests.forEach((q,i)=>{
   if (i) limits.append(i===quests.length-1 ? ' and ' : ', ');
   limits.append(q);
  });
  region.replaceChildren(pair[0],limits);
  return;
 }
 if (pair.length!==2 || !sameLink(...pair,'zone')) return;
 const [zone] = pair;
 if (nodes.length===12 && nodes[1].textContent===' (requires ' &&
     nodes[3].textContent===' and the ' && nodes[5].textContent===' in its room) or ' &&
     nodes[7].textContent===nodes[1].textContent && nodes[9].textContent===nodes[3].textContent &&
     nodes[11].textContent===' in its room)' && sameLink(nodes[2],nodes[8],'quest') &&
     [nodes[4],nodes[10]].every(n=>n.matches?.('.erenshor-link--item'))) {
  const condition = make('div','room-options','Complete ');
  condition.append(nodes[2],', then place either the ',nodes[4],' or the ',nodes[10],' in the room.');
  region.replaceChildren(zone,condition);
 } else if (nodes.length===6 && nodes[1].textContent===' or ' && nodes[3].textContent===' (requires ' &&
            nodes[4].matches?.('.erenshor-link--item') && nodes[5].textContent===')') {
  const condition = make('div','partial-access','Some spawn points require ');
  condition.append(nodes[4],'.');
  region.replaceChildren(zone,condition);
 }
}

// Rank the complete list before folding it. Stable ties retain the source order.
function rankSources(list) {
 const chance = row => Number(row.querySelector('.rate strong, strong.rate').textContent.slice(0,-1));
 list.replaceChildren(...[...list.children].sort((a,b)=>chance(b)-chance(a)));
}

// Preserve inline wiki links, including nested conditions, when separating rate and location.
function catalogue(content, vendors, make, portrait) {
 const more = content.querySelector('.item-more');
 const extra = more.querySelector('.mw-collapsible-content') || more;
 more.remove();
 const lines = [];
 for (const section of [content,extra]) {
  let line = make('li','source-line');
  for (const node of [...section.childNodes]) {
   if (node.nodeName==='BR') {
    if (line.textContent.trim()) lines.push(line);
    line = make('li','source-line');
   } else line.append(node);
  }
  if (line.textContent.trim()) lines.push(line);
 }
 const group = make('section','catalogue');
 const heading = make('div','source-heading');
 heading.append(make('h2','',vendors?'Vendors':'Dropped by'));
 if (!vendors) heading.append(make('span','','Chance per kill'));
 group.append(heading);
 const entries = make('ul','conditions');
 const signatures = new Set();
 for (const line of lines) {
  const who = line.querySelector(':scope > .erenshor-link--character');
  if (!who) {
   const rule = line.textContent.match(/^Any enemy with common drops \(([\d.]+%) to ([\d.]+%) per kill, (\d+) to (\d+) items\)$/);
   if (!rule || line.querySelector('a')) throw Error('Review general drop rule');
   group.append(make('p','global-rule','Any enemy with common drops can also drop '+rule[3]+'–'+rule[4]+' bottles ('+rule[1]+'–'+rule[2]+' per kill).'));
   continue;
  }
  const signature = JSON.stringify([line.textContent,[...line.querySelectorAll('a')].map(a=>a.href)]);
  if (signatures.has(signature)) continue;
  signatures.add(signature);
  const prefix = who.nextSibling;
  const rate = prefix.textContent.match(/^ \(([\d.]+%) per kill, (?:(\d+) to (\d+) items, )?in $/);
  const end = line.lastChild;
  if ((vendors ? prefix.textContent!==' (in ' : !rate) || !end.textContent.endsWith(')')) throw Error('Unknown source format');
  end.textContent = end.textContent.slice(0,-1);
  prefix.remove();
  who.remove();
  const region = make('div','region');
  region.append(...line.childNodes);
  sharedRegion(region,make);
  const info = make('div','person-info');
  info.append(who,region);
  line.append(portrait(who),info);
  if (rate) {
   const chance = make('div','rate');
   chance.append(make('strong','',rate[1]));
   if (rate[2]) chance.append(make('small','',rate[2]+'–'+rate[3]+' items'));
   line.append(chance);
  }
  entries.append(line);
 }
 if (!vendors) rankSources(entries);
 const visible = make('ul','conditions');
 visible.append(...[...entries.children].slice(0,5));
 group.append(visible);
 if (entries.children.length) {
  const details = make('details','');
  const label = vendors?'More vendors':'More drops';
  details.append(make('summary','',label+' ('+entries.children.length+')'),entries);
  group.append(details);
 }
 return group;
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

 const outputRoot = document.querySelector('#mw-content-text > .mw-parser-output');
 const root = outputRoot.querySelector(':scope > .cp-quest') || outputRoot;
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
 if (root !== outputRoot) {
  // Retain the saved lead and any shortcuts ahead of the journal.
  const journal = root.querySelector(':scope > .erenshor-quest-journal');
  if (!journal) throw Error('Review quest lead boundary');
  for (const paragraph of original) {
   if (paragraph.compareDocumentPosition(journal) & Node.DOCUMENT_POSITION_FOLLOWING)
    overview.append(paragraph);
  }
 } else overview.append(...intro.childNodes);
 const title = box.querySelector('.pi-title').textContent;
 if (quest) card.append(make('div','cp-name',title));
 else card.setAttribute('aria-label',title);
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
 const connections = new Set();
 const head = (node,id,label) => {
  node.id = id;
  node.append(make('h2','',label));
 };
 head(acquisition,'Sources','Where to get it');

 let group;
 for (const field of box.querySelectorAll('.pi-header,.pi-data')) {
  if (field.matches('.pi-header')) { group = field.textContent.trim(); continue; }
  const label = field.querySelector('.pi-data-label')?.textContent.trim();
  const value = field.querySelector('.pi-data-value');
  if (!value) throw Error('Unrecognized infobox row');
  if (!label) { facts.append(value); continue; }
  if (label === 'Component for' && recipe) continue;
  if (label === 'Starting item of') {
   const classes = [...value.querySelectorAll('.erenshor-link--class')].map(n=>n.dataset.erenshorPage).sort();
   if (classes.length && classes.join('|')===playableClasses.join('|')) {
    const all = make('a','','All classes');
    all.href=mw.util.getUrl('Classes');
    value.replaceChildren(all);
   }
  }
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
   for (const a of content.querySelectorAll('a')) connections.add(a.href);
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
 if (quest && root === outputRoot && original.length) original[0].remove();
 box.replaceWith(main);
 main.append(overview,card,body);
 card.append(facts);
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
   const classes = make('div','classes');
   for (const label of first.querySelectorAll('.item-tooltip-class')) {
    const name = label.textContent.trim();
    const anchor = make('a','',name);
    anchor.href = mw.util.getUrl(name);
    if (classes.childNodes.length) classes.append(', ');
    classes.append(anchor);
   }
   const detail = make('div','identity');
   detail.append(field('Type',kind),field('Slot',identity.cloneNode(true)),field('Classes',classes));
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
   facts.append(trade);
   if (rows.has('Auction House')) {
    const auction = make('div','auction');
    auction.append('Simulated players may list this on the ',rows.get('Auction House').querySelector('a'),'.');
    facts.append(auction);
   }
  }
  acquisition.replaceChildren();
  const sources = ['Sold by','Dropped by'].filter(key=>rows.has(key));
  for (const key of sources) {
   const vendors = key==='Sold by';
   const content = rows.get(key);
   if (content.querySelector('.item-more')) {
    acquisition.append(catalogue(content,vendors,make,who=>
     fragment(people[who.dataset.erenshorPage]).querySelector('.portrait')));
    continue;
   }
   const list = make('ul','people');
   for (const person of rows.get(key).querySelectorAll('.erenshor-link--character')) {
    const name = person.dataset.erenshorPage;
    const profile = fragment(people[name]);
    const chance = person.nextSibling?.textContent.match(/\(([\d.]+%)\)/);
    if (!vendors && !chance) throw Error('Missing drop chance for '+name);
    list.append(personRow(profile.querySelector('.portrait'),person,profile.querySelector('.region'),chance?.[1]));
   }
   if (!vendors) rankSources(list);
   if (!list.children.length) throw Error('Missing sources for '+title);
   const heading = make('div','source-heading');
   heading.append(make('h2','',vendors?'Vendors':'Dropped by'));
   if (!vendors) heading.append(make('span','','Chance per kill'));
   acquisition.append(heading,list);
  }
  const other = rows.get('Obtained by using');
  if (other) {
   const heading = make('div','source-heading');
   heading.append(make('h2','','From items'),make('span','','Chance per use'));
   const list = make('ul','people');
   for (const item of other.querySelectorAll('.erenshor-link--item')) {
    const rate = item.nextSibling?.textContent.trim().match(/^\(([\d.]+%)\)$/);
    if (!rate) throw Error('Review item source quantities');
    const entry = make('li','person item-source');
    const icon = item.querySelector('.erenshor-icon');
    const slot = make('span','item-art');
    icon.replaceWith(slot);
    slot.append(icon);
    entry.append(item,make('strong','rate',rate[1]));
    list.append(entry);
   }
   if (!list.children.length) throw Error('No item sources');
   rankSources(list);
   acquisition.append(heading,list);
  }
  if (!acquisition.children.length) acquisition.remove();
  else if (layout==='guide-first') body.prepend(acquisition);


 }

 if (note) {
  const section = fragment(note);
  body.append(...section.childNodes);
 }
 if (steps.length) {
  steps.forEach((s,i)=>{ if (!s.id) s.id = 'Route_'+(i+1); });
  if (jump && root === outputRoot) overview.append(link(steps[jump[1]-1].id,jump[0]));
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
 if (quest && matchMedia('(max-width:760px)').matches) {
  const info=make('details','reference');
  for (const key of ['Repeatable','Experience','Gold','Items']) {
   const row = rows.get(key)?.parentElement;
   if (row && facts.contains(row)) card.append(row);
  }
  for (const heading of facts.querySelectorAll('.cp-sub')) {
   if (!heading.nextElementSibling?.matches('.cp-row')) heading.remove();
  }
  info.append(make('summary','','Quest details'));
  info.append(facts);
  card.append(info);
 }
 for (const anchor of main.querySelectorAll('a')) connections.delete(anchor.href);
 if (connections.size) throw Error('Missing quest relationships: '+[...connections].join(', '));
 return {steps:steps.length,quest};
}
