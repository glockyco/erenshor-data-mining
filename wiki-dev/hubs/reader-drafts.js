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
  root.querySelectorAll( '.rd-zones abbr' ).forEach( abbr => {
   const cell = abbr.parentElement;
   const tr = cell.parentElement;
   const table = tr.closest( 'table' );
   const btn = document.createElement( 'button' );
   btn.type = 'button';
   btn.textContent = abbr.textContent;
   btn.title = abbr.title;
   const title = tr.cells[ 0 ].textContent.trim() + ' · ' + ( cell.cellIndex === 2 ? 'Bosses' : 'Elites' );
   btn.setAttribute( 'aria-label', title + ' (' + btn.textContent + ')' );
   btn.onclick = () => {
    const details = document.createElement( 'dialog' );
    details.className = 'rd-encounters';
    details.setAttribute( 'aria-label', title );
    const heading = document.createElement( 'strong' );
    heading.textContent = title;
    const names = document.createElement( 'p' );
    names.textContent = abbr.title;
    const close = document.createElement( 'button' );
    close.textContent = 'Close';
    close.onclick = () => details.close();
    details.onclose = () => details.remove();
    details.append( heading, names, close );
    table.after( details );
    details.showModal();
   };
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
