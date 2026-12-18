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
  function bind( update ) {
   bar.append( reset, count );
   bar.oninput = update;
   bar.onreset = () => setTimeout( update, 0 );
   root.querySelectorAll( '.rd-nav a' ).forEach( a => {
    if ( a.hash && a.pathname === location.pathname ) a.addEventListener( 'click', () => {
     bar.reset();
     update();
    } );
   } );
   update();
  }
  return { bar, input, query, count, bind };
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
   const title = tr.cells[ 0 ].querySelector( 'a' ).textContent + ' · ' + ( cell.cellIndex === 2 ? 'Bosses' : 'Elites' );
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
 } ) );
}() );
