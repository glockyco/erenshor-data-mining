( function () {
 'use strict';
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
 function suggestions( query ) {
  const box = document.createElement( 'div' );
  box.className = 'jr-search';
  query.before( box );
  const list = document.createElement( 'div' );
  list.className = 'jr-suggestions';
  list.id = 'jr-options-' + document.querySelectorAll( '.jr-search' ).length;
  list.setAttribute( 'role', 'listbox' );
  list.setAttribute( 'aria-label', 'Matching quests' );
  box.append( query, list );
  query.setAttribute( 'role', 'combobox' );
  query.setAttribute( 'aria-controls', list.id );
  query.setAttribute( 'aria-autocomplete', 'list' );
  query.autocomplete = 'off';
  let active = -1;
  function close() {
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
   for ( const { entry, reason } of hits.slice( 0, 5 ) ) {
    const link = entry.row.querySelector( '.jr-name a, .jr-action a' );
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
    const art = entry.row.querySelector( '.jr-art' ).cloneNode( true );
    option.append( art, label );
    list.append( option );
   }
   if ( list.children.length ) {
    list.hidden = false;
    query.setAttribute( 'aria-expanded', 'true' );
   }
  };
 }
 function journal( root ) {
  const areas = root.querySelector( '.jr-areas' );
  if ( !areas || !root.querySelector( '.jr-info' ) ) return;
  const ui = tools( root, areas, 'Quest, character, item or reward' );
  ui.bar.classList.add( 'jr-tools' );
  const suggest = suggestions( ui.query );
  const region = document.createElement( 'select' );
  region.setAttribute( 'aria-label', 'Browse an area' );
  region.add( new Option( 'All areas', 'List_of_Quests' ) );
  ui.bar.append( region );
  region.add( new Option( 'Events', 'Event_Quests' ) );
  region.add( new Option( 'Raids', 'Raid_Quests' ) );
  const netbar = document.getElementById( 'wgg-netbar' );
  if ( netbar ) {
   const offset = () => {
    ui.bar.style.top = ( getComputedStyle( netbar ).position === 'fixed' ? netbar.getBoundingClientRect().bottom : 0 ) + 'px';
   };
   offset();
   new ResizeObserver( offset ).observe( netbar );
  }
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
  function normalize( text ) {
   return text.toLowerCase().replace( /['’]/g, '' ).replace( /[^a-z0-9]+/g, ' ' ).trim();
  }
  // Index only reader-visible text. MediaWiki emits inline TemplateStyles among item links.
  function read( node ) {
   if ( !node ) return '';
   const copy = node.cloneNode( true );
   copy.querySelectorAll( 'style,script,[aria-hidden=true]' ).forEach( el => el.remove() );
   return copy.textContent.trim();
  }
  const results = document.createElement( 'div' );
  results.className = 'jr-results';
  areas.after( results );
  const groups = Array.from( root.querySelectorAll( '.jr-panel' ), panel => {
   const area = panel.dataset.area;
   const rows = Array.from( panel.querySelectorAll( '.jr-row' ), row => {
    const title = row.querySelector( '.jr-name' );
    const name = read( title.querySelector( 'a' ) || title );
    const hint = document.createElement( 'small' );
    hint.className = 'jr-match';
    row.querySelector( '.jr-info' ).prepend( hint );
    const fields = [];
    function add( label, text ) {
     if ( text ) fields.push( { label, text, value: normalize( text ) } );
    }
    add( 'Quest', name );
    const action = read( row.querySelector( '.jr-action' ) );
    add( action.startsWith( 'Bring ' ) ? 'Turn-in' : 'Start', action );
    add( 'Required', read( row.querySelector( '.jr-needs' ) ) );
    add( 'Reward', read( row.querySelector( '.jr-reward' ) ) );
    add( 'Vendor unlock', read( row.querySelector( '.jr-unlock' ) ) );
    ( row.dataset.clues || '' ).split( ' · ' ).forEach( text => add( 'Turn-in', text ) );
    add( 'Area', area );
    return { row, fields, name, area, hint };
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
  function restore() {
   if ( !results.childElementCount ) return;
   results.querySelectorAll( 'mark' ).forEach( mark => {
    const parent = mark.parentElement;
    mark.replaceWith( mark.textContent );
    parent.normalize();
   } );
   for ( const { panel, rows } of groups ) {
    if ( rows.some( entry => entry.row.parentElement === results ) ) {
     for ( const entry of rows ) {
      entry.hint.textContent = '';
      panel.append( entry.row );
     }
    }
   }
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
   areas.hidden = Boolean( filter || selected || category );
   region.hidden = !areas.hidden;
   region.value = category ? id : 'List_of_Quests';
   let total = 0;
   const hits = [];
   for ( const { panel, rows, id: areaId } of groups ) {
    if ( !category && panel === selected ) region.value = areaId;
    const visible = category ? panel.dataset.category === id : selected ? panel === selected : filter;
    const before = total;
    for ( const entry of rows ) {
     const { row } = entry;
     row.hidden = !visible || ( repeat.checked && !row.dataset.repeat ) ||
      ( prize.checked && !row.dataset.prize ) || ( unlock.checked && !row.dataset.unlock ) ||
      ( gear.checked && !row.dataset.gear ) || ( chains.checked && !row.querySelector( '.jr-next' ) );
     if ( row.hidden ) continue;
     if ( words.length ) {
      const hit = rank( entry, words );
      row.hidden = !hit;
      if ( hit ) hits.push( hit );
     }
     if ( !row.hidden ) total++;
    }
    panel.hidden = before === total || words.length > 0;
   }
   hits.sort( ( a, b ) => a.score - b.score );
   for ( const { entry, reason } of hits ) {
    entry.hint.textContent = [ entry.area, reason ].filter( Boolean ).join( ' · ' );
    highlight( entry.row, words );
    results.append( entry.row );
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
   const anchor = Array.from( root.querySelectorAll( '.jr-anchor' ) ).find( el => '#' + el.id === location.hash );
   ( anchor || root ).scrollIntoView( { block: 'start' } );
  }
  window.addEventListener( 'hashchange', navigate );
  root.addEventListener( 'click', e => {
   const a = e.target.closest( 'a' );
   if ( a && a.hash && a.pathname === location.pathname && a.hash === location.hash ) {
    e.preventDefault();
    navigate();
   }
  } );
  if ( location.hash ) navigate();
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
   if ( owner ) owner.removeAttribute( 'aria-describedby' );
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
  root.querySelectorAll( '.rd-zones abbr' ).forEach( abbr => {
   const cell = abbr.parentElement;
   const tr = cell.parentElement;
   const btn = document.createElement( 'button' );
   btn.type = 'button';
   btn.textContent = abbr.textContent;
   const title = tr.cells[ 0 ].querySelector( 'a' ).textContent + ' · ' + ( cell.dataset.tier === 'boss' ? 'Bosses' : 'Elites' );
   btn.setAttribute( 'aria-label', title + ' (' + btn.textContent + ')' );
   function show() {
    hide();
    owner = btn;
    const heading = document.createElement( 'strong' );
    heading.textContent = title;
    tip.replaceChildren( heading, document.createTextNode( abbr.title ) );
    tip.hidden = false;
    tip.scrollTop = 0;
    btn.setAttribute( 'aria-describedby', tip.id );
    const rect = btn.getBoundingClientRect();
    const above = rect.top - tip.offsetHeight - 4;
    const top = above >= 8 ? above : rect.bottom + 4;
    tip.style.top = Math.max( 8, Math.min( top, innerHeight - tip.offsetHeight - 8 ) ) + 'px';
    tip.style.left = Math.max( 8, Math.min( rect.left, document.documentElement.clientWidth - tip.offsetWidth - 8 ) ) + 'px';
   }
   btn.onpointerenter = e => { if ( e.pointerType === 'mouse' ) show(); };
   btn.onpointerleave = e => { if ( e.pointerType === 'mouse' ) leave(); };
   btn.onfocus = show;
   btn.onblur = hide;
   btn.onclick = show;
   abbr.replaceWith( btn );
  } );
  const ui = tools( root, groups[ 0 ], 'Find a zone' );
  const level = ui.input( 'number', 'Level' );
  level.min = '1';
  ui.bind( () => {
   let total = 0;
   const term = ui.query.value.trim().toLowerCase();
   const n = level.valueAsNumber;
   groups.forEach( group => {
    const before = total;
    group.querySelectorAll( 'tr[data-scales]' ).forEach( row => {
     const d = row.dataset;
     const pass = !level.value || d.scales === 'yes' || ( n >= Number( d.min ) && n <= Number( d.max ) );
     row.hidden = !pass || !row.cells[ 0 ].textContent.toLowerCase().includes( term );
     if ( !row.hidden ) total++;
    } );
    group.hidden = total === before;
   } );
   ui.count.textContent = total ? total + ( total === 1 ? ' zone' : ' zones' ) : 'No matches';
  } );
 }
 mw.hook( 'wikipage.content' ).add( $content => $content.find( '.rd' ).each( function () {
  if ( this.querySelector( '.rd-tools' ) ) return;
  const legend = this.querySelector( '.rd-legend' );
  if ( legend ) {
   const hint = legend.firstChild;
   const initial = hint.textContent;
   this.querySelectorAll( '.rd-pin a' ).forEach( pin => {
    const show = () => { hint.textContent = pin.textContent; };
    const clear = () => { hint.textContent = initial; };
    pin.onfocus = pin.onpointerenter = show;
    pin.onblur = pin.onpointerleave = clear;
   } );
  }
  zones( this );
  journal( this );
 } ) );
}() );
