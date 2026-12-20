({ lead, note, jump }) => {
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
 for (const [id,label] of [['Sources','Sources'],['Walkthrough','Walkthrough'],['Connections','Progression'],['Quest_chain','Quest chain'],['Notes','Notes']]) {
  if (id==='Connections' && body.querySelector('#Quest_chain')) continue;
  if (body.querySelector('#'+id)) nav.insertBefore(link(id,label),nav.querySelector('span'));
 }
 if (title==='Malaroth Food') {
  const outcomes = make('section','recipes');
  const input = rows.get('Bring'), output = rows.get('Items');
  const items = [...input.querySelectorAll('.erenshor-link--item')];
  const rewards = [...output.querySelectorAll('.erenshor-link--item')];
  if (items.length!==7 || rewards.length!==2) throw Error('Review recipe variants');
  const base = items.slice(0,3);
  if (!base.every((item,i)=>item.dataset.erenshorKey===items[i+3].dataset.erenshorKey)) throw Error('Review ingredients');
  head(outcomes,'Recipes','At the baking oven');
  outcomes.append(make('p','','Give the oven one of each in the same trade.'));
  const common=make('div','common');
  common.append(...base);
  outcomes.append(common);
  ['Those three alone','Add one '].forEach((label,i)=>{
   const row = make('div','recipe');
   const method = make('span','',label);
   if (i) method.append(items[6]);
   row.append(method,rewards[i]);
   outcomes.append(row);
  });
  input.replaceChildren(link('Recipes','Two recipes'));
  output.replaceChildren(link('Recipes','Compare feeds'));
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
 if (matchMedia('(max-width:760px)').matches) {
  const info=make('details','reference');
  info.append(make('summary','',quest?'Quest details':'Item details'));
  info.open = !quest && facts.children.length<=3;
  info.append(facts);
  card.append(info);
 }
 return {steps:steps.length,quest};
}
