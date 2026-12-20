( function () {
 'use strict';
 function button( label ) {
  const b = document.createElement( 'button' );
  b.type = 'button';
  b.textContent = label;
  return b;
 }
 function portraits( card ) {
  const photos = Array.from( card.querySelectorAll( '.cp-photo' ) );
  if ( photos.length < 2 ) return;
  const tabs = document.createElement( 'div' );
  tabs.className = 'cp-tabs';
  const choices = photos.map( photo => button( photo.dataset.label ) );
  function show( index ) {
   photos.forEach( ( photo, i ) => {
    photo.classList.toggle( 'cp-hidden', i !== index );
    choices[ i ].setAttribute( 'aria-pressed', String( i === index ) );
   } );
  }
  choices.forEach( ( choice, i ) => {
   choice.onclick = () => show( i );
   tabs.append( choice );
  } );
  photos[ photos.length - 1 ].after( tabs );
  show( 0 );
 }
 function loot( table ) {
  const rows = Array.from( table.tBodies[ 0 ].rows ).filter( row => row.cells[ 0 ].tagName === 'TD' );
  if ( rows.length < 10 || rows.some( row => !row.dataset.group ) ) return;
  const groups = new Map();
  const compact = document.createElement( 'div' );
  compact.className = 'cp-compact';
  const toggle = button( 'Show sortable list' );
  toggle.className = 'cp-switch';
  table.before( toggle, compact );
  for ( const row of rows ) {
   if ( groups.has( row.dataset.group ) ) continue;
   const group = document.createElement( 'div' );
   group.className = 'cp-group';
   const chance = document.createElement( 'strong' );
   chance.textContent = row.cells[ 1 ].textContent;
   const items = document.createElement( 'div' );
   items.className = 'cp-items';
   group.append( chance, items );
   compact.append( group );
   groups.set( row.dataset.group, items );
  }
  function display( grouped ) {
   // Move the original cells' contents so footnotes and tooltip bindings stay unique.
   for ( const row of rows ) {
    const item = grouped ? row.querySelector( '.cp-item' ) : row.profileItem;
    row.profileItem = item;
    ( grouped ? groups.get( row.dataset.group ) : row.cells[ 0 ] ).append( item );
   }
   table.classList.toggle( 'cp-hidden', grouped );
   compact.classList.toggle( 'cp-hidden', !grouped );
   toggle.textContent = grouped ? 'Show sortable list' : 'Group by chance';
  }
  toggle.onclick = () => display( !table.classList.contains( 'cp-hidden' ) );
  display( true );
 }
 mw.hook( 'wikipage.content' ).add( $content => {
  $content.find( '.cp-profile' ).each( function () {
   const card = this.querySelector( '.cp-card' );
   if ( !card || card.dataset.ready ) return;
   card.dataset.ready = '1';
   portraits( card );
   const npc = card.querySelector( '.cp-npc-combat' );
   const extra = card.querySelector( '.cp-extra' );
   function disclosure( panel, label, always ) {
    const fold = button( label );
    fold.className = always ? 'cp-fold cp-always' : 'cp-fold';
    panel.before( fold );
    function expand( open ) {
     fold.setAttribute( 'aria-expanded', String( open ) );
     fold.textContent = ( open ? '▾ ' : '▸ ' ) + label;
     panel.classList.toggle( 'cp-closed', !open );
    }
    fold.onclick = () => expand( panel.classList.contains( 'cp-closed' ) );
    expand( false );
   }
   const maps = this.querySelector( '.cp-areas' );
   if ( maps && maps.children.length > 3 ) {
    const choices = Array.from( maps.children );
    const label = document.createElement( 'label' );
    label.className = 'cp-map-choice';
    label.textContent = 'Spawn map ';
    const select = document.createElement( 'select' );
    choices.forEach( area => {
     const option = document.createElement( 'option' );
     option.textContent = area.querySelector( '.cp-area + a' ).textContent;
     select.appendChild( option );
    } );
    function showMap() {
     choices.forEach( ( area, index ) => area.classList.toggle( 'cp-hidden', index !== select.selectedIndex ) );
    }
    label.appendChild( select );
    maps.before( label );
    maps.classList.add( 'cp-selected-area' );
    select.onchange = showMap;
    showMap();
   }
   if ( npc ) disclosure( npc, 'Combat details', true );
   if ( extra.children.length ) {
    const label = extra.querySelector( '.cp-map' ) ? ( npc ? 'Map' : 'Map and combat details' ) : 'Combat details';
    disclosure( extra, label, false );
   }
   this.querySelectorAll( 'table.cp-rates' ).forEach( loot );
  } );
 } );
}() );
