( function () {
 'use strict';
 function placeTip( pin, tip, chart, scroll, selector ) {
  // Leave 10px of air beyond the 4px hover outline.
  const gap = 14;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  const bounds = chart.getBoundingClientRect();
  const originX = bounds.left + chart.clientLeft, originY = bounds.top + chart.clientTop;
  const rect = pin.getBoundingClientRect();
  const x = rect.left - originX, y = rect.top - originY;
  const cx = x + ( pin.offsetWidth - w ) / 2;
  const cy = y + ( pin.offsetHeight - h ) / 2;
  const left = scroll.scrollLeft + 4, top = scroll.scrollTop + 4;
  const right = left + scroll.clientWidth - w - 8;
  const bottom = top + scroll.clientHeight - h - 8;
  const nearby = Array.from( chart.querySelectorAll( selector ) );
  let best = Infinity, position;
  for ( const [ px, py ] of [
   [ cx, y - h - gap ], [ cx, y + pin.offsetHeight + gap ],
   [ x + pin.offsetWidth + gap, cy ], [ x - w - gap, cy ]
  ] ) {
   const a = Math.max( left, Math.min( right, px ) );
   const b = Math.max( top, Math.min( bottom, py ) );
   // Clamping at the map edge can push a candidate back against its marker.
   if ( Math.max( x - a - w, a - x - pin.offsetWidth, y - b - h, b - y - pin.offsetHeight ) < gap - 0.5 ) continue;
   let overlap = 0;
   for ( const other of nearby ) {
    const obstacle = other.getBoundingClientRect();
    const ox = obstacle.left - originX, oy = obstacle.top - originY;
    const dx = Math.min( a + w, ox + other.offsetWidth ) - Math.max( a, ox );
    const dy = Math.min( b + h, oy + other.offsetHeight ) - Math.max( b, oy );
    if ( dx > 0 && dy > 0 ) overlap += other === pin ? Infinity : dx * dy;
   }
   if ( overlap < best ) {
    best = overlap;
    position = { left: a + 'px', top: b + 'px' };
   }
   if ( !overlap ) break;
  }
  if ( position ) Object.assign( tip.style, position );
  else tip.hidden = true;
 }
 function landmarkMap( map ) {
  if ( map.querySelector( '.ex-tip' ) ) return;
  const zone = map.closest( '.zone-photos' );
  const returns = Array.from( zone.querySelectorAll( '.zg-return a' ), link =>
   ( { link, original: link.getAttribute( 'href' ) } ) );
  const stops = [];
  for ( const pin of map.querySelectorAll( '.lm-pin[id] a' ) ) {
   const entry = document.getElementById( pin.hash.slice( 1 ) );
   if ( !entry || !zone.contains( entry ) ) continue;
   const key = Array.from( zone.querySelectorAll( '.lm-key a' ) ).find( a => a.hash === pin.hash );
   const links = key ? [ pin, key ] : [ pin ];
   const preview = on => pin.classList.toggle( 'lm-preview', on );
   for ( const el of [ entry, ...links ] ) {
    el.addEventListener( 'pointerenter', e => { if ( e.pointerType === 'mouse' ) preview( true ); } );
    el.addEventListener( 'pointerleave', () => preview( false ) );
   }
   stops.push( { links, anchor: '#' + pin.parentElement.id, target: pin.hash } );
  }
  function selectStop() {
   const selected = stops.find( stop => location.hash === stop.target || location.hash === stop.anchor );
   for ( const stop of stops ) {
    for ( const link of stop.links ) {
     if ( stop === selected ) link.setAttribute( 'aria-current', 'location' );
     else link.removeAttribute( 'aria-current' );
    }
   }
   for ( const { link, original } of returns ) {
    link.setAttribute( 'href', selected ? selected.anchor : original );
   }
  }
  window.addEventListener( 'hashchange', selectStop );
  selectStop();
  const tip = document.createElement( 'div' );
  tip.className = 'ex-tip';
  tip.hidden = true;
  tip.setAttribute( 'aria-hidden', 'true' );
  map.append( tip );
  const hide = () => { tip.hidden = true; };
  map.querySelectorAll( '.lm-pin a' ).forEach( pin => {
   const label = pin.querySelector( '.lm-hidden' ).textContent.trim();
   pin.removeAttribute( 'title' );
   function show() {
    const title = document.createElement( 'strong' );
    title.textContent = label;
    tip.replaceChildren( title );
    const section = pin.hash && document.getElementById( pin.hash.slice( 1 ) );
    const details = pin.querySelector( '.lm-coords' ) || ( section && section.querySelector( '.zg-name small' ) );
    if ( details ) tip.append( details.textContent.trim() );
    tip.hidden = false;
    placeTip( pin, tip, map, map, '.lm-pin a' );
   }
   pin.onpointerenter = e => { if ( e.pointerType === 'mouse' ) show(); };
   pin.onfocus = show;
   pin.onblur = pin.onpointerleave = pin.onclick = hide;
  } );
  map.addEventListener( 'keydown', e => { if ( e.key === 'Escape' ) hide(); } );
 }
 function people( root ) {
  const list = root.querySelector( '.people' );
  if ( !list ) return;
  const npc = list.dataset.kind === 'npc';
  const ui = tools( root, list, npc ? 'Name, zone, quest or item sold' : 'Name, zone, quest or boss loot' );
  const filter = document.createElement( 'select' );
  filter.setAttribute( 'aria-label', 'Role' );
  filter.add( new Option( npc ? 'All NPCs' : 'All enemies', '' ) );
  const roles = npc ? { Vendor: 'Vendors', Banker: 'Bankers', Broker: 'Auction brokers' } :
   { Ordinary: 'Ordinary enemies', Boss: 'Bosses', Elite: 'Elites', Named: 'Bosses and elites' };
  roles.Quest = 'Quest contacts';
  for ( const [ value, label ] of Object.entries( roles ) ) filter.add( new Option( label, value ) );
  const level = npc ? null : ui.input( 'number', 'Level' );
  if ( level ) {
   level.min = '1';
   level.setAttribute( 'aria-label', 'Enemy level' );
  }
  ui.bar.append( filter );
  pinTools( ui );
  const results = document.createElement( 'div' );
  results.className = 'people-grid';
  results.hidden = true;
  list.append( results );
  const letters = list.querySelector( '.people-letters' );
  const groups = list.querySelectorAll( '.people-group' );
  const entries = Array.from( list.querySelectorAll( '.people-card' ), card => {
   const hint = document.createElement( 'small' );
   if ( window.IntersectionObserver && card.dataset.image ) card.prepend( document.createElement( 'span' ) );
   card.lastElementChild.append( hint );
   const name = normalize( card.querySelector( 'strong' ).textContent );
   const areas = Array.from( card.querySelectorAll( '.people-zones span[data-levels]' ), area => ( {
    name: normalize( area.querySelector( 'a' ).textContent ),
    levels: area.dataset.levels.split( ' ' ).filter( Boolean ).map( Number )
   } ) );
   const details = normalize( Array.from( card.lastElementChild.children, el => el.textContent ).join( ' ' ) );
   const fields = [];
   for ( const key of [ 'items', 'quests' ] ) {
    for ( const label of JSON.parse( card.dataset[ key ] ) ) {
     const prefix = key === 'quests' ? 'Quest' : npc ? 'Sells' : 'Drops';
     fields.push( { text: normalize( label ), why: prefix + ' · ' + label } );
    }
   }
   return { card, home: card.parentNode, name, details, hint, fields, areas };
  } );
  observeImages( list.querySelectorAll( '.people-card[data-image]' ), card => card.firstElementChild );
  const empty = document.createElement( 'p' );
  empty.textContent = 'No matches. Try a shorter name or reset the filters.';
  list.before( empty );
  let band;
  function showResults() {
   const top = parseFloat( getComputedStyle( ui.bar ).top ) || 0;
   window.scrollBy( 0, list.getBoundingClientRect().top - ui.bar.offsetHeight - top );
  }
  function update() {
   const pinned = ui.bar.contains( document.activeElement ) && list.getBoundingClientRect().top < 0;
   const query = normalize( ui.query.value );
   const words = query.split( ' ' ).filter( Boolean );
   const hits = [];
   const restore = !query && entries.some( entry => entry.card.parentNode !== entry.home );
   for ( const { card, home, name, details, hint, fields, areas } of entries ) {
    if ( restore ) home.append( card );
    hint.textContent = '';
    const types = card.dataset.roles.split( ' ' );
    card.hidden = filter.value === 'Named' ? !types.includes( 'Boss' ) && !types.includes( 'Elite' ) :
     !!filter.value && !types.includes( filter.value );
    if ( level && ( level.value || band ) ) {
     const located = areas.filter( area => query && query.includes( area.name ) );
     if ( !( located.length ? located : areas ).some( area => area.levels.some( n =>
      band ? n >= band[ 0 ] && n <= band[ 1 ] : n === level.valueAsNumber ) ) ) card.hidden = true;
    }
    if ( card.hidden ) continue;
    // Allow a zone or character to qualify a single item or quest. Never
    // manufacture a match by combining unrelated inventory entries.
    const extra = words.filter( word => !details.includes( word ) );
    if ( extra.length ) {
     const field = fields.find( f => words.every( w => f.text.includes( w ) ) ) ||
      fields.find( f => extra.every( w => f.text.includes( w ) ) );
     if ( !field ) {
      card.hidden = true;
      continue;
     }
     hint.textContent = field.why;
    }
    const rank = name === query ? 0 : name.startsWith( query ) ? 1 :
     words.every( word => name.includes( word ) ) ? 2 : 3;
    hits.push( { card, rank } );
   }
   if ( query ) {
    hits.sort( ( a, b ) => a.rank - b.rank );
    results.replaceChildren( ...hits.map( hit => hit.card ) );
   }
   results.hidden = !query || !hits.length;
   groups.forEach( ( group, i ) => {
    group.hidden = !!query || !group.querySelector( '.people-card:not([hidden])' );
    letters.children[ i ].hidden = group.hidden;
   } );
   letters.hidden = !!query || hits.length < 20;
   ui.count.textContent = hits.length + ( hits.length === 1 ? ' result' : ' results' );
   empty.hidden = hits.length > 0;
   if ( band ) ui.count.textContent += ' · Lv. ' + band.join( '–' );
   if ( pinned ) showResults();
  }
  let presetHash = '';
  ui.bind( () => {
   if ( presetHash && presetHash === location.hash ) {
    history.replaceState( history.state, '', location.pathname + location.search );
   }
   presetHash = '';
   band = null;
   update();
  }, true );
  const presets = npc ? { Vendors: 'Vendor', Bankers: 'Banker', Brokers: 'Broker' } :
   { Bosses: 'Boss', Elites: 'Elite', Named_Enemies: 'Named', List_of_Named_Enemies: 'Named', List_of_Enemies: 'Ordinary' };
  function navigate() {
   let id;
   try { id = decodeURIComponent( location.hash.slice( 1 ) ); } catch ( error ) { return; }
   const range = !npc && /^Levels_(\d+)[–-](\d+)(_2)?$/.exec( id );
   if ( !range && !Object.hasOwn( presets, id ) ) {
    if ( !id && presetHash ) {
     presetHash = '';
     band = null;
     filter.value = '';
     update();
    }
    return;
   }
   presetHash = location.hash;
   ui.query.value = '';
   if ( level ) level.value = '';
   band = range ? [ Number( range[ 1 ] ), Number( range[ 2 ] ) ] : null;
   filter.value = range ? ( range[ 3 ] || id.includes( '-' ) || band[ 1 ] >= 40 ? 'Named' : 'Ordinary' ) : presets[ id ];
   update();
   showResults();
  }
  window.addEventListener( 'hashchange', navigate );
  root.addEventListener( 'click', e => {
   const a = e.target.closest( 'a' );
   if ( a && a.pathname === location.pathname && a.hash && a.hash === location.hash &&
    Object.hasOwn( presets, a.hash.slice( 1 ) ) ) {
    e.preventDefault();
    navigate();
   }
  } );
  navigate();
 }

 mw.hook( 'wikipage.content' ).add( $content => {
  $content.find( '.zone-photos .lm-map' ).each( function () { landmarkMap( this ); } );
 } );
 function tools( root, target, hint ) {
  const bar = document.createElement( 'form' );
  bar.className = 'rd-tools';
  bar.onsubmit = e => e.preventDefault();
  function input( type, text ) {
   const el = document.createElement( 'input' );
   el.type = type;
   el.placeholder = text;
   el.setAttribute( 'aria-label', text );
   bar.append( el );
   return el;
  }
  const query = input( 'search', hint );
  const reset = document.createElement( 'button' );
  reset.type = 'reset';
  reset.textContent = 'Reset';
  const count = document.createElement( 'output' );
  count.setAttribute( 'aria-live', 'polite' );
  target.before( bar );
  function bind( update, preserveFilters ) {
   bar.append( reset, count );
   // Keep filters with the departing history entry. A fresh visit starts clean.
   const fields = Array.from( bar.querySelectorAll( 'input,select' ) );
   const key = fields.map( field => field.type + ':' + field.getAttribute( 'aria-label' ) ).join( '|' );
   root.addEventListener( 'click', event => {
    const link = event.target.closest( 'a[href]' );
    if ( !link || event.defaultPrevented || event.metaKey || event.ctrlKey || event.shiftKey ||
     link.target === '_blank' || link.pathname === location.pathname ) return;
    const values = fields.map( field => field.type === 'checkbox' ? field.checked : field.value );
    const directory = { key, values, url: location.href, y: window.scrollY };
    history.replaceState( Object.assign( {}, history.state, { erenshorDirectory: directory } ), '' );
   } );
   const saved = history.state && history.state.erenshorDirectory;
   if ( saved && saved.url === location.href && saved.key === key &&
    performance.getEntriesByType( 'navigation' ).some( entry => entry.type === 'back_forward' ) ) {
    // Let preset and fragment navigation finish before rebuilding the filtered view.
    queueMicrotask( () => {
     fields.forEach( ( field, i ) => {
      if ( field.type === 'checkbox' ) field.checked = saved.values[ i ];
      else field.value = saved.values[ i ];
     } );
     update();
     window.scrollTo( 0, saved.y );
    } );
   }
   bar.oninput = update;
   bar.onreset = () => setTimeout( update, 0 );
   if ( !preserveFilters ) root.querySelectorAll( '.rd-nav a' ).forEach( a => {
    if ( a.hash && a.pathname === location.pathname ) a.addEventListener( 'click', () => {
     bar.reset();
     update();
    } );
   } );
   update();
  }
  return { bar, input, query, count, bind };
 }
 // Reuse the ranked matches and the wiki's own links and portraits.
 function normalize( text ) {
  return text.toLowerCase().replace( /['’]/g, '' ).replace( /[^a-z0-9]+/g, ' ' ).trim();
 }
 function observeImages( sources, target ) {
  if ( window.IntersectionObserver ) {
   const observer = new IntersectionObserver( changes => {
    const images = new Map();
    for ( const change of changes ) {
     if ( !change.isIntersecting ) continue;
     const source = change.target;
     observer.unobserve( source );
     const art = target( source );
     const name = source.dataset.image.replace( /_/g, ' ' );
     if ( !images.has( name ) ) images.set( name, [] );
     images.get( name ).push( art );
     if ( images.size === 24 ) {
      loadThumbnails( new Map( images ) );
      images.clear();
     }
    }
    if ( images.size ) loadThumbnails( images );
   }, { rootMargin: '150px' } );
   for ( const source of sources ) observer.observe( source );
  }
 }
 const thumbnails = new Map();
 function loadThumbnails( images ) {
  const missing = Array.from( images.keys() ).filter( name => !thumbnails.has( name ) );
  if ( missing.length ) {
   const params = new URLSearchParams( {
    action: 'query', format: 'json', formatversion: 2, prop: 'imageinfo', iiprop: 'url',
    iiurlwidth: 84, titles: missing.map( name => 'File:' + name ).join( '|' )
   } );
   fetch( mw.util.wikiScript( 'api' ) + '?' + params ).then( response => response.json() ).then( result => {
    for ( const page of result.query.pages ) {
     const info = page.imageinfo && page.imageinfo[ 0 ];
     thumbnails.set( page.title.slice( 5 ), info && ( info.thumburl || info.url ) );
    }
    showThumbnails( images );
   } ).catch( () => {
    // The local zone artwork remains available when the API is offline.
   } );
  } else {
   showThumbnails( images );
  }
 }
 function showThumbnails( images ) {
  for ( const [ name, targets ] of images ) {
   if ( !thumbnails.get( name ) ) continue;
   const img = new Image();
   img.alt = '';
   img.className = 'ex-portrait';
   img.onload = () => targets.forEach( art => {
    art.replaceChildren( img.cloneNode() );
    if ( art.classList.contains( 'erenshor-icon-art' ) ) {
     art.parentNode.classList.remove( 'erenshor-icon--pending' );
    }
   } );
   img.src = thumbnails.get( name );
  }
 }
 function suggestions( query, labelText ) {
  const box = document.createElement( 'div' );
  box.className = 'jr-search';
  query.before( box );
  const list = document.createElement( 'div' );
  list.className = 'jr-suggestions';
  list.id = 'jr-options-' + document.querySelectorAll( '.jr-search' ).length;
  list.setAttribute( 'role', 'listbox' );
  list.setAttribute( 'aria-label', labelText || 'Matching quests' );
  box.append( query, list );
  query.setAttribute( 'role', 'combobox' );
  query.setAttribute( 'aria-controls', list.id );
  query.setAttribute( 'aria-autocomplete', 'list' );
  query.autocomplete = 'off';
  let pending;
  let active = -1;
  function close() {
   clearTimeout( pending );
   active = -1;
   list.hidden = true;
   query.setAttribute( 'aria-expanded', 'false' );
   query.removeAttribute( 'aria-activedescendant' );
  }
  close();
  query.addEventListener( 'keydown', e => {
   if ( list.hidden ) return;
   if ( e.key === 'Escape' || e.key === 'Enter' ) {
    e.preventDefault();
    if ( e.key === 'Enter' && active >= 0 ) list.children[ active ].click();
    close();
   } else if ( e.key === 'ArrowDown' || e.key === 'ArrowUp' ) {
    e.preventDefault();
    const length = list.children.length;
    active = e.key === 'ArrowDown' ? ( active + 1 ) % length : active <= 0 ? length - 1 : active - 1;
    Array.from( list.children ).forEach( ( el, i ) => el.setAttribute( 'aria-selected', String( i === active ) ) );
    query.setAttribute( 'aria-activedescendant', list.children[ active ].id );
    list.children[ active ].scrollIntoView( { block: 'nearest' } );
   }
  } );
  list.onmousedown = e => e.preventDefault();
  box.addEventListener( 'focusout', e => {
   if ( !box.contains( e.relatedTarget ) ) close();
  } );
  list.onclick = close;
  return function show( hits ) {
   close();
   list.replaceChildren();
   if ( document.activeElement !== query || query.value.trim().length < 2 ) return;
   const images = new Map();
   for ( const { entry, reason, image } of hits.slice( 0, 5 ) ) {
    const link = entry.link || entry.row.querySelector( '.jr-name a, .jr-action a' );
    if ( !link ) continue;
    const option = document.createElement( 'a' );
    option.href = link.href;
    option.tabIndex = -1;
    option.id = list.id + '-' + list.children.length;
    option.setAttribute( 'role', 'option' );
    const label = document.createElement( 'span' );
    label.textContent = entry.name;
    const detail = document.createElement( 'small' );
    detail.textContent = [ entry.area, reason ].filter( Boolean ).join( ' · ' );
    label.append( detail );
    const art = ( entry.art || entry.row.querySelector( '.jr-art' ) ).cloneNode( true );
    if ( image ) {
     if ( !images.has( image ) ) images.set( image, [] );
     images.get( image ).push( art );
    }
    option.append( art, label );
    list.append( option );
   }
   if ( images.size ) pending = setTimeout( () => loadThumbnails( images ), 140 );
   if ( list.children.length ) {
    list.hidden = false;
    query.setAttribute( 'aria-expanded', 'true' );
   }
  };
 }
 function pinTools( ui ) {
  const netbar = document.getElementById( 'wgg-netbar' );
  if ( netbar ) {
   const offset = () => {
    ui.bar.style.top = ( getComputedStyle( netbar ).position === 'fixed' ? netbar.getBoundingClientRect().bottom : 0 ) + 'px';
   };
   offset();
   new ResizeObserver( offset ).observe( netbar );
  }
 }
 function journal( root ) {
  const areas = root.querySelector( '.jr-areas' );
  if ( !areas || !root.querySelector( '.jr-info' ) ) return;
  const ui = tools( root, areas, 'Quest, character, item or reward' );
  ui.bar.classList.add( 'jr-tools' );
  if ( window.IntersectionObserver ) {
   const icons = root.querySelectorAll( '.erenshor-icon--deferred .erenshor-icon-art[data-image]' );
   for ( const art of icons ) {
    const icon = art.parentNode;
    const link = icon.parentNode.querySelector( 'a' );
    if ( !link ) continue;
    link.prepend( icon, ' ' );
    icon.classList.replace( 'erenshor-icon--deferred', 'erenshor-icon--pending' );
   }
   observeImages( icons, art => art );
  }
  const suggest = suggestions( ui.query );
  const region = document.createElement( 'select' );
  region.setAttribute( 'aria-label', 'Browse an area' );
  region.add( new Option( 'All quests', 'List_of_Quests' ) );
  ui.bar.append( region );
  region.add( new Option( 'Events', 'Event_Quests' ) );
  region.add( new Option( 'Raids', 'Raid_Quests' ) );
  pinTools( ui );
  const filters = document.createElement( 'details' );
  filters.className = 'jr-filters';
  const summary = document.createElement( 'summary' );
  const choices = document.createElement( 'div' );
  filters.append( summary, choices );
  ui.bar.append( filters );
  ui.query.addEventListener( 'focus', () => { filters.open = false; } );
  filters.addEventListener( 'keydown', e => {
   if ( e.key === 'Escape' ) {
    filters.open = false;
    summary.focus();
   }
  } );
  document.addEventListener( 'pointerdown', e => {
   if ( !filters.contains( e.target ) ) filters.open = false;
  } );
  filters.addEventListener( 'focusout', e => {
   if ( e.relatedTarget && !filters.contains( e.relatedTarget ) ) filters.open = false;
  } );
  function toggle( name ) {
   const box = ui.input( 'checkbox', name );
   const label = document.createElement( 'label' );
   label.append( box, ' ' + name );
   choices.append( label );
   return box;
  }
  const repeat = toggle( 'Repeatable' );
  const prize = toggle( 'Item rewards' );
  const gear = toggle( 'Equipment rewards' );
  const unlock = toggle( 'Vendor unlocks' );
  const chains = toggle( 'Has a follow-up' );
  // Index only reader-visible text. MediaWiki emits inline TemplateStyles among item links.
  function read( node ) {
   if ( !node ) return '';
   const copy = node.cloneNode( true );
   copy.querySelectorAll( 'style,script,[aria-hidden=true]' ).forEach( el => el.remove() );
   // textContent omits the visual breaks between components and outcomes.
   copy.querySelectorAll( '.jr-component, :scope > div' ).forEach( el => el.before( ' ' ) );
   return copy.textContent.trim();
  }
  const results = document.createElement( 'div' );
  results.className = 'jr-results';
  const columns = root.querySelector( '.jr-columns' );
  if ( columns ) results.append( columns.cloneNode( true ) );
  results.hidden = true;
  areas.after( results );
  // Each quest owns one card. Other zones provide a link and local directions
  // even without scripting. Keep a fixed home for legacy fragment navigation.
  const cards = new Map();
  for ( const row of root.querySelectorAll( '.jr-row' ) ) {
   const home = document.createComment( 'quest' );
   row.before( home );
   const hint = document.createElement( 'small' );
   hint.className = 'jr-match';
   row.querySelector( '.jr-info' ).prepend( hint );
   const context = row.querySelector( '.jr-context' ) || document.createElement( 'div' );
   context.className = 'jr-context';
   row.querySelector( '.jr-name' ).after( context );
   cards.set( row.dataset.quest || row, { row, home, hint, context, original: context.textContent } );
  }
  const groups = Array.from( root.querySelectorAll( '.jr-panel' ), panel => {
   const area = panel.dataset.area;
   const rows = Array.from( panel.querySelectorAll( '.jr-row,.jr-visit' ), node => {
    const card = cards.get( node.dataset.quest || node );
    const { row, hint } = card;
    const secondary = node !== row;
    const context = read( node.querySelector( '.jr-context' ) );
    if ( secondary ) node.hidden = true;
    const title = row.querySelector( '.jr-name' );
    const name = read( title.querySelector( 'a' ) || title );
    const fields = [];
    function add( label, text ) {
     if ( text ) fields.push( { label, text, value: normalize( text ) } );
    }
    add( 'Quest', name );
    const action = read( row.querySelector( '.jr-action' ) );
    add( action.startsWith( 'Bring ' ) ? 'Turn-in' : 'Start', action );
    add( 'Required', read( row.querySelector( '.jr-needs' ) ) );
    add( 'Finish', read( row.querySelector( '.jr-finish' ) ) );
    add( 'Reward', read( row.querySelector( '.jr-reward' ) ) );
    add( 'Vendor unlock', read( row.querySelector( '.jr-unlock' ) ) );
    ( row.dataset.clues || '' ).split( ' · ' ).forEach( text => add( 'Turn-in', text ) );
    add( 'Location', context );
    add( 'Area', area );
    return { row, fields, name, area, hint, secondary, card, context, node };
   } );
   const id = panel.querySelector( '.mw-headline, h2[id]' ).id;
   region.add( new Option( area + ' (' + rows.length + ')', id ) );
   return { panel, rows, id };
  } );
  region.oninput = e => e.stopPropagation();
  region.onchange = () => { location.hash = region.value; };
  const broaden = document.createElement( 'button' );
  broaden.type = 'button';
  broaden.className = 'jr-broaden';
  broaden.textContent = 'Search all areas';
  broaden.onclick = () => { location.hash = 'List_of_Quests'; };
  ui.bar.after( broaden );
  // Match whole words and prefixes, never the middle of a word (ring vs bring).
  function rank( entry, words ) {
   const phrase = words.join( ' ' );
   const matched = new Set();
   let score = 0;
   for ( const word of words ) {
    let best, cost = Infinity;
    for ( const field of entry.fields ) {
     const tokens = field.value.split( ' ' );
     if ( !tokens.some( token => token.startsWith( word ) ) ) continue;
     const weight = field.label === 'Quest' ? 0 : field.label === 'Area' ? 6 : field.label === 'Start' ? 2 : 3;
     const points = weight + ( tokens.includes( word ) ? 0 : 1 );
     if ( points < cost ) {
      best = field;
      cost = points;
     }
    }
    if ( !best ) return null;
    score += cost;
    matched.add( best );
   }
   const title = entry.fields[ 0 ].value;
   if ( title === phrase ) score = -2;
   else if ( title.startsWith( phrase ) ) score = -1;
   const reason = Array.from( matched, f => f.label === 'Turn-in' && !f.text.startsWith( 'Bring ' ) ?
    'Turn-in · ' + f.text : f.label ).filter( label => label !== 'Area' && label !== 'Quest' );
   return { entry, score, reason: reason.join( ' · ' ) };
  }
  function highlight( row, words ) {
   const walker = document.createTreeWalker( row, NodeFilter.SHOW_TEXT );
   const nodes = [];
   while ( walker.nextNode() ) {
    if ( !walker.currentNode.parentElement.closest( 'style,script,.jr-match' ) ) nodes.push( walker.currentNode );
   }
   for ( const node of nodes ) {
    const pattern = /[a-z0-9]+(?:['’][a-z0-9]+)*/gi;
    const text = node.data;
    let last = 0, match;
    const fragment = document.createDocumentFragment();
    while ( ( match = pattern.exec( text ) ) ) {
     if ( !words.some( word => normalize( match[ 0 ] ).startsWith( word ) ) ) continue;
     const mark = document.createElement( 'mark' );
     mark.textContent = match[ 0 ];
     fragment.append( text.slice( last, match.index ), mark );
     last = pattern.lastIndex;
    }
    if ( last ) {
     fragment.append( text.slice( last ) );
     node.replaceWith( fragment );
    }
   }
  }
  const moved = new Set();
  function show( entry, searching ) {
   const { row, card, secondary, node, context } = entry;
   row.hidden = false;
   if ( searching || secondary ) {
    moved.add( card );
    card.context.textContent = context;
    if ( searching ) results.append( row );
    else node.after( row );
   }
  }
  function restore() {
   results.querySelectorAll( 'mark' ).forEach( mark => {
    const parent = mark.parentElement;
    mark.replaceWith( mark.textContent );
    parent.normalize();
   } );
   for ( const { row, home, hint, context, original } of moved ) {
    hint.textContent = '';
    context.textContent = original;
    home.after( row );
   }
   moved.clear();
  }
  function update() {
   const pinned = root.getBoundingClientRect().top < 0;
   restore();
   const words = normalize( ui.query.value ).split( ' ' ).filter( Boolean );
   const checked = choices.querySelectorAll( 'input:checked' ).length;
   summary.textContent = checked ? 'Filters (' + checked + ')' : 'Filters';
   const filter = words.length || checked;
   let id;
   try { id = decodeURIComponent( location.hash.slice( 1 ) ); } catch ( error ) { id = ''; }
   const target = document.getElementById( id );
   const selected = target && root.contains( target ) && target.closest( '.jr-panel' );
   const category = id === 'Event_Quests' || id === 'Raid_Quests';
   const all = id === 'List_of_Quests';
   areas.hidden = Boolean( filter || selected || category || all );
   region.hidden = !areas.hidden;
   region.value = category ? id : 'List_of_Quests';
   let total = 0;
   for ( const { row } of cards.values() ) row.hidden = true;
   const matches = new Map();
   const seen = new Set();
   for ( const { panel, rows, id: areaId } of groups ) {
    if ( !category && panel === selected ) region.value = areaId;
    const visible = category ? panel.dataset.category === id : selected ? panel === selected : all || filter;
    const before = total;
    for ( const entry of rows ) {
     const { row } = entry;
     const key = row.dataset.quest || row;
     if ( !visible || ( !words.length && !selected && !category && entry.secondary ) ||
      seen.has( key ) || ( repeat.checked && !row.dataset.repeat ) ||
      ( prize.checked && !row.dataset.prize ) || ( unlock.checked && !row.dataset.unlock ) ||
      ( gear.checked && !row.dataset.gear ) || ( chains.checked && !row.querySelector( '.jr-next' ) ) ) continue;
     if ( words.length ) {
      const hit = rank( entry, words );
      if ( !hit ) continue;
      const best = matches.get( key );
      if ( !best || hit.score < best.score ||
       ( hit.score === best.score && best.entry.secondary && !entry.secondary ) ) {
       matches.set( key, hit );
      }
     } else {
      show( entry, false );
      seen.add( key );
      total++;
     }
    }
    panel.hidden = before === total || words.length > 0;
   }
   // Zone order can put a numbered sequel before the original quest.
   const hits = Array.from( matches.values() ).sort( ( a, b ) =>
    a.score - b.score || a.entry.name.localeCompare( b.entry.name, 'en', { numeric: true } )
   );
   results.hidden = !hits.length;
   if ( words.length ) total = hits.length;
   for ( const { entry, reason } of hits ) {
    show( entry, true );
    entry.hint.textContent = [ entry.area, reason ].filter( Boolean ).join( ' · ' );
    highlight( entry.row, words );
   }
   if ( pinned ) root.scrollIntoView( { block: 'start' } );
   suggest( hits );
   broaden.hidden = !filter || !( selected || category );
   ui.count.textContent = areas.hidden ?
    ( total ? total + ( total === 1 ? ' listing' : ' listings' ) : 'No matches' ) : groups.length + ' areas';
  }
  ui.bind( update, true );
  function navigate() {
   update();
   let anchor;
   try { anchor = document.getElementById( decodeURIComponent( location.hash.slice( 1 ) ) ); } catch ( error ) { anchor = null; }
   if ( !anchor || !root.contains( anchor ) || !anchor.classList.contains( 'jr-anchor' ) ) anchor = null;
   ( anchor || root ).scrollIntoView( { block: 'start' } );
  }
  window.addEventListener( 'hashchange', navigate );
  root.addEventListener( 'click', e => {
   const a = e.target.closest( 'a' );
   if ( a && a.closest( '.rd-nav' ) && ( a.hash === '#By_zone' || a.hash === '#List_of_Quests' ) ) {
    ui.bar.reset();
   }
   if ( a && a.hash && a.pathname === location.pathname && a.hash === location.hash ) {
    e.preventDefault();
    navigate();
   }
  } );
  if ( location.hash ) navigate();
 }
 function explorerMap( root, ui, entries, type ) {
  const world = root.querySelector( '.ex-world' );
  const toggle = document.createElement( 'button' );
  toggle.type = 'button';
  toggle.setAttribute( 'aria-controls', world.id );
  ui.bar.append( toggle );
  const pins = new Map( Array.from( world.querySelectorAll( '.rd-pin' ), pin => [ pin.dataset.scene, pin ] ) );
  const tip = document.createElement( 'div' );
  tip.className = 'ex-tip';
  tip.hidden = true;
  world.querySelector( '.rd-map' ).append( tip );
  function open( state ) {
   world.hidden = !state;
   tip.hidden = true;
   toggle.textContent = state ? 'Hide map' : 'World map';
   toggle.setAttribute( 'aria-expanded', String( state ) );
  }
  const mapKey = 'erenshor-zones-map-visible';
  const mapHash = '#' + world.id;
  open( location.hash === mapHash || mw.storage.get( mapKey ) === '1' );
  window.addEventListener( 'hashchange', () => {
   if ( location.hash === mapHash && world.hidden ) {
    open( true );
    world.scrollIntoView();
   }
  } );
  world.addEventListener( 'keydown', e => {
   if ( e.key === 'Escape' ) tip.hidden = true;
  } );
  function icon( path ) {
   const ns = 'http://www.w3.org/2000/svg';
   const svg = document.createElementNS( ns, 'svg' );
   svg.setAttribute( 'viewBox', '0 0 24 24' );
   svg.setAttribute( 'aria-hidden', 'true' );
   const shape = document.createElementNS( ns, 'path' );
   shape.setAttribute( 'fill', 'none' );
   shape.setAttribute( 'stroke', 'currentColor' );
   shape.setAttribute( 'stroke-width', '1.8' );
   shape.setAttribute( 'stroke-linejoin', 'round' );
   shape.setAttribute( 'd', path );
   svg.append( shape );
   return svg;
  }
  const chart = world.querySelector( '.rd-map' );
  const scroll = world.querySelector( '.rd-scroll' );
  const legend = document.createElement( 'div' );
  legend.className = 'ex-legend';
  const zoom = document.createElement( 'div' );
  zoom.className = 'ex-zoom';
  const inset = document.createElement( 'div' );
  inset.className = 'ex-inset';
  const layout = document.createElement( 'div' );
  layout.className = 'ex-layout';
  world.prepend( legend, layout );
  layout.append( scroll, inset );
  scroll.tabIndex = 0;
  scroll.setAttribute( 'aria-label', 'World map. Pan with arrow keys or touch.' );
  // Regional markers represent entrances, not surveyed positions of interiors.
  const entrances = {
   Tutorial: [ 20, 91, "Stowaway's Step" ], StowawayPortal: [ 10, 87, "Stowaway's Step" ],
   DuskenPortal: [ 5, 56, 'The Duskenlight Coast' ], FernallaPortal: [ 38, 60, "Fernalla's Revival Plains" ],
   RipperPortal: [ 33, 14, "Ripper's Keep" ], Glowmere: [ 4.5, 28, "Malaroth's Nesting Grounds or Soluna's Landing" ],
   Detention: [ 62.22, 63.6, '' ],
   Undercity: [ 57, 68, 'Port Azure' ], VitheosEnd: [ 55, 62, 'Port Azure or Blooming Sepulcher' ],
   Reliquary: [ 67, 68, 'Port Azure' ], Azynthi: [ 93, 55, '' ]
  };
  const symbols = {
   Outdoors: 'M1 20L9 4l5 10 3-6 6 12z M6 11l3 2 2-4',
   Settlements: 'M3 21V4h3v4h4V4h4v4h4V4h3v17h-6v-5a3 3 0 0 0-6 0v5z M3 11h18',
   Dungeons: 'M2 21V11a10 10 0 0 1 20 0v10h-6V11a4 4 0 0 0-8 0v10z M2 13h6m8 0h6M12 1v6M5 5l4 4m6 0 4-4',
   Portals: 'M19 19a10 10 0 1 1 2-11c3 9-9 13-13 8a6 6 0 1 1 9-7c2 5-6 7-6 2',
   Raids: 'M6 16C-3 12 2 2 12 2s15 10 6 14v5H6z M6 9l4 2-3 2z M18 9l-4 2 3 2z M10 17v4m4-4v4',
   Events: 'M12 1v22M2.5 6.5l19 11M2.5 17.5l19-11M8 3l4 4 4-4M8 21l4-4 4 4M3 11l5-1-2-5m12 0-2 5 5 1M3 13l5 1-2 5m12 0-2-5 5-1'
  };
  function category( entry ) {
   if ( [ 'Azure', 'Ripper' ].includes( entry.data.scene ) ) return 'Settlements';
   if ( entry.data.scene.endsWith( 'Portal' ) ) return 'Portals';
   if ( entry.kind === 'Event zones' ) return 'Events';
   return entry.kind === 'Outdoor zones' ? 'Outdoors' : entry.kind;
  }
  function button( parent, text, action ) {
   const el = document.createElement( 'button' );
   el.type = 'button';
   el.textContent = text;
   el.onclick = action;
   parent.append( el );
   return el;
  }
  for ( const name of Object.keys( symbols ) ) type.add( new Option( name, name ) );
  const keys = [ '', ...Object.keys( symbols ) ].map( name => {
   const key = button( legend, name || 'All', () => {
    type.value = type.value === name ? '' : name;
    ui.bar.dispatchEvent( new Event( 'input' ) );
   } );
   key.dataset.key = name;
   if ( name ) key.prepend( icon( symbols[ name ] ) );
   return key;
  } );
  legend.append( zoom );
  function magnify( factor ) {
   if ( scroll.hidden ) return;
   const x = ( scroll.scrollLeft + scroll.clientWidth / 2 ) / chart.offsetWidth;
   const y = ( scroll.scrollTop + scroll.clientHeight / 2 ) / chart.offsetHeight;
   const width = Math.min( 2400, Math.max( scroll.clientWidth, chart.offsetWidth * factor ) );
   chart.style.minWidth = width + 'px';
   chart.classList.toggle( 'ex-fit', width < 600 );
   scroll.scrollLeft = chart.offsetWidth * x - scroll.clientWidth / 2;
   scroll.scrollTop = chart.offsetHeight * y - scroll.clientHeight / 2;
   tip.hidden = true;
  }
  button( zoom, '−', () => magnify( .8 ) ).setAttribute( 'aria-label', 'Zoom out' );
  button( zoom, '+', () => magnify( 1.25 ) ).setAttribute( 'aria-label', 'Zoom in' );
  button( zoom, 'Fit', () => magnify( 0 ) );
  toggle.onclick = () => {
   open( world.hidden );
   mw.storage.set( mapKey, world.hidden ? '0' : '1' );
   if ( world.hidden && location.hash === mapHash ) {
    history.replaceState( history.state, '', location.pathname + location.search );
   }
   root.scrollIntoView( { block: 'start' } );
  };
  // Prefer empty map space, especially around the Port Azure cluster.
  const sections = new Map();
  for ( const entry of entries ) {
   const { row, data, name } = entry;
   const scene = data.scene;
   const external = row.cells[ 5 ].querySelector( 'a' );
   external.title = 'Open ' + name + ' on the interactive map';
   external.replaceChildren( icon( 'M2 5l7-3 6 3 7-3v17l-7 3-6-3-7 3z M9 2v17 M15 5v17' ) );
   external.setAttribute( 'aria-label', external.title );
   const key = category( entry );
   entry.category = key;
   const position = entrances[ scene ];
   let pin = pins.get( scene );
   if ( !pin ) {
    pin = document.createElement( 'span' );
    pin.dataset.scene = scene;
    if ( position ) {
     pin.className = 'rd-pin';
     pin.style.left = position[ 0 ] + '%';
     pin.style.top = position[ 1 ] + '%';
     chart.append( pin );
    } else {
     const group = [ 'Events', 'Raids' ].includes( key ) ? key : 'Other';
     if ( !sections.has( group ) ) {
      const section = document.createElement( 'div' );
      const heading = document.createElement( 'strong' );
      heading.textContent = group;
      section.append( heading, document.createElement( 'div' ) );
      sections.set( group, section );
      inset.append( section );
     }
     pin.className = 'ex-place';
     sections.get( group ).lastElementChild.append( pin );
    }
    pins.set( scene, pin );
   }
   const onChart = pin.parentElement === chart || chart.contains( pin );
   const marker = document.createElement( 'a' );
   marker.href = entry.link.href;
   marker.textContent = onChart ? '' : name;
   marker.className = 'ex-marker';
   pin.replaceChildren( marker );
   marker.dataset.key = key;
   marker.prepend( icon( symbols[ key ] ) );
   const range = row.cells[ 1 ].textContent.trim();
   const levels = data.min ? 'Enemy levels ' + range : data.scales === 'yes' ? 'Scaling enemies' : '';
   marker.setAttribute( 'aria-label', [ name, levels ].filter( Boolean ).join( '. ' ) );
   function show() {
    if ( !onChart ) return;
    const title = document.createElement( 'strong' );
    title.textContent = name;
    tip.replaceChildren( title );
    if ( levels ) tip.append( levels );
    if ( position && position[ 2 ] ) {
    if ( levels ) tip.append( document.createElement( 'br' ) );
    tip.append( 'Via ' + position[ 2 ] );
   }
    tip.hidden = false;
    placeTip( pin, tip, chart, scroll, '.rd-pin:not([hidden])' );
   }
   marker.onpointerenter = e => { if ( e.pointerType === 'mouse' ) show(); };
   marker.onfocus = show;
   marker.onblur = marker.onpointerleave = () => { tip.hidden = true; };
   if ( !onChart ) continue;
   const locate = button( row.cells[ 5 ], '', () => {
    open( true );
    root.scrollIntoView( { block: 'start' } );
    marker.focus( { preventScroll: true } );
    scroll.scrollLeft = pin.offsetLeft - scroll.clientWidth / 2;
    scroll.scrollTop = pin.offsetTop - scroll.clientHeight / 2;
    show();
   } );
   locate.className = 'ex-locate';
   locate.title = 'Locate ' + name + ' on the world map';
   locate.setAttribute( 'aria-label', locate.title );
   locate.append( icon( 'M12 22S4 14 4 9a8 8 0 1 1 16 0c0 5-8 13-8 13z M15 9a3 3 0 1 1-6 0 3 3 0 1 1 6 0' ) );
   external.before( locate );
  }
  scroll.addEventListener( 'scroll', () => { tip.hidden = true; }, { passive: true } );
  return () => {
    tip.hidden = true;
    keys.forEach( key => key.setAttribute( 'aria-pressed', String( key.dataset.key === type.value ) ) );
    for ( const { row, data } of entries ) pins.get( data.scene ).hidden = row.hidden;
    for ( const section of sections.values() ) section.hidden = !section.querySelector( '.ex-place:not([hidden])' );
    inset.hidden = !inset.querySelector( '.ex-place:not([hidden])' );
    scroll.hidden = !chart.querySelector( '.rd-pin:not([hidden])' );
    zoom.hidden = scroll.hidden;
  };
 }
 // Each column spans one fixed enemy level in this zone, including gaps.
 function distribution( entry, describe, hide, leave ) {
  const values = Object.keys( entry.levels ).map( key => Number( key.slice( 1 ) ) );
  if ( !values.length ) return;
  const low = Math.min( ...values );
  const high = Math.max( ...values );
  const size = high - low + 1;
  const peak = Math.max( ...Object.values( entry.levels ) );
  const graph = document.createElement( 'span' );
  graph.className = 'ex-bars';
  graph.tabIndex = 0;
  graph.setAttribute( 'role', 'slider' );
  graph.setAttribute( 'aria-label', entry.name + ' · Enemy types by level' );
  graph.setAttribute( 'aria-valuemin', low );
  graph.setAttribute( 'aria-valuemax', high );
  for ( let i = low; i <= high; i++ ) {
   const bar = document.createElement( 'span' );
   bar.style.height = ( ( entry.levels[ 'L' + i ] || 0 ) / peak * 100 ) + '%';
   graph.append( bar );
  }
  let current = low;
  function show( value, visible ) {
   graph.children[ current - low ].classList.remove( 'ex-current' );
   current = Math.max( low, Math.min( high, value ) );
   const n = entry.levels[ 'L' + current ] || 0;
   const text = n + ( n === 1 ? ' enemy type' : ' enemy types' );
   graph.setAttribute( 'aria-valuenow', current );
   graph.setAttribute( 'aria-valuetext', 'Level ' + current + ', ' + text );
   if ( visible ) {
    graph.children[ current - low ].classList.add( 'ex-current' );
    describe( graph, entry.name + ' · Level ' + current, text + ' (fixed levels only)' );
   }
  }
  function point( e ) {
   const rect = graph.getBoundingClientRect();
   show( low + Math.floor( size * ( e.clientX - rect.left ) / rect.width ), true );
  }
  graph.onpointermove = e => { if ( e.pointerType === 'mouse' ) point( e ); };
  graph.onclick = point;
  graph.onfocus = () => show( current, true );
  graph.onblur = hide;
  graph.onpointerleave = e => { if ( e.pointerType === 'mouse' ) leave(); };
  graph.onkeydown = e => {
   const next = { ArrowRight: current + 1, ArrowUp: current + 1, ArrowLeft: current - 1, ArrowDown: current - 1, Home: low, End: high };
   if ( Object.prototype.hasOwnProperty.call( next, e.key ) ) {
    e.preventDefault();
    show( next[ e.key ], true );
   }
  };
  show( low, false );
  entry.count.before( graph );
 }
 function explorer( root, groups, describe, hide, leave ) {
  const world = root.querySelector( '.ex-world' );
  const ui = tools( root, world, 'Zone, character, quest or boss loot' );
  ui.bar.classList.add( 'ex-tools' );
  pinTools( ui );
  const suggest = suggestions( ui.query, 'Matching zones' );
  const level = ui.input( 'number', 'Enemy level' );
  level.min = '1';
  level.step = '1';
  level.title = 'Fixed enemy levels only. Scaling encounters are excluded.';
  const filters = document.createElement( 'details' );
  filters.className = 'jr-filters';
  const summary = document.createElement( 'summary' );
  const choices = document.createElement( 'div' );
  filters.append( summary, choices );
  ui.bar.append( filters );
  const type = document.createElement( 'select' );
  type.setAttribute( 'aria-label', 'Zone type' );
  type.add( new Option( 'All zone types', '' ) );
  choices.append( type );
  const required = [ [ 'boss', 'Bosses' ], [ 'elite', 'Elites' ], [ 'vendors', 'Vendors' ], [ 'quests', 'Quests' ] ].map( ( [ key, text ] ) => {
   const input = ui.input( 'checkbox', text );
   const label = document.createElement( 'label' );
   label.append( input, ' ' + text );
   choices.append( label );
   return { key, input };
  } );
  document.addEventListener( 'pointerdown', e => {
   if ( !filters.contains( e.target ) ) filters.open = false;
  } );
  filters.onkeydown = e => {
   if ( e.key === 'Escape' ) {
    filters.open = false;
    summary.focus();
   }
  };
  filters.onfocusout = e => {
   if ( e.relatedTarget && !filters.contains( e.relatedTarget ) ) filters.open = false;
  };
  const labels = { boss: 'Boss', elite: 'Elite', vendors: 'Vendor', npc: 'NPC', quests: 'Quest', enemy: 'Enemy' };
  const entries = Array.from( root.querySelectorAll( 'tr[data-scene]' ), row => {
   const data = row.dataset;
   const link = row.querySelector( '.rd-label a' );
   const name = link.textContent;
   const info = row.querySelector( '.rd-label small' );
   const fields = [ { label: '', text: name } ];
   if ( info ) fields.push( { label: 'Location', text: info.textContent.trim() } );
   const portraits = JSON.parse( data.portraits );
   for ( const key of Object.keys( labels ) ) {
    if ( data[ key ] ) data[ key ].split( ' · ' ).forEach( text => fields.push( { label: labels[ key ], text, image: key === 'quests' ? null : portraits[ text ] } ) );
   }
   for ( const item of Object.values( JSON.parse( data.loot ) ) ) {
    fields.push( { label: 'Drop', text: item.name, image: item.image, source: item.sources.join( ', ' ) } );
   }
   for ( const field of fields ) field.value = normalize( field.text );
   const hint = document.createElement( 'small' );
   hint.className = 'ex-match';
   link.parentElement.append( hint );
   const count = document.createElement( 'small' );
   row.cells[ 1 ].append( count );
   const group = row.closest( '.rd-section' );
   const art = row.querySelector( '.rd-thumb' );
   const kind = group.querySelector( 'h2' ).textContent;
   return { row, link, name, art, data, fields, hint, count, kind, levels: JSON.parse( data.levels ) };
  } );
  function match( entry, phrase ) {
   if ( !phrase ) return { entry, score: 0, reason: '' };
   const words = phrase.split( ' ' );
   let best;
   for ( const { label, text, value, image, source } of entry.fields ) {
    if ( !words.every( word => ( ' ' + value ).includes( ' ' + word ) ) ) continue;
    const score = ( label ? 3 : 0 ) + ( value === phrase ? 0 : value.startsWith( phrase ) ? 1 : 2 );
    if ( !best || best.score > score ) best = { entry, score, image, reason: label ? label + ' · ' + text + ( source ? ' from ' + source : '' ) : '' };
   }
   return best;
  }
  entries.forEach( entry => distribution( entry, describe, hide, leave ) );
  const syncMap = explorerMap( root, ui, entries, type );
  ui.bind( () => {
   const pinned = ui.bar.getBoundingClientRect().top > root.getBoundingClientRect().top + 140;
   const phrase = normalize( ui.query.value );
   const hits = [];
   const enabled = required.filter( filter => filter.input.checked );
   const active = enabled.length + ( type.value ? 1 : 0 );
   summary.textContent = active ? 'Filters (' + active + ')' : 'Filters';
   for ( const entry of entries ) {
    const { row, data, count, levels, hint } = entry;
    const n = levels[ 'L' + level.valueAsNumber ];
    const pass = ( !level.value || n ) && ( !type.value || type.value === entry.category ) &&
     enabled.every( filter => data[ filter.key ] );
    const hit = pass && match( entry, phrase );
    row.hidden = !hit;
    hint.textContent = hit ? hit.reason : '';
    count.textContent = level.value && n ? n + ( n === 1 ? ' enemy type' : ' enemy types' ) : '';
    if ( hit ) hits.push( hit );
   }
   groups.forEach( group => { group.hidden = !group.querySelector( 'tr[data-scene]:not([hidden])' ); } );
   hits.sort( ( a, b ) => a.score - b.score );
   ui.count.textContent = hits.length ? hits.length + ( hits.length === 1 ? ' zone' : ' zones' ) : 'No matches';
   if ( pinned ) root.scrollIntoView( { block: 'start' } );
   syncMap();
   suggest( hits );
  }, true );
 }
 function zones( root ) {
  const groups = root.querySelectorAll( '.rd-section' );
  if ( !groups.length ) return;
  const tip = document.createElement( 'div' );
  tip.className = 'rd-encounters';
  tip.setAttribute( 'role', 'tooltip' );
  tip.id = 'rd-encounters-' + Array.from( document.querySelectorAll( '.rd' ) ).indexOf( root );
  tip.hidden = true;
  root.append( tip );
  let owner, timer;
  function hide() {
   clearTimeout( timer );
   if ( owner ) {
    owner.removeAttribute( 'aria-describedby' );
    const bar = owner.querySelector( '.ex-current' );
    if ( bar ) bar.classList.remove( 'ex-current' );
   }
   owner = null;
   tip.hidden = true;
  }
  function leave() {
   clearTimeout( timer );
   timer = setTimeout( hide, 140 );
  }
  tip.onpointerenter = () => clearTimeout( timer );
  tip.onpointerleave = leave;
  document.addEventListener( 'pointerdown', e => {
   if ( owner && !owner.contains( e.target ) && !tip.contains( e.target ) ) hide();
  } );
  document.addEventListener( 'keydown', e => {
   if ( e.key === 'Escape' ) hide();
  } );
  window.addEventListener( 'scroll', hide, { passive: true } );
  window.addEventListener( 'resize', hide );
  function describe( btn, title, detail ) {
   if ( owner !== btn ) hide();
   clearTimeout( timer );
   owner = btn;
   const heading = document.createElement( 'strong' );
   heading.textContent = title;
   tip.replaceChildren( heading, document.createTextNode( detail ) );
   tip.hidden = false;
   tip.scrollTop = 0;
   btn.setAttribute( 'aria-describedby', tip.id );
   const rect = btn.getBoundingClientRect();
   const above = rect.top - tip.offsetHeight - 4;
   const top = above >= 8 ? above : rect.bottom + 4;
   tip.style.top = Math.max( 8, Math.min( top, innerHeight - tip.offsetHeight - 8 ) ) + 'px';
   tip.style.left = Math.max( 8, Math.min( rect.left, document.documentElement.clientWidth - tip.offsetWidth - 8 ) ) + 'px';
  }
  root.querySelectorAll( '.rd-zones abbr' ).forEach( abbr => {
   const cell = abbr.parentElement;
   const tr = cell.parentElement;
   const btn = document.createElement( 'button' );
   btn.type = 'button';
   btn.textContent = abbr.textContent;
   const title = tr.cells[ 0 ].querySelector( 'a' ).textContent + ' · ' + ( cell.dataset.tier === 'boss' ? 'Bosses' : 'Elites' );
   btn.setAttribute( 'aria-label', title + ' (' + btn.textContent + ')' );
   const show = () => describe( btn, title, abbr.title );
   btn.onpointerenter = e => { if ( e.pointerType === 'mouse' ) show(); };
   btn.onpointerleave = e => { if ( e.pointerType === 'mouse' ) leave(); };
   btn.onfocus = show;
   btn.onblur = hide;
   btn.onclick = show;
   abbr.replaceWith( btn );
  } );
  explorer( root, groups, describe, hide, leave );
 }
 // Character stats stack before the article on phones. Skip empty or metadata-only pages.
 mw.hook( 'wikipage.content' ).add( $content => {
  const box = $content.find( '.mw-parser-output > aside.pi-type-Character' )[ 0 ];
  if ( !box ) return;
  const nav = box.parentElement.querySelector( ':scope > .detail-parent' );
  if ( !nav || nav.querySelector( '.character-jump' ) ) return;
  let start = box.nextElementSibling;
  while ( start && ( !start.matches( '.zg-note,p,h1,h2,.mw-heading,table.wikitable' ) || !start.textContent.trim() ) ) {
   start = start.nextElementSibling;
  }
  if ( !start ) return;
  const target = start.querySelector( '.mw-headline[id]' ) || start;
  if ( !target.id ) target.id = 'Character_article';
  target.classList.add( 'character-start' );
  const jump = document.createElement( 'a' );
  jump.className = 'character-jump';
  jump.href = '#' + encodeURIComponent( target.id );
  jump.textContent = target.id === 'Location' ? 'Location ↓' : 'Skip stats ↓';
  nav.append( jump );
 } );
 mw.hook( 'wikipage.content' ).add( $content => $content.find( '.rd' ).each( function () {
  if ( this.querySelector( '.rd-tools' ) ) return;
  people( this );
  zones( this );
  journal( this );
 } ) );
}() );
