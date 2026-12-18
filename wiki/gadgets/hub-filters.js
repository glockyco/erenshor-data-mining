( function () {
 'use strict';
 function compare( root ) {
  if ( root.querySelector( '.eh-controls' ) ) return;
  const rows = Array.from( root.querySelectorAll( '.eh-class' ) );
  const controls = document.createElement( 'div' );
  controls.className = 'eh-controls';
  controls.setAttribute( 'role', 'group' );
  controls.setAttribute( 'aria-label', 'Compare classes' );
  controls.append( 'Compare' );
  const list = document.createElement( 'div' );
  rows[ 0 ].before( controls, list );
  const selected = new Set();
  function show() {
   list.classList.toggle( 'eh-pair', selected.size === 2 );
   rows.forEach( ( row, i ) => {
    row.hidden = selected.size > 0 && !selected.has( row );
    buttons[ i ].setAttribute( 'aria-pressed', String( selected.has( row ) ) );
   } );
  }
  const buttons = rows.map( row => {
   list.append( row );
   const btn = document.createElement( 'button' );
   btn.type = 'button';
   btn.textContent = row.dataset.class;
   btn.onclick = () => {
    if ( selected.has( row ) ) selected.delete( row );
    else selected.add( row );
    show();
   };
   controls.append( btn );
   return btn;
  } );
  const all = document.createElement( 'button' );
  all.type = 'button';
  all.textContent = 'Show all';
  all.onclick = () => { selected.clear(); show(); };
  controls.append( all );
  show();
 }
 mw.hook( 'wikipage.content' ).add( $content => $content.find( '.eh-classes' ).each( function () { compare( this ); } ) );
 function init( root ) {
  if ( root.querySelector( '.eh-controls' ) ) return;
  const zones = root.dataset.mode === 'zones';
  const form = document.createElement( 'form' );
  form.className = 'eh-controls';
  function field( type, label ) {
   const el = document.createElement( 'input' );
   el.type = type;
   el.setAttribute( 'aria-label', label );
   el.placeholder = label;
   form.append( el );
   return el;
  }
  const query = field( 'search', zones ? 'Zone or exit' : 'Quest, source or reward' );
  const filter = field( zones ? 'number' : 'checkbox', zones ? 'Level' : 'Repeatable' );
  if ( zones ) filter.min = '1';
  function label( el, text ) {
   const l = document.createElement( 'label' );
   l.append( el, ' ' + text );
   form.append( l );
  }
  if ( !zones ) label( filter, 'Repeatable' );
  const compact = field( 'checkbox', 'Compact' );
  label( compact, 'Compact' );
  const stats = zones && field( 'checkbox', 'Level details' );
  if ( stats ) label( stats, 'Level details' );
  const reset = document.createElement( 'button' );
  reset.type = 'reset';
  reset.textContent = 'Reset';
  const count = document.createElement( 'output' );
  count.setAttribute( 'aria-live', 'polite' );
  form.append( reset, count );
  const groups = Array.from( root.querySelectorAll( '.eh-group' ), group => ( {
   group, rows: Array.from( group.querySelectorAll( '.eh-row' ), row => ( {
    row, text: ( row.textContent + ' ' + group.querySelector( 'h2' ).textContent ).toLowerCase()
   } ) )
  } ) );
  const area = document.createElement( 'select' );
  if ( !zones ) {
   area.setAttribute( 'aria-label', 'Quest area' );
   area.add( new Option( 'All areas', '' ) );
   groups.forEach( ( { group }, i ) => area.add( new Option( group.querySelector( 'h2' ).textContent, String( i ) ) ) );
   form.insertBefore( area, query );
  }
  function update() {
   const terms = query.value.trim().toLowerCase().split( /\s+/ );
   if ( stats ) root.querySelectorAll( '.eh-bounds' ).forEach( el => { el.hidden = !stats.checked; } );
   let total = 0;
   root.classList.toggle( 'eh-compact', compact.checked );
   groups.forEach( ( { group, rows }, index ) => {
    const before = total;
    rows.forEach( ( { row, text } ) => {
     const d = row.dataset, level = filter.valueAsNumber;
     const pass = zones ? !filter.value || d.scales === 'yes' || ( level >= Number( d.min ) && level <= Number( d.max ) ) : !filter.checked || d.repeat === 'yes';
     row.hidden = ( area.value !== '' && Number( area.value ) !== index ) || !pass || !terms.every( t => text.includes( t ) );
     if ( !row.hidden ) total++;
    } );
    group.hidden = total === before;
   } );
   count.textContent = total ? total + ( zones ? ' zone' : ' listing' ) + ( total === 1 ? '' : 's' ) : 'No matches. Try resetting the filters.';
  }
  form.onsubmit = e => e.preventDefault();
  form.oninput = update;
  form.onreset = () => setTimeout( update, 0 );
  root.prepend( form );
  root.closest( '.eh-hub' ).addEventListener( 'click', e => {
   const a = e.target.closest( 'a' );
   if ( a && a.hash && a.pathname === location.pathname ) {
    form.reset();
    update();
   }
  } );
  update();
 }
 mw.hook( 'wikipage.content' ).add( $content => $content.find( '.eh-directory' ).each( function () { init( this ); } ) );
}() );
